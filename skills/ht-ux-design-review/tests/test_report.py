import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import report


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.bundle: dict = dict(goal='Place an order', gaps=[], cases=[
            dict(id='cart', images=[dict(name='a.png', side='before', sha256='a' * 64),
                                    dict(name='b.png', side='after', sha256='b' * 64)]),
            dict(id='thanks', images=[dict(name='c.png', side='after', sha256='c' * 64)]),
        ])
        self.obs: list[dict] = [
            dict(image='a.png', status='ok', detail='Order label fits in the footer.'),
            dict(image='b.png', status='ok', detail='Footer shows only Ord.'),
            dict(image='c.png', status='ok', detail='Green check above receipt.')]
        self.issue = dict(case='cart', category='regression', basis='visual',
                          evidence='Footer clips Order to Ord.', impact='Action is ambiguous.',
                          recommendation='Widen the button.', severity='major', confidence='high')
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)

    def response(self, *findings):
        verdict = 'none observed' if all(o['status'] == 'ok' for o in self.obs) else 'undetermined'
        return dict(verdict='findings' if findings else verdict,
                    observations=self.obs, findings=list(findings))

    def parsed(self, *findings):
        return report.parse(json.dumps(self.response(*findings)), self.bundle)

    def save(self, expected, verdict, claude=None, codex=None):
        reviews = {name: dict(model=model, data=data, error='' if data else 'timeout')
                   for name, model, data in [('Claude', 'model-a', claude), ('Codex', 'model-b', codex)]}
        self.assertEqual(report.save(self.out, self.bundle, reviews), expected)
        md, raw = self.out / 'review.md', self.out / 'review.json'
        for path in (md, raw):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        data = json.loads(raw.read_text())
        self.assertEqual(data['bundle'], self.bundle)
        self.assertEqual(data['reviews'], reviews)
        self.assertEqual(data['coverage'], expected)
        self.assertEqual(data['verdict'], verdict)
        return md.read_text()

    def test_contract_and_json_fence(self):
        response = self.response(self.issue)
        for field in (*response, *self.obs[0], *self.issue):
            self.assertIn(field, report.CONTRACT)
        text = '```json\n' + json.dumps(response) + '\n```'
        self.assertEqual(report.parse(text, self.bundle), response)

    def test_malformed_refused_or_contradictory(self):
        good = json.dumps(self.response())
        for text in ('', 'I cannot access these images.', 'null', '{}', good + ' commentary',
                     '{"verdict":"refused",' + good[1:],
                     json.dumps(dict(self.response(), refusal='cannot inspect')),
                     json.dumps(dict(self.response(), verdict='refused')),
                     json.dumps(dict(self.response(), verdict='findings')),
                     json.dumps(dict(self.response(self.issue), verdict='none observed')),
                     json.dumps(dict(self.response(), observations={})),
                     json.dumps(dict(self.response(), findings=[None]))):
            with self.subTest(text=text), self.assertRaises(ValueError):
                report.parse(text, self.bundle)

    def test_requires_exact_image_coverage(self):
        for observations in (self.obs[:-1], self.obs + self.obs[:1],
                             self.obs[:2] + [dict(self.obs[2], image='other.png')]):
            with self.subTest(obs=observations), self.assertRaises(ValueError):
                report.parse(json.dumps(dict(self.response(), observations=observations)), self.bundle)

    def test_requires_concrete_observation_and_explicit_status(self):
        original = self.obs[0]
        for fields in (dict(status='maybe'), dict(status=None), dict(detail=' '),
                       dict(detail='inspected'), dict(detail='I cannot see the image.'), dict(detail='ok'),
                       dict(detail='Loading screen only.'), dict(detail='Blank white screen.'),
                       dict(detail='\ud800'), dict(image=[])):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.obs[0] = dict(original, **fields)
                self.parsed()

    def test_japanese_refusals_do_not_count_as_inspection(self):
        for detail in ('画像を確認できません。', '添付されたスクリーンショットは見られませんでした。',
                       '画像が表示されていません。', '画像を読み込めないため判断できません。',
                       'スクリーンショットにアクセスできません。', '画像は未確認です。'):
            with self.subTest(detail=detail), self.assertRaises(ValueError):
                self.obs[0]['detail'] = detail
                self.parsed()
        self.obs[0]['detail'] = '画像の右下に「注文する」ボタンがあり、価格は確認できません。'
        self.assertEqual(self.parsed()['verdict'], 'none observed')

    def test_short_localized_obstruction(self):
        self.obs[0].update(status='blank', detail='全面白')
        self.assertEqual(self.parsed()['verdict'], 'undetermined')

    def test_requires_complete_finding(self):
        for key in self.issue:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.parsed(dict(self.issue, **{key: ' '}))
        for bad in (dict(case='missing'), dict(category='bug'), dict(basis='guess'),
                    dict(case='thanks'), dict(image='unknown.png'), dict(confidence=1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.parsed(dict(self.issue, **bad))
        self.obs[0].update(status='blank', detail='Solid white frame.')
        with self.assertRaises(ValueError):
            self.parsed(self.issue)

    def test_only_attested_interactions(self):
        issue = dict(self.issue, basis='interaction', evidence='Tab skips Order in the footer.')
        self.bundle['cases'][1].update(action='Tab', result='Receipt focused')
        with self.assertRaises(ValueError):
            self.parsed(dict(issue, basis='visual'))
        for action, result in [('', ''), ('Tab', ' '), ('', 'Order skipped')]:
            self.bundle['cases'][0].update(action=action, result=result)
            with self.assertRaises(ValueError):
                self.parsed(issue)
        self.bundle['cases'][0].update(action='Tab', result='Order skipped')
        md = self.save('PARTIAL', 'findings', self.parsed(issue))
        self.assertIn('Order skipped', md)
        self.assertIn(issue['evidence'], md)

    def test_complete_and_attributed_with_native_severities(self):
        claude = self.parsed(self.issue, dict(self.issue, category='pre-existing'),
                             dict(self.issue, category='intended change'))
        codex = self.parsed(dict(self.issue, case='thanks', category='new screen defect'),
                            dict(self.issue, category='suggestion', evidence='Small footer icon.'),
                            dict(self.issue, category='uncertain', evidence='Shadow or border?'))
        md = self.save('COMPLETE', 'findings', claude, codex)
        for value in ('user-provided screenshots', 'live', 'pixel diff', 'Place an order',
                      '[before](a.png)', '[after](b.png)', '[after](c.png)', 'after-only',
                      'model-a', 'model-b', 'cart', 'thanks', *self.issue.values(),
                      'intended change', 'pre-existing', 'new screen defect'):
            self.assertIn(value, md)
        self.assertNotIn('P1', md)
        findings, suggestions = md.split('## Suggestions')
        self.assertIn('Claude', findings.split('## Findings')[1])
        self.assertNotIn('Small footer icon.', findings)
        self.assertIn('Small footer icon.', suggestions)
        self.assertIn('Codex', suggestions)
        self.assertIn('Shadow or border?', md.split('## Uncertainties')[1])

    def test_complete_without_findings(self):
        md = self.save('COMPLETE', 'none observed', self.parsed(), self.parsed())
        self.assertIn('none observed', md)
        self.assertIn('unverified', md)

    def test_preserves_single_reviewer_findings(self):
        md = self.save('PARTIAL', 'findings', codex=self.parsed(self.issue))
        for value in ('timeout', 'Codex', self.issue['evidence'], self.obs[1]['detail']):
            self.assertIn(value, md)

    def test_single_clean_review_is_inconclusive(self):
        self.save('PARTIAL', 'undetermined', self.parsed())

    def test_gaps_prevent_clean_verdict(self):
        self.bundle['gaps'] = ['Missing tablet capture']
        md = self.save('PARTIAL', 'undetermined', self.parsed(), self.parsed())
        self.assertIn('Missing tablet capture', md)

    def test_unusable_status_reduces_case_coverage(self):
        good = self.parsed()
        for status in ('blank', 'loading', 'wrong-state', 'login', 'unclear'):
            with self.subTest(status=status):
                self.obs[2].update(status=status, detail='Receipt content is not visible.')
                md = self.save('PARTIAL', 'undetermined', good, self.parsed())
                self.assertIn(status, md)
                self.assertIn('cart — COMPLETE', md)
                self.assertIn('thanks — PARTIAL', md)

    def test_nothing_usable_is_blocked(self):
        for o in self.obs:
            o.update(status='loading', detail='Only a centered spinner.')
        md = self.save('BLOCKED', 'undetermined', self.parsed(), self.parsed())
        self.assertIn('Only a centered spinner.', md)

    def test_no_response_is_blocked(self):
        self.save('BLOCKED', 'undetermined')

    def test_no_staged_cases_are_blocked(self):
        self.bundle.update(cases=[], gaps=['No valid images'])
        self.assertEqual(report.save(self.out, self.bundle, {}), 'BLOCKED')
        self.assertIn('No valid images', (self.out / 'review.md').read_text())

    def test_untrusted_text_cannot_add_headings_or_remote_images(self):
        self.bundle['goal'] = 'Order\n## Forged\n![x](https://example.org/) <img src=x>'
        md = self.save('BLOCKED', 'undetermined')
        for value in ('\n## Forged', '![x](', '<img'):
            self.assertNotIn(value, md)
