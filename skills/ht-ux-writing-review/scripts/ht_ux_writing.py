"""Local UX writing inventory, review, proposal and opt-in edits."""
import argparse
from collections import Counter, defaultdict
from difflib import unified_diff
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import yaml

from inventory import scan
from rules import edit_json, load_rules


def git(root, *args):
    return subprocess.check_output(['git', '--no-optional-locks', '-C', root, *args])


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
    path.write_text(value, encoding='utf-8')


def policy(root, head=None):
    base = 'docs/content/'

    def source(name):
        relative = base + name
        if head:
            if not git(root, 'ls-tree', head, '--', relative).startswith(b'100'):
                return ''
            return git(root, 'show', f'{head}:{relative}').decode()
        path = root / relative
        if path.resolve() != path:
            raise ValueError('Do not follow policy symlinks')
        return path.read_text(encoding='utf-8') if path.exists() else ''

    glossary, decisions = source('glossary.yaml'), source('decisions.md')
    return load_rules(glossary) if glossary else [], decisions


def collect(root, args):
    review = args.mode == 'review'
    data = scan(root, base=args.base, head=args.head or 'HEAD') if review else scan(root)
    rules, decisions = policy(root, data['head'] if review else None)
    data.update(repo=str(root), rules=rules, version=1,
                decisions_hash=hashlib.sha256(decisions.encode()).hexdigest())
    if not review:
        data['dirty'] = bool(git(root, 'status', '--porcelain', '-uno'))
    counts = defaultdict(Counter)
    for row in data['rows']:
        text = row['text']
        counts[row['locale']][text] += 1
        matches = [rule for rule in rules if rule['locale'] == row['locale']
                   and text in rule['alternatives']]
        row.update(rule='none', suggested=None, action='inspect',
                   reason='Check meaning and audience; no exact alternative matched.')
        if matches:
            ambiguous = len(matches) != 1 or matches[0]['conflict']
            row.update(rule=', '.join(r['id'] for r in matches),
                       suggested=None if ambiguous else matches[0]['preferred'],
                       action='defer' if ambiguous else 'suggest',
                       reason='Conflicting rules' if ambiguous else matches[0]['description'])
    data['counts'] = dict(counts)
    return data, decisions


def compare(data, baseline):
    if any(data[k] != baseline.get(k) for k in ('repo', 'version')):
        raise ValueError('Incompatible baseline')
    delta = {}
    for locale in sorted(set(data['counts']) | set(baseline['counts'])):
        change = Counter(data['counts'].get(locale, {}))
        change.subtract(baseline['counts'].get(locale, {}))
        if any(change.values()):
            delta[locale] = {k: v for k, v in change.items() if v}
    data['delta'] = delta
    data['baseline_head'] = baseline['head']
    data['coverage_changed'] = any(data[k] != baseline.get(k) for k in ('excluded', 'gaps'))


def report(data):
    lines = [f"# Copy candidates at {data['head']}", '',
             f"Excluded: {len(data['excluded'])}; coverage gaps: {len(data['gaps'])}.",
             'Counts are exact candidate strings, not confirmed issues.', '']
    for row in data['rows']:
        n = data['counts'][row['locale']][row['text']]
        lines.append(f"- {row['path']}:{row['line']} {row['key']} [{row['locale']}, n={n}] "
                     f"{row['text']!r} → {row['suggested'] or 'undecided'} "
                     f"({row['rule']}; {row['action']}): {row['reason']}")
    return '\n'.join(lines) + '\n'


def propose(data, out):
    drafts = []
    for rule in data['rules']:
        if rule['status'] == 'proposed' and any(
                row['rule'] == rule['id'] and row['locale'] == rule['locale']
                for row in data['rows']):
            drafts.append({k: v for k, v in rule.items() if k not in ('decision_ref', 'conflict')})
    save(out / 'glossary.proposed.yaml', yaml.safe_dump({'terms': drafts}, allow_unicode=True))
    save(out / 'proposals.md', report(data) + '\nReview exceptions and all consumers before deciding.\n')


def eligible(row, rule, check, decisions):
    if not rule or rule['status'] != 'approved' or rule['conflict']:
        return False
    ref = rule.get('decision_ref')
    return (row['locale'] != 'unknown' and row['kind'] == 'json' and row['action'] == 'suggest'
            and row['rule'] == check.get('rule') and check.get('scope') in rule['scope']
            and ref and ref == check.get('decision_ref')
            and re.search(r'(?<![\w-])' + re.escape(ref) + r'(?![\w-])', decisions)
            and check.get('all_uses_verified') is True
            and all(isinstance(check.get(k), str) and check[k].strip()
                    for k in ('context', 'evidence')))


def preview(root, data, decisions, checks):
    rules = {(r['locale'], r['id']): r for r in data['rules']}
    verified = {(c['path'], c['key']): c for c in checks}
    if len(verified) != len(checks):
        raise ValueError('Duplicate context checks')
    edits = defaultdict(dict)
    for row in data['rows']:
        path, key = row['path'], row['key']
        rule = rules.get((row['locale'], row['rule']))
        if eligible(row, rule, verified.get((path, key), {}), decisions):
            edits[path][key] = (row['text'], row['suggested'])
    changes, patches = {}, []
    for path, replacements in edits.items():
        target = root / path
        if (target.resolve() != target or target.stat().st_nlink != 1
                or git(root, '--literal-pathspecs', 'status', '--porcelain', '--', path)):
            data['gaps'].append(f'{path}: existing edits or linked file')
            continue
        old = target.read_bytes().decode()
        if git(root, 'show', f"{data['head']}:{path}") != old.encode():
            data['gaps'].append(f'{path}: working bytes differ from HEAD')
            continue
        try:
            new = edit_json(old, replacements)
        except ValueError as exc:
            data['gaps'].append(f'{path}: {exc}')
            continue
        changes[path] = (old, new)
        for line in unified_diff(old.splitlines(True), new.splitlines(True), 'a/' + path, 'b/' + path):
            patches.append(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n')
    manifest = {k: data[k] for k in ('repo', 'head', 'fingerprint', 'rules', 'decisions_hash')}
    manifest.update(checks=checks, files=list(changes), patch=''.join(patches), gaps=data['gaps'])
    return manifest, changes


def fix(root, args, data, decisions):
    if args.checks and args.checks.resolve().is_relative_to(root):
        raise ValueError('Use a private checks file outside the product')
    checks = read(args.checks) if args.checks else []
    manifest, changes = preview(root, data, decisions, checks)
    if args.apply and read(args.preview) != manifest:
        raise ValueError('Stale or different preview; inspect the new context first')
    save(args.out / 'preview.json', manifest)
    save(args.out / 'changes.patch', manifest['patch'])
    save(args.out / 'report.md', report(data))
    if not args.apply:
        return
    for path, (old, new) in changes.items():
        target = root / path
        if target.resolve() != target or target.read_bytes() != old.encode():
            raise ValueError(f'{path} changed; inspect any already applied edits')
        target.write_bytes(new.encode())
        print('Applied:', path, flush=True)
        if target.read_bytes() != new.encode():
            raise ValueError(f'Failed to verify {path}')
    if changes:
        git(root, '--literal-pathspecs', 'diff', '--check', '--', *changes)
    after, _ = collect(root, args)
    compare(after, data)
    save(args.out / 'audit.json', after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode in ('audit', 'review', 'propose', 'fix'):
        p = modes.add_parser(mode)
        p.add_argument('--repo', type=Path, default=Path.cwd())
        p.add_argument('--out', type=Path, required=True)
        if mode == 'audit':
            p.add_argument('--baseline', type=Path)
        elif mode == 'review':
            p.add_argument('--base', required=True)
            p.add_argument('--head')
        elif mode == 'propose':
            p.add_argument('--audit', type=Path)
        else:
            p.add_argument('--checks', type=Path)
            p.add_argument('--apply', action='store_true')
            p.add_argument('--preview', type=Path)
    args = parser.parse_args()
    root = Path(git(args.repo.resolve(), 'rev-parse', '--show-toplevel').decode().rstrip('\n')).resolve()
    if args.out.resolve().is_relative_to(root):
        parser.error('Choose a fresh private output directory outside the repository')
    if args.mode == 'fix' and bool(args.preview) != args.apply:
        parser.error('--apply and --preview must be supplied together')
    data, decisions = collect(root, args)
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    if args.mode == 'fix':
        fix(root, args, data, decisions)
    elif args.mode == 'propose':
        if args.audit:
            previous = read(args.audit)
            if any(previous.get(k) != data[k] for k in data):
                raise ValueError('Stale audit; run audit again')
        propose(data, args.out)
    else:
        if args.mode == 'audit' and args.baseline:
            compare(data, read(args.baseline))
        save(args.out / (args.mode + '.json'), data)
        save(args.out / 'report.md', report(data))
    print(args.out)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError, yaml.YAMLError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(2)
