"""Validate terminology and edit exact JSON string tokens without file I/O."""

import json
import re

import yaml


class _Loader(yaml.SafeLoader):
    """Only construct ordinary mappings, sequences and strings, never merge keys."""

    def construct_object(self, node, deep=False):
        if node.tag not in ('tag:yaml.org,2002:map', 'tag:yaml.org,2002:seq', 'tag:yaml.org,2002:str'):
            raise ValueError('Only mappings, lists and strings are allowed in rules')
        return super().construct_object(node, deep)

    def construct_mapping(self, node, deep=False):
        if not isinstance(node, yaml.MappingNode):
            raise ValueError('Expected a mapping')
        return _unique_mapping((self.construct_object(k), self.construct_object(v))
                               for k, v in node.value)


def _unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if not isinstance(key, str) or key in result:
            raise ValueError('Duplicate or non-string mapping key')
        result[key] = value
    return result


_SCALARS = {'id', 'locale', 'preferred', 'description', 'status'}
_LISTS = {'scope', 'alternatives', 'exceptions'}
_REQUIRED = _SCALARS | _LISTS


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip()) and not re.search(r'[\ud800-\udfff]', value)


def _validate(term):
    if not isinstance(term, dict) or not _REQUIRED <= term.keys() <= _REQUIRED | {'decision_ref'}:
        raise ValueError('Missing or unknown term fields')
    for key in term.keys() - _LISTS:
        if not _nonempty(term[key]):
            raise ValueError(f'{key} must be a nonblank string')
    for key in _LISTS:
        values = term[key]
        if (not isinstance(values, list) or (not values and key != 'exceptions')
                or not all(map(_nonempty, values)) or len(set(values)) != len(values)):
            raise ValueError(f'Invalid or duplicate entries in {key}')
    if term['preferred'] in term['alternatives']:
        raise ValueError('Preferred term cannot be its own alternative')
    if term['status'] not in ('approved', 'proposed'):
        raise ValueError('Invalid status')
    if 'decision_ref' not in term:
        term['status'] = 'proposed'
    term['conflict'] = False


def load_rules(text: str) -> list[dict]:
    """Return terms in source order. Conflicts block edits but remain reviewable."""
    if not isinstance(text, str):
        raise ValueError('Expected YAML text')
    try:
        data = yaml.load(text, Loader=_Loader)
    except (yaml.YAMLError, RecursionError) as exc:
        raise ValueError('Invalid YAML rules') from exc
    if not isinstance(data, dict) or set(data) != {'terms'} or not isinstance(data['terms'], list):
        raise ValueError('Expected a terms list')

    identities = set()
    groups = {}
    for term in data['terms']:
        _validate(term)
        identity = term['id'], term['locale']
        if identity in identities:
            raise ValueError('Duplicate id and locale')
        identities.add(identity)
        for scope in term['scope']:
            groups.setdefault((term['locale'], scope), []).append(term)

    # A shared source has ambiguous ownership, even with identical targets.
    # Every link in a chain or cycle has a target that is also a source.
    for group in groups.values():
        sources = {}
        for term in group:
            for source in term['alternatives']:
                if source in sources:
                    sources[source]['conflict'] = term['conflict'] = True
                sources[source] = term
        for term in group:
            if term['preferred'] in sources:
                sources[term['preferred']]['conflict'] = term['conflict'] = True
    return data['terms']


# Reject template, markup and quotation syntax on both sides of an edit.
_UNSAFE = re.compile(
    r'[\x00-\x1f\x7f-\x9f\u2028\u2029{}<>\[\]`*"“”„«»‹›「」『』‘＂]'
    r"|(?<!\w)['’]|['’](?!\w)|_.*_|~~|^\s*(?:#+\s|[-+]\s|\d+\.\s)"
    r'|＇|&(?:#\d+|#x[\da-fA-F]+|\w+);|\$[\w(]|(?<!\w):\w'
    r'|%(?:\w|[@(+#-]|\.\d| [diouxXeEfFgGcs]\b)'
)


def _invalid_constant(value):
    raise ValueError(f'Invalid JSON constant: {value}')


def edit_json(text: str, replacements: dict[str, tuple[str, str]]) -> str:
    """Apply RFC 6901 pointer -> (expected, replacement), or raise ValueError."""
    if not isinstance(text, str) or not isinstance(replacements, dict):
        raise ValueError('Expected JSON text and a replacement dictionary')
    for pointer, pair in replacements.items():
        if (not isinstance(pointer, str) or not isinstance(pair, tuple) or len(pair) != 2
                or not all(_nonempty(s) and not _UNSAFE.search(s) for s in pair)):
            raise ValueError('Expected a pointer and two plain strings')

    # Parse strictly first. Walking in insertion order consumes exactly one
    # source string token per key and string value, including escaped quotes.
    decoder = json.JSONDecoder(object_pairs_hook=_unique_mapping, parse_constant=_invalid_constant)
    cursor = last = 0
    parts = []
    pending = replacements.copy()

    def token():
        nonlocal cursor
        start = text.index('"', cursor)
        _, cursor = decoder.raw_decode(text, start)
        return start

    def walk(value, pointer):
        nonlocal last
        if isinstance(value, dict):
            for key, child in value.items():
                token()
                escaped = key.replace('~', '~0').replace('/', '~1')
                walk(child, f'{pointer}/{escaped}')
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f'{pointer}/{index}')
        elif isinstance(value, str):
            start = token()
            if pointer in pending:
                old, new = pending.pop(pointer)
                if value != old:
                    raise ValueError(f'Stale value at {pointer!r}')
                if old != new:
                    parts.extend((text[last:start], json.dumps(new, ensure_ascii=False)))
                    last = cursor

    try:
        walk(decoder.decode(text), '')
    except RecursionError as exc:
        raise ValueError('JSON nesting too deep') from exc
    if pending:
        raise ValueError(f'Not a string leaf: {next(iter(pending))!r}')
    parts.append(text[last:])
    return ''.join(parts)
