"""Bind an optional screenshot review to a pinned GitHub PR diff."""

import json
from pathlib import Path
import re
import sys


# Resolve relative to the installed runner, never the working directory or PR text.
RUNNER = Path(__file__).resolve().parents[2] / 'ht-ux-design-review/scripts/review_design.py'
UI = re.compile(
    r'\.(?:[jt]sx|vue|svelte|astro|html?|css|scss|sass|less|styl|mdx|erb|hbs|twig|liquid|'
    r'svg|png|jpe?g|gif|webp|avif|woff2?|ttf|otf|swift|storyboard|xib|dart)$|'
    r'(?:^|/)(?:ui|views?|templates?|pages?|components?|layouts?|screens?|styles?|themes?|'
    r'frontend|client|web|public|assets|locales?|i18n|l10n|translations|messages)(?:/|$)', re.I)
NON_UI = re.compile(r'^(?:\.github/|(?:backend|server|api|db|migrations|infra)/)|'
                    r'(?:^|/)(?:LICENSE|CHANGELOG|README)(?:\.\w+)?$|\.(?:md|rst|sql)$', re.I)
OID = re.compile('[0-9a-f]{40}')


def classify(paths):
    for label, predicate in [('UI', UI.search), ('unknown', lambda p: not NON_UI.search(p))]:
        matches = [p for p in paths if predicate(p)]
        if matches:
            return label, ', '.join(matches[:5])
    return 'non-UI', 'no changed paths' if not paths else 'only recognized non-UI paths'


def inspect_diff(run, top, meta, *, checkout):
    """Use immutable commit IDs, including deleted paths and both sides of renames."""
    base, head = meta.get('baseRefOid'), meta.get('headRefOid')
    if not all(isinstance(x, str) and OID.fullmatch(x) for x in (base, head)):
        raise ValueError('missing PR revision IDs')
    if checkout:
        code, current = run(['git', 'rev-parse', 'HEAD'], 60, top, stdout_only=True)
        if code or current != head:
            raise ValueError('checked-out HEAD differs from the PR head')
    code, start = run(['git', 'merge-base', '--all', base, head], 60, top, stdout_only=True)
    if code or not OID.fullmatch(start):
        raise ValueError('cannot establish a unique merge base; check both tips and local history')
    scope = dict(url=meta['url'], base_oid=base, head_oid=head, merge_base_oid=start)
    # Disabling rename detection yields an explicit deletion and addition for moves.
    code, raw = run(['git', 'diff', '--name-status', '-z', '--no-renames', start, head, '--'],
                    60, top, stdout_only=True)
    if code:
        raise ValueError('could not read pinned diff')
    if raw == '(command produced no output)':
        return scope, classify([])
    fields = raw.split('\0')[:-1]
    if len(fields) % 2 or not raw.endswith('\0'):
        raise ValueError('invalid path data')
    return scope, classify(fields[1::2])


def live(run, top, scope):
    code, text = run(['gh', 'pr', 'view', scope['url'], '--json', 'baseRefOid,headRefOid'],
                     60, top, stdout_only=True)
    if code:
        raise ValueError('could not refresh PR tips')
    data = json.loads(text)
    if not isinstance(data, dict) or (data.get('baseRefOid'), data.get('headRefOid')) != (
            scope['base_oid'], scope['head_oid']):
        raise ValueError('stale evidence: PR base or head changed')


def _contains(directory, path):
    """Resolved paths can retain different spellings on case-insensitive volumes."""
    return any(parent.samefile(directory) for parent in path.resolve().parents)


def run_review(run, top, scope, evidence, fast, tier, timeout):
    if (evidence.is_symlink() or not evidence.is_file() or _contains(top, evidence)
            or _contains(evidence.parent, top)):
        raise ValueError('supply a regular manifest in a dedicated directory separate from the checkout')
    runner = RUNNER.resolve()
    if not runner.is_file() or _contains(top, runner):
        raise ValueError('install ht-ux-design-review alongside the base skill outside the checkout')
    command = [sys.executable, '-E', '-B', str(runner), '--evidence', str(evidence), '--pr-scope',
               json.dumps(scope), '--timeout', str(timeout)]
    if fast:
        command += ['--fast-tier', tier]
    live(run, top, scope)
    print('UX design review: sending approved evidence to Anthropic and OpenAI if valid.', flush=True)
    # Exit 1 also returns a valid JSON pointer; progress on stderr is never JSON.
    code, text = run(command, 2 * timeout + 60, runner.parent, stdout_only=True, report_codes=(0, 1))
    if code not in (0, 1):
        raise ValueError(f'design runner failed (exit {code}); check the manifest, PR identity and skill version')
    path = Path(json.loads(text)['report']).resolve(strict=True)
    root = (Path.home() / '.local/share/hermes-talaria/ux-design-review').resolve()
    if path.name != 'review.json' or not path.parent.parent.samefile(root) or _contains(top, path):
        raise ValueError('unexpected private report path')
    data = json.loads(path.read_text(encoding='utf-8'))
    coverage = data['coverage']
    if (data['bundle']['pr'] != scope or coverage not in ('COMPLETE', 'PARTIAL', 'BLOCKED')
            or (coverage == 'COMPLETE') != (code == 0)):
        raise ValueError('design result does not match PR scope or exit status')
    markdown = path.with_suffix('.md')
    report = markdown.read_text(encoding='utf-8')
    # Reuse the sibling's escaped findings, not its private screenshot links or raw logs.
    _, marker, findings = report.partition('\n## Findings\n')
    if not marker:
        raise ValueError('missing design findings section')
    lines = [f"Verdict: **{data['verdict']}** (supplied screenshots only; not full PR coverage).",
             f"Requested: Claude fast mode {'on' if fast else 'off'}, Codex tier `{tier}`.",
             f'Private evidence and individual observations: `{markdown}` and `{path}`.']
    for name in ('Claude', 'Codex'):
        reviewer = data['reviews'].get(name, {})
        verdict = (reviewer.get('data') or {}).get('verdict', 'unavailable')
        if coverage == 'COMPLETE' and (reviewer.get('error') or verdict not in ('findings', 'none observed')):
            raise ValueError('missing reviewer verdict in complete design review')
        lines.append(f'- {name}: {verdict}')
    if coverage == 'COMPLETE' and (not data['case_coverage'] or data['bundle'].get('gaps')
                                   or set(data['case_coverage'].values()) != {'COMPLETE'}):
        raise ValueError('inconsistent design case coverage')
    for case, status in data['case_coverage'].items():
        lines.append(f'- Case `{case}`: {status}')
    for gap in data['bundle'].get('gaps', []):
        lines.append(f'- Gap: {gap}')
    live(run, top, scope)
    return coverage, '\n'.join(lines) + '\n\n### Findings\n' + findings.replace('\n## ', '\n### ')


def section(run, top, inspection, error, args, tier):
    """Keep the design verdict out of the multi-code-review consensus prompt."""
    if args.design == 'off':
        return '', 0
    coverage = 'BLOCKED'
    details = ''
    try:
        if error or not inspection:
            raise ValueError(error or 'checkout or diff unavailable')
        scope, (kind, reason) = inspection
        label = json.dumps(reason, ensure_ascii=False)[1:-1].replace('`', '\\u0060')
        details = (f"Selection: {kind} (`{label}`).\n\n"
                   f"PR evidence binding (`pr`): `{json.dumps(scope)}`\n\n")
        if args.design_evidence:
            coverage, message = run_review(run, top, scope, args.design_evidence,
                                           args.fast, tier, args.timeout)
        else:
            live(run, top, scope)
            if args.design == 'auto' and kind == 'non-UI':
                coverage, message = 'SKIPPED', 'No UI changes selected by the path heuristic.'
            else:
                skill = 'ht-pr-multi-review-fast' if args.fast else 'ht-pr-multi-review'
                message = ('No approved screenshots. Supply matching evidence without repeating code reviews: '
                           f"`/{skill} {scope['url']} --design-only --design-evidence /absolute/cases.json`.")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        message = str(exc) if type(exc) is ValueError else 'could not verify the design review or PR identity'
    incomplete = coverage in ('BLOCKED', 'PARTIAL')
    if incomplete:
        print(f'UX Design Review: {coverage}; see the report for details.', file=sys.stderr)
    section_text = f'\n## UX Design Review\n\nCoverage: **{coverage}**\n\n{details}{message.strip()}\n'
    return section_text, int(incomplete and args.design == 'required')
