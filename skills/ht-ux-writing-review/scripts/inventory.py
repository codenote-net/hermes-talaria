"""Read-only package-local inventory of static UX copy. No project code is run."""

import hashlib
import json
import os
import re
import stat
import subprocess
from bisect import bisect_left
from collections import Counter
from pathlib import Path


_SKIP = set(('node_modules vendor deps .venv venv dist out build target coverage generated '
             '__generated__ .next .nuxt .cache .yarn .git .aws .ssh .gnupg .kube .docker').split())
_PRIVATE = re.compile(
    r'(?:^|[._-])(?:env(?:rc)?|(?:client[_-]?)?secrets?|credentials?|passwords?|tokens?|'
    r'(?:api|private|access)[_-]?keys?|service[_-]?accounts?(?:[_-]?key)?|id_(?:rsa|ed25519|dsa|ecdsa)|'
    r'npmrc|netrc|pypirc|authinfo|pem|key|p12|pfx|jks|keystore)(?:[._-]|$)', re.I)
_LOCALE = re.compile(r'[a-z]{2}(?:[-_][A-Z][a-z]{3})?(?:[-_](?:[a-zA-Z]{2}|\d{3}))?')
_CATALOGS = {'locales', 'locale', 'i18n', 'translations', 'l10n'}
_HELP = {'email', 'emails', 'mail', 'help', 'support', 'faq'}


def _git(root, *args):
    proc = subprocess.run(['git', '--no-optional-locks', *args], cwd=root,
                          env=dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1'),
                          capture_output=True)
    if proc.returncode:
        raise ValueError(f'git {args[0]} failed: {proc.stderr.decode(errors="replace").strip()}')
    return proc.stdout


def _commit(root, ref):
    if not ref:
        raise ValueError('empty revision')
    return _git(root, 'rev-parse', '--verify', '--end-of-options', ref + '^{commit}').decode().strip()


def _read(root, path):
    # Resolve each component relative to an open directory, never through links.
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[:-1]:
            child = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        if not stat.S_ISREG(os.stat(path.name, dir_fd=fd, follow_symlinks=False).st_mode):
            raise OSError('non-regular file')
        with os.fdopen(os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd), 'rb') as src:
            return src.read()
    finally:
        os.close(fd)


def _skip(path):
    parts = path.as_posix().lower().split('/')
    return (any(p in _SKIP or _PRIVATE.search(p) for p in parts)
            or re.search(r'(^|\.)(generated|gen|min|bundle|lock)\.', parts[-1])
            or parts[-1] in {'auth.json', 'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml'})


def _classify(path):
    stem = path.stem.split('.')
    parts = {s.lower() for s in (*path.parts[:-1], *stem)}
    # Prefer the filename over a parent. Common two-letter code directories
    # are not language identifiers.
    locale = next((s for s in reversed([*path.parts[:-1], *stem])
                   if s not in {'ui', 'db', 'js', 'ts', 'ux', 'ci'} and _LOCALE.fullmatch(s)), '')
    suffix = path.suffix.lower()
    if suffix in {'.tsx', '.jsx', '.html', '.htm'}:
        return 'inline', locale
    if suffix in {'.md', '.markdown', '.mdx', '.txt'} and parts & _HELP:
        return 'help', locale
    if suffix == '.json' and (parts & _CATALOGS or locale):
        return 'json', locale
    if parts & (_CATALOGS | _HELP) or suffix in {'.vue', '.svelte', '.po', '.arb', '.xlf'} or (
            locale and suffix in {'.yaml', '.yml', '.json5', '.properties'}):
        return 'unsupported', ''
    return None, ''


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate key')
    return obj


def _strings(source):
    # JSON preserves object order. Pair leaf values with source tokens, not
    # str.find(value), which fails for repeated or escaped values and keys.
    values = iter(m.start() for m in re.finditer(r'"(?:[^"\\]|\\.)*"', source)
                  if not _COLON.match(source, m.end()))

    def walk(value, key):
        if isinstance(value, str):
            yield key, next(values), value
        elif isinstance(value, (list, dict)):
            for name, item in (value.items() if isinstance(value, dict) else enumerate(value)):
                token = str(name).replace('~', '~0').replace('/', '~1')
                yield from walk(item, key + '/' + token)

    yield from walk(json.loads(source, object_pairs_hook=_unique), '')


_COLON = re.compile(r'\s*:')
_INLINE = re.compile(r'''\b(?:aria-label|aria-description|label|title|placeholder|alt|helperText|description|message|tooltip|subject)\s*=\s*|(?<!=)>(?=[^<>]*<)''')
_LITERAL = re.compile(r'''\{\s*(["'`])((?:\\.|(?!\1)[^\\])*)\1\s*\}''', re.S)
_ATTRIBUTE = re.compile(r'''(["'])(.*?)\1''', re.S)


def _inline(source):
    for match in _INLINE.finditer(source):
        start = match.end()
        if match.group() != '>':
            literal = _ATTRIBUTE.match(source, start) or _LITERAL.match(source, start)
            yield '', start, literal[2] if literal and '${' not in literal[2] else None
        else:
            end = source.index('<', start)
            text = source[start:end].strip()
            if not text or text.startswith('{/*') or not any(c.isalnum() for c in text):
                continue
            literal = _LITERAL.fullmatch(text)
            if literal and '${' not in literal[2]:
                text = literal[2]
            elif '{' in text:
                text = None
            yield '', start + len(source[start:end]) - len(source[start:end].lstrip()), text


def _help(source):
    fence = None
    for match in re.finditer(r'[^\n]+', source):
        text = match[0].strip()
        if text.startswith(('```', '~~~')):
            fence = None if fence == text[:3] else text[:3]
        elif not fence and text and not text.startswith(('<!--', '---')):
            text = re.sub(r'^(?:#+|[-*+>]|\d+\.)\s+', '', text)
            yield '', match.start(), None if '{' in text or '<%' in text else text


def _extract(result, name, kind, locale, raw):
    try:
        source = raw.decode('utf-8-sig')
        breaks = [m.start() for m in re.finditer('\n', source)]
        parser = {'json': _strings, 'inline': _inline, 'help': _help}[kind]
        for key, offset, text in parser(source):
            line = 1 + bisect_left(breaks, offset)
            if text is None:
                result['gaps'].append(f'{name}:{line}: dynamic or unsupported copy')
            elif text.strip():
                language = locale or 'unknown'
                result['rows'].append(dict(path=name, key=key, line=line, locale=language, text=text, kind=kind))
    except (ValueError, RecursionError):
        result['gaps'].append(f'{name}: invalid {kind} or encoding')


def _snapshot(root, commit=None):
    result: dict = dict(rows=[], excluded=[], gaps=[])
    digest = hashlib.sha256()
    listing = _git(root, 'ls-tree', '-rz', commit, '--', '.') if commit else _git(root, 'ls-files', '-sz', '--', '.')
    for entry in listing.split(b'\0')[:-1]:
        meta, encoded = entry.split(b'\t', 1)
        mode, _, last = meta.split()
        name = os.fsdecode(encoded)
        path = Path(name)
        if not commit and last != b'0':
            gap = f'{name}: unresolved index conflict'
            if gap not in result['gaps']:
                result['gaps'].append(gap)
            continue
        if not mode.startswith(b'100') or path.is_absolute() or '..' in path.parts or _skip(path):
            result['excluded'].append(name)
            continue
        kind, locale = _classify(path)
        if commit:
            identity = last
            raw = _git(root, 'cat-file', 'blob', last.decode()) if kind else b''
        else:
            try:
                raw = _read(root, path)
            except OSError:
                result['excluded'].append(name)
                continue
            identity = hashlib.sha256(raw).digest()
        digest.update(encoded + b'\0' + identity)
        if b'\0' in raw or re.search(rb'(?i)@generated|code generated .*do not edit', raw[:512]):
            result['excluded'].append(name)
        elif kind == 'unsupported':
            result['gaps'].append(f'{name}: unsupported format')
        elif kind:
            _extract(result, name, kind, locale, raw)
    result['fingerprint'] = digest.hexdigest()
    return result


def _added(old, new):
    # Consume unchanged occurrences first so adding a duplicate reports the
    # new pointer. Then cancel moved text, including cross-file renames.
    def signature(row):
        return row['locale'], ' '.join(row['text'].split())

    # A replaced JSON key is still in use, so its old value cannot be
    # consumed as a move to a new key.
    occupied = {(r['path'], r['key']) for r in new if r['kind'] == 'json'}
    exact = Counter((r['path'], r['key'], signature(r)) for r in old)
    pending = []
    for row in new:
        sig = signature(row)
        slot = row['path'], row['key'], sig
        if exact[slot]:
            exact[slot] -= 1
        else:
            pending.append(row)
    remaining = Counter()
    for (path, key, sig), count in exact.items():
        if (path, key) not in occupied:
            remaining[sig] += count
    existing = {(r['path'], r['key']) for r in old if r['kind'] == 'json'}
    for row in pending:
        sig = signature(row)
        if (row['path'], row['key']) in existing:
            yield row
        elif remaining[sig]:
            remaining[sig] -= 1
        else:
            yield row


def scan(root: Path, base=None, head=None) -> dict:
    """Audit tracked worktree files or compare two immutable commit snapshots."""
    root = Path(root).absolute()
    if any(p.is_symlink() for p in (root, *root.parents)):
        raise ValueError('symlink in package root')
    if head is not None and base is None:
        raise ValueError('head requires base')
    revision = _commit(root, 'HEAD' if head is None else head)
    if base is None:
        result = _snapshot(root)
    else:
        base_sha = _commit(root, base)
        previous = _snapshot(root, base_sha)
        result = _snapshot(root, revision)
        result['base'] = base_sha
        result['rows'] = list(_added(previous['rows'], result['rows']))
    return dict(result, head=revision)
