"""Validate local screenshot evidence and copy only complete cases for review."""

import hashlib
import json
import os
import re
import stat
import struct
import zlib
from pathlib import Path


MAX_IMAGE = 4 * 1024 * 1024
MAX_TOTAL = 12 * 1024 * 1024
MAX_IMAGES = 8
CONTEXT = ('route', 'state', 'viewport', 'theme', 'locale', 'scale')
CASE_KEYS = {'id', *CONTEXT, 'before', 'after', 'new', 'action', 'result'}
PR_OIDS = ('base_oid', 'head_oid', 'merge_base_oid')
PR_URL = re.compile(r'https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9_-]*[A-Za-z0-9])?/'
                    r'(?!\.{1,2}/)[A-Za-z0-9_.-]+/pull/[1-9][0-9]*')


def _plain(value, field, limit=512):
    if (not isinstance(value, str) or not value.strip() or not value.isprintable()
            or len(value.encode('utf-8')) > limit):
        raise ValueError(f'{field} must be nonblank plain text up to {limit} UTF-8 bytes')
    return value


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate JSON key')
    return obj


def _read(path: Path, limit: int, root: Path | None = None) -> bytes:
    # Open each manifest-relative component without following links, even if
    # another process replaces it between opening the directory and the file.
    directory = None
    try:
        if root is not None:
            if path.is_absolute() or '..' in path.parts or not path.name:
                raise ValueError('unsafe path')
            directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            for component in path.parts[:-1]:
                child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                dir_fd=directory)
                os.close(directory)
                directory = child
            path = Path(path.name)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    finally:
        if directory is not None:
            os.close(directory)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError('expected a nonempty regular file within the byte limit')
        data = stream.read(limit + 1)
        if len(data) != info.st_size:
            raise ValueError('file size changed during read')
        return data


def _manifest(path: Path, pr_scope: str | None):
    try:
        data = _read(path, 64 * 1024).decode('utf-8')
        obj = json.loads(data, object_pairs_hook=_unique_object)
    except (OSError, ValueError, RecursionError):
        raise ValueError('expected a regular UTF-8 JSON manifest up to 64 KiB with unique keys') from None
    if (not isinstance(obj, dict) or obj.keys() - {'pr'} != {'version', 'goal', 'cases'}
            or type(obj['version']) is not int or obj['version'] != 1
            or not isinstance(obj['cases'], list) or not obj['cases']):
        raise ValueError('expected version 1, goal and a nonempty cases list')
    if 'pr' in obj:
        pr = obj['pr']
        if (not isinstance(pr, dict) or pr.keys() != {'url', *PR_OIDS}
                or not all(isinstance(v, str) for v in pr.values()) or not PR_URL.fullmatch(pr['url'])
                or not all(re.fullmatch('[0-9a-f]{40}', pr[k]) for k in PR_OIDS)):
            raise ValueError('expected a canonical GitHub PR URL and three full lowercase commit IDs')
    # Compare the entire validated, string-only object from this same manifest read.
    if pr_scope is not None and (
            'pr' not in obj or json.loads(pr_scope, object_pairs_hook=_unique_object) != obj['pr']):
        raise ValueError('manifest pr must match --pr-scope exactly')
    seen = set()
    count = 0
    for case in obj['cases']:
        if not isinstance(case, dict) or case.keys() - CASE_KEYS:
            raise ValueError('expected a case object with known fields only')
        key = case.get('id')
        if not isinstance(key, str) or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}', key) or key in seen:
            raise ValueError('case IDs must be unique simple identifiers')
        seen.add(key)
        new = case.setdefault('new', False)
        if not isinstance(new, bool) or (new and 'before' in case):
            raise ValueError(f'{key}: new must be a boolean; new screens cannot have a before')
        for field in (*CONTEXT, 'action', 'result'):
            if field in ('action', 'result') and field not in case:
                continue
            value = case.get(field)
            if field == 'scale':
                if isinstance(value, str) and re.fullmatch(r'[0-9]{1,2}(?:\.[0-9]{1,6})?x?', value):
                    value = float(value.removesuffix('x'))
                if type(value) not in (int, float) or not 0 < value <= 16:
                    raise ValueError(f'{key}: invalid scale')
            else:
                _plain(value, field)
        count += 1 if new else 2
    if count > MAX_IMAGES:
        raise ValueError('at most 8 images per bundle')
    return obj['goal'], obj['cases'], obj.get('pr')


def _dimensions(data: bytes) -> tuple[int, int]:
    """Check static, non-interlaced PNG framing, CRCs and bounded scanlines."""
    if not data.startswith(b'\x89PNG\r\n\x1a\n') or data[8:16] != b'\0\0\0\rIHDR' or len(data) < 33:
        raise ValueError('missing PNG header')
    width, height, depth, color, compression, filtering, interlace = struct.unpack_from('>IIBBBBB', data, 16)
    depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    if (not 1 <= width <= 8192 or not 1 <= height <= 8192 or width * height > 16_777_216
            or depth not in depths.get(color, ()) or compression or filtering or interlace):
        raise ValueError('unsupported PNG header or dimensions')
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    stride = 1 + (width * depth * channels + 7) // 8
    compressed = bytearray()
    palette = False
    offset = 8
    while offset + 12 <= len(data):
        size, kind = struct.unpack_from('>I4s', data, offset)
        end = offset + 8 + size
        if end + 4 > len(data) or zlib.crc32(data[offset+4:end]) != struct.unpack_from('>I', data, end)[0]:
            raise ValueError('bad PNG chunk')
        if kind == b'IDAT':
            compressed.extend(data[offset+8:end])
        elif kind == b'IEND':
            if size or end + 4 != len(data) or not compressed or (color == 3 and not palette):
                raise ValueError('incomplete PNG')
            break
        elif kind == b'PLTE':
            if palette or compressed or not 0 < size <= 768 or size % 3:
                raise ValueError('invalid PNG palette')
            palette = True
        elif offset != 8 and (not kind[:1].islower() or kind == b'acTL'):
            raise ValueError('unsupported PNG chunk')
        offset = end + 4
    else:
        raise ValueError('missing PNG end')
    decoder = zlib.decompressobj()
    rows = decoder.decompress(compressed, stride * height + 1)
    if (not decoder.eof or decoder.unused_data or len(rows) != stride * height
            or max(rows[::stride]) > 4):
        raise ValueError('invalid PNG scanlines')
    return width, height


def stage(out: Path, *, before: Path | None, after: Path | None, goal: str | None,
          evidence: Path | None, pr_scope: str | None = None) -> dict:
    """Stage in an existing fresh private directory. Never return input filenames."""
    pr = None
    if evidence is not None:
        if any(arg is not None for arg in (before, after, goal)):
            raise ValueError('manifest and direct inputs are mutually exclusive')
        goal, cases, pr = _manifest(evidence, pr_scope)
    else:
        if pr_scope is not None:
            raise ValueError('--pr-scope requires --evidence')
        if after is None:
            raise ValueError('direct evidence requires an after image')
        cases = [dict.fromkeys(CONTEXT, 'unknown') | dict(id='direct', new=before is None,
                                                         before=before, after=after)]
    result = {'goal': _plain(goal, 'goal', 2048), 'cases': [], 'gaps': []}
    if pr is not None:
        result['pr'] = pr
    copies = {}
    total = 0
    for case in cases:
        images = []
        pending = {}
        sides = ('after',) if case['new'] else ('before', 'after')
        for side in sides:
            try:
                source = case.get(side)
                if evidence is not None:
                    ref = _plain(source, side, 1024)
                    if '\\' in ref or ':' in ref:
                        raise ValueError('not a local relative path')
                    data = _read(Path(ref), MAX_IMAGE, evidence.parent)
                elif isinstance(source, Path):
                    data = _read(source, MAX_IMAGE)
                else:
                    raise ValueError('expected a local path')
                width, height = _dimensions(data)
            except (OSError, ValueError, zlib.error):
                result['gaps'].append(f"{case['id']}: {side} PNG missing, unsafe, invalid or over limit")
                break
            if images and (width, height) != (images[0]['width'], images[0]['height']):
                result['gaps'].append(f"{case['id']}: before and after dimensions differ")
                break
            name = f'{len(copies) + len(pending) + 1:02}.png'
            pending[name] = data
            images.append(dict(name=name, side=side, sha256=hashlib.sha256(data).hexdigest(),
                               width=width, height=height))
        else:
            total += sum(map(len, pending.values()))
            if total > MAX_TOTAL:
                raise ValueError('bundle exceeds 12 MiB')
            copies.update(pending)
            metadata = {k: v for k, v in case.items() if k not in ('before', 'after')}
            result['cases'].append(dict(metadata, images=images))

    for name, data in copies.items():
        with os.fdopen(os.open(out / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
            stream.write(data)
    return result
