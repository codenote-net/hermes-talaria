"""Validate independent screenshot reviews and write private, attributed reports."""

import html
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

_STATUSES = ('ok', 'blank', 'loading', 'wrong-state', 'login', 'unclear')
_CATEGORIES = ('regression', 'new screen defect', 'intended change', 'pre-existing',
               'suggestion', 'uncertain')
_REVIEWERS = ('Claude', 'Codex')
_SCOPE = ('Scope: user-provided screenshots only, not a live test or pixel diff. '
          'Behavior is unverified except for user-attested action/result records.')

CONTRACT = """Return only one JSON object, exactly these fields, all strings nonempty:
{"verdict":"findings","observations":[{"image":"exact basename","status":"ok","detail":"specific visible element and location or obstruction"}],
"findings":[{"case":"exact case ID","category":"regression","basis":"visual","evidence":"region and visible difference or evidence","impact":"effect on user","recommendation":"specific next step","confidence":"your confidence","severity":"your native severity"}]}
Exactly one concrete observation per image, even without findings. Mark unusable images
blank, loading, wrong-state, login or unclear instead of ok. Do not invent observations.
Use only usable evidence; findings need a usable after. Regression requires a usable before too.
Categories: regression, new screen defect, intended change, pre-existing, suggestion, uncertain.
Observations and visual findings describe stills only. Never infer behavior; use basis
interaction for behavioral claims only if supported by that case's attested action AND result.
Verdict: findings if any entries; for [] use none observed if all images ok, else undetermined."""


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate JSON key')
    return obj


def _fields(row, keys):
    if not isinstance(row, dict) or row.keys() != set(keys.split()):
        raise ValueError(f'expected fields: {keys}')
    for key, value in row.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'expected nonempty string: {key}')
        value.encode('utf-8')  # Reject unpaired surrogates before writing either report.


def _attested(case):
    return all(isinstance(case.get(k), str) and case[k].strip() for k in ('action', 'result'))


# Catch obvious contradictions; free text cannot establish actual image access or behavior.
_BEHAVIOR = re.compile(r'\b(?:tab skips|focus (?:jumps|moves|is trapped)|keyboard navigation fails|'
                       r'(?:clicking|tapping|pressing) .+? (?:opens|does nothing|fails|navigates))\b', re.I)
_OBSTRUCTION = re.compile(r'(?:blank(?: white| black)?|loading|login|wrong[- ]state|unclear)'
                          r'(?: screen| page| wall| spinner)?(?: only)?[.!]?', re.I)
_REFUSAL = re.compile(
    r"\b(?:cannot|can't|unable to) (?:see|access|view|inspect|review) "
    r'(?:the |these |any |attached |provided )*(?:images?|screenshots?)\b|'
    r'(?:画像|スクリーンショット|キャプチャ)(?:の内容)?[をがはにも]*\s*(?:直接)?'
    r'(?:(?:(?:確認|閲覧|表示|取得|アクセス|検証|認識|参照)(?:することが)?でき|見え|見られ|読み込め|'
    r'(?:表示|添付|提供)されてい)(?:ません|ない|なかった|ず)|未確認|確認不可|なし)', re.I)


def parse(text: str, bundle: dict) -> dict:
    """Validate one model response against the staged evidence, not the other review."""
    if not isinstance(text, str):
        raise ValueError('expected JSON text')
    fence = re.fullmatch(r'```(?:json)?\s*(.*?)\s*```', text.strip(), re.I | re.S)
    try:
        data = json.loads(fence[1] if fence else text, object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError('excessive JSON nesting') from exc
    if (not isinstance(data, dict) or data.keys() != {'verdict', 'observations', 'findings'}
            or not all(isinstance(data[k], list) for k in ('observations', 'findings'))):
        raise ValueError('expected verdict, observations and findings')

    cases = {case['id']: case for case in bundle['cases']}
    expected = {image['name'] for case in cases.values() for image in case['images']}
    usable = set()
    for obs in data['observations']:
        _fields(obs, 'image status detail')
        name, status, detail = obs['image'], obs['status'], obs['detail'].strip()
        if name not in expected or status not in _STATUSES:
            raise ValueError('unknown or repeated image, or invalid status')
        expected.remove(name)
        if (detail.lower().rstrip('.') in ('ok', 'inspected', 'reviewed', 'n/a', 'looks good', name)
                or not any(c.isalnum() for c in detail) or _REFUSAL.search(detail)
                or _BEHAVIOR.search(detail) or (status == 'ok' and _OBSTRUCTION.fullmatch(detail))):
            raise ValueError('missing concrete image observation')
        if status == 'ok':
            usable.add(name)
    if expected or not data['observations']:
        raise ValueError('missing image observations')

    for finding in data['findings']:
        _fields(finding, 'case category basis evidence impact recommendation confidence severity')
        case = cases.get(finding['case'])
        if not case or finding['category'] not in _CATEGORIES:
            raise ValueError('unknown case or category')
        sides = {i['side'] for i in case['images'] if i['name'] in usable}
        if 'after' not in sides or (finding['category'] == 'regression' and 'before' not in sides):
            raise ValueError('insufficient usable screenshots for finding')
        if finding['basis'] == 'visual':
            if _BEHAVIOR.search(finding['evidence']) or _BEHAVIOR.search(finding['impact']):
                raise ValueError('a still cannot establish behavior')
        elif finding['basis'] != 'interaction' or not _attested(case):
            raise ValueError('expected visual evidence or an attested interaction')

    verdict = 'none observed' if len(usable) == len(data['observations']) else 'undetermined'
    if data['verdict'] != ('findings' if data['findings'] else verdict):
        raise ValueError('invalid or contradictory verdict')
    return data


def _md(value):
    text = html.escape(' '.join(value.split()), quote=False)
    return re.sub(r'([\\`*\[\]|_~])', r'\\\1', text)


def _coverage(statuses):
    if 'ok' not in statuses:
        return 'BLOCKED'
    return 'COMPLETE' if statuses == {'ok'} else 'PARTIAL'


def save(out: Path, bundle: dict, reviews: dict) -> str:
    """Render parsed reviews without collapsing dissent or translating severity."""
    observations = {}
    results, cases, findings = [], [], []
    for name in _REVIEWERS:
        review = reviews.get(name, {})
        data = review.get('data') if not review.get('error') else None
        verdict = data['verdict'] if data else review.get('error') or 'unavailable'
        results.append(f"- {name} ({_md(review.get('model', 'unknown'))}): {_md(verdict)}")
        if data:
            observations.update({(name, o['image']): o for o in data['observations']})
            findings.extend((name, f) for f in data['findings'])

    case_coverage = {}
    statuses = set()
    for case in bundle['cases']:
        lines, seen = [], set()
        if not any(i['side'] == 'before' for i in case['images']):
            lines.append('New screen (after-only); no regression comparison.')
        if _attested(case):
            lines.append(f"Attested: {_md(case['action'])} → {_md(case['result'])}")
        for image in case['images']:
            lines.append(f"- [{image['side']}]({quote(image['name'], safe='')})")
            for name in _REVIEWERS:
                obs = observations.get((name, image['name']))
                seen.add(obs['status'] if obs else 'unavailable')
                detail = f"{obs['status']} — {_md(obs['detail'])}" if obs else 'unavailable'
                lines.append(f'  - {name}: {detail}')
        statuses.update(seen)
        status = case_coverage[case['id']] = _coverage(seen)
        cases.extend(['', f"### {_md(case['id'])} — {status}", '', *lines])

    if bundle['gaps']:
        statuses.add('gap')
        cases.extend(['', '### Evidence gaps', '', *('- ' + _md(g) for g in bundle['gaps'])])
    coverage = _coverage(statuses)
    verdict = 'none observed' if coverage == 'COMPLETE' else 'undetermined'
    if findings:
        verdict = 'findings'
    scope = _SCOPE
    if 'pr' in bundle:
        scope += ' Screenshot PR revisions are user-attested (before: merge base; after: head).'
    summary = dict(coverage=coverage, verdict=verdict, scope=scope,
                   case_coverage=case_coverage, bundle=bundle, reviews=reviews)
    lines = ['# UX design review', '', f'Coverage: **{coverage}** · Verdict: **{verdict}**',
             '', 'Goal: ' + _md(bundle['goal']), '', scope, '', '## Reviewers', '', *results,
             '', '## Case coverage', *cases]
    sections = {'suggestion': 'Suggestions', 'uncertain': 'Uncertainties'}
    for title in ('Findings', *sections.values()):
        lines.extend(['', '## ' + title, ''])
        for name, row in findings:
            if sections.get(row['category'], 'Findings') != title:
                continue
            f = {k: _md(v) for k, v in row.items()}
            lines.extend([f"- **{name} · {f['case']} · {f['category']}** "
                          f"({f['basis']}; severity: {f['severity']}; confidence: {f['confidence']})",
                          f"  - Evidence: {f['evidence']}", f"  - Impact: {f['impact']}",
                          f"  - Recommendation: {f['recommendation']}"])
        if not lines[-1]:
            lines.append('No entries.')

    for filename, content in [('review.json', json.dumps(summary, indent=2, ensure_ascii=False)),
                              ('review.md', '\n'.join(lines))]:
        with NamedTemporaryFile('w', encoding='utf-8', dir=out, delete=False) as tmp:
            tmp.write(content + '\n')
        Path(tmp.name).replace(out / filename)
    return coverage
