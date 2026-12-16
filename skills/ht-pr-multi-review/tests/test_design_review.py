import contextlib
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import review_pr as review
import pr_design as design


class DesignIntegration(unittest.TestCase):
    url = 'https://github.com/example/project/pull/7'

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.repo, text=True).strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / 'project'
        self.repo.mkdir()
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'commit.gpgsign', 'false')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.com')
        self.git('config', 'core.hooksPath', '/dev/null')
        self.before = self.commit('page.css')
        self.git('switch', '-q', '-c', 'topic')
        self.git('mv', 'page.css', 'archive.md')
        self.git('commit', '-qm', 'rename')
        self.head = self.git('rev-parse', 'HEAD')
        self.git('switch', '-q', 'main')
        self.base = self.commit('server/other.py')
        self.git('update-ref', 'refs/remotes/origin/main', self.base)
        self.meta = dict(url=self.url, number=7, title='Rename', baseRefName='main',
                         baseRefOid=self.base, headRefOid=self.head)
        self.scope = dict(url=self.url, base_oid=self.base, head_oid=self.head, merge_base_oid=self.before)
        self.evidence = self.root / 'bundle' / 'private case.json'
        self.evidence.parent.mkdir()
        self.evidence.write_text('{}')
        self.calls = []
        self.result = 'COMPLETE'
        self.moved = 0
        self.fail_checkout = self.fail_restore = False
        self.views = 0

    def commit(self, path):
        f = self.repo / path
        f.parent.mkdir(exist_ok=True, parents=True)
        f.write_text('content')
        self.git('add', path)
        self.git('commit', '-qm', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def invoke(self, *args, expected=0):
        original = review.run
        report = self.root / 'output.md'

        def run(cmd, seconds, cwd, *, stdout_only=False, report_codes=(0,)):
            self.calls.append(cmd)
            if cmd[:3] == ['gh', 'repo', 'view']:
                return 0, 'example/project'
            if cmd[:3] == ['gh', 'pr', 'view']:
                self.assertTrue(stdout_only)
                self.views += 1
                obj = dict(self.meta, headRefOid='f' * 40) if self.views == self.moved else self.meta
                return 0, json.dumps(obj)
            if cmd[:3] == ['gh', 'pr', 'checkout']:
                if self.fail_checkout:
                    return 1, 'checkout problem'
                self.git('checkout', '-q', '--detach', self.head)
                return 0, ''
            if cmd[:2] == ['git', 'fetch']:
                return 0, ''
            if self.fail_restore and cmd[:2] == ['git', 'checkout']:
                return 1, 'restore problem'
            if cmd[0] == 'git':
                return original(cmd, seconds, cwd, stdout_only=stdout_only)
            if cmd[:3] == ['codex', 'debug', 'models']:
                return 0, json.dumps([{'slug': review.CODEX_MODEL, 'service_tiers': [{'id': 'priority'}]}])
            if cmd[0] in ('claude', 'codex'):
                if cmd[2] == 'exec':
                    if not self.fail_restore:
                        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
                    context = Path(cmd[-1].removeprefix('Read ').split('. Summarize', 1)[0]).read_text()
                    self.assertNotIn('UX Design Review', context)
                    return 0, 'code consensus'
                return 0, 'raw code review'
            self.assertIn('--pr-scope', cmd)
            self.assertTrue(stdout_only)
            if self.result == 'real-blocked':
                return original(cmd, seconds, cwd, stdout_only=stdout_only, report_codes=report_codes)
            self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
            self.assertEqual(json.loads(cmd[cmd.index('--pr-scope') + 1]), self.scope)
            self.assertEqual(cmd[cmd.index('--evidence') + 1], str(self.evidence))
            self.assertFalse(Path(cwd).resolve().is_relative_to(self.repo))
            if self.result == 'error':
                return 2, 'BLOCKED: invalid evidence'
            if self.result == 'malformed':
                return 0, 'bad json'
            folder = self.root / '.local/share/hermes-talaria/ux-design-review/run'
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'review.md').write_text('# UX design review\n\n## Findings\n\n- Claude only: clipped button\n')
            obj = dict(coverage=self.result, verdict='findings', bundle={'pr': self.scope},
                       reviews={'Claude': {'data': {'verdict': 'findings'}, 'error': ''},
                                'Codex': {'data': {'verdict': 'none observed'}, 'error': ''}},
                       case_coverage={'home': self.result})
            path = folder / 'review.json'
            path.write_text(json.dumps(obj))
            return int(self.result != 'COMPLETE'), json.dumps({'report': str(path)})

        err = StringIO()
        with patch.object(review, 'run', side_effect=run), patch.object(review, 'require_tools'), \
             patch.object(review, 'require_auth'), patch.object(Path, 'cwd', return_value=self.repo), \
             patch.object(Path, 'home', return_value=self.root), contextlib.redirect_stderr(err), \
             contextlib.redirect_stdout(StringIO()), \
             patch.object(sys, 'argv', ['review_pr.py', self.url, '--output', str(report), *args]):
            self.assertEqual(review.main(), expected, err.getvalue())
        text = report.read_text()
        if '--design-only' not in args and not self.fail_checkout:
            self.assertEqual(text.count('raw code review'), 4)
            self.assertIn('code consensus', text)
        if not self.fail_restore:
            self.assertEqual(self.git('branch', '--show-current'), 'main')
        return text, err.getvalue()

    def design_calls(self):
        return [cmd for cmd in self.calls if '--pr-scope' in cmd]

    def test_auto_renamed_ui_missing_evidence(self):
        text, err = self.invoke()
        for value in ('BLOCKED', self.before, self.base, self.head, '--design-only', 'page.css'):
            self.assertIn(value, text)
        self.assertIn('BLOCKED', err)
        self.assertFalse(self.design_calls())

    def test_auto_backend_and_required_override(self):
        self.git('switch', '-q', '-c', 'server-only')
        self.head = self.meta['headRefOid'] = self.commit('server/routes.py')
        self.git('switch', '-q', 'main')
        self.assertIn('SKIPPED', self.invoke()[0])
        self.assertIn('BLOCKED', self.invoke('--design', 'required', expected=1)[0])
        self.assertFalse(self.design_calls())

    def test_off_uses_original_path(self):
        text, err = self.invoke('--design', 'off')
        self.assertNotIn('UX Design Review', text)
        self.assertFalse(err)
        self.assertEqual(self.views, 1)
        self.assertFalse(any('merge-base' in cmd or 'baseRefOid' in cmd[-1] for cmd in self.calls))

    def test_fast_once_restored_and_separate_from_synthesis(self):
        text, _ = self.invoke('--fast', '--timeout', '42', '--design-evidence', str(self.evidence))
        self.assertIn('Claude only: clipped button', text)
        self.assertEqual((self.root / 'output.md').stat().st_mode & 0o777, 0o600)
        self.assertIn('COMPLETE', text)
        self.assertIn('review.md', text)
        self.assertEqual(self.calls.count(['codex', 'debug', 'models']), 1)
        cmd, = self.design_calls()
        self.assertEqual(cmd[cmd.index('--fast-tier') + 1], 'priority')
        self.assertEqual(cmd[cmd.index('--timeout') + 1], '42')
        self.assertEqual(self.views, 3)

    def test_partial_error_and_malformed_are_incomplete(self):
        for result in ('PARTIAL', 'error', 'malformed'):
            self.result = result
            with self.subTest(result=result):
                text, err = self.invoke('--design-evidence', str(self.evidence), expected=1)
                self.assertIn('PARTIAL' if result == 'PARTIAL' else 'BLOCKED', text)
                self.assertTrue(err)
                self.assertNotIn('--fast-tier', self.design_calls()[-1])

    def test_real_child_exit_one_preserves_machine_output_despite_stderr(self):
        self.result = 'real-blocked'
        case = dict(id='empty', route='/', state='ready', viewport='360x640', locale='en',
                    scale=1, theme='light', new=True, after='absent.png')
        self.evidence.write_text(json.dumps(dict(version=1, goal='Read', cases=[case], pr=self.scope)))
        with patch.dict(os.environ, HOME=str(self.root)):
            text, _ = self.invoke('--design-only', '--design-evidence', str(self.evidence), expected=1)
        self.assertIn('BLOCKED', text)
        self.assertIn('Gap: empty: after PNG missing', text)
        self.assertIn('review.json', text)

    def test_stale_before_and_after_review(self):
        for at in (2, 3):
            self.views = 0
            self.moved = at
            self.calls.clear()
            text, _ = self.invoke('--design-evidence', str(self.evidence), expected=1)
            self.assertIn('BLOCKED', text)
            self.assertNotIn('clipped button', text)
            self.assertEqual(len(self.design_calls()), at - 2)

    def test_rejected_input_or_missing_skill(self):
        for path in (self.repo / 'archive.md', self.evidence):
            with patch.object(design, 'RUNNER', self.root / 'missing.py'):
                self.assertIn('BLOCKED', self.invoke('--design-evidence', str(path), expected=1)[0])
        self.assertFalse(self.design_calls())

    def test_checkout_alias_cannot_supply_evidence_or_runner(self):
        alias = self.repo.with_name('PROJECT')
        if not alias.exists():
            alias.symlink_to(self.repo, target_is_directory=True)
        self.assertTrue(alias.samefile(self.repo))
        for runner, manifest in ((design.RUNNER, alias / 'page.css'),
                                 (alias / 'page.css', self.evidence)):
            with self.subTest(runner=runner), patch.object(design, 'RUNNER', runner):
                run = Mock(side_effect=AssertionError('must reject before running commands'))
                with self.assertRaises(ValueError):
                    design.run_review(run, self.repo, self.scope, manifest, False, 'default', 10)
                run.assert_not_called()

    def test_checkout_or_restore_failure(self):
        for failure in ('fail_checkout', 'fail_restore'):
            setattr(self, failure, True)
            text, _ = self.invoke('--design-evidence', str(self.evidence), expected=1)
            self.assertIn('BLOCKED', text)
            self.assertFalse(self.design_calls())
            setattr(self, failure, False)

    def test_wrong_checkout_and_unavailable_base(self):
        for field in ('headRefOid', 'baseRefOid'):
            with patch.dict(self.meta, {field: '1' * 40}):
                text, _ = self.invoke('--design-evidence', str(self.evidence), expected=1)
                self.assertIn('BLOCKED', text)
        self.assertFalse(self.design_calls())

    def test_resume_without_checkout_or_code_review(self):
        text, _ = self.invoke('--design-only', '--design-evidence', str(self.evidence))
        self.assertIn('COMPLETE', text)
        self.assertNotIn('code consensus', text)
        self.assertFalse(any('checkout' in c or c[0] in ('claude', 'codex') for c in self.calls))
        self.assertEqual(len(self.design_calls()), 1)

    def test_invalid_combination_before_auth(self):
        alias = self.evidence.with_name(self.evidence.name.upper())
        if not alias.exists():
            alias.hardlink_to(self.evidence)
        for args in (['--design', 'off', '--design-evidence', 'file'], ['--design-only'],
                     ['--design-evidence', str(self.evidence), '--output', str(alias)],
                     ['--design-evidence', str(self.evidence), '--output', str(self.evidence)]):
            with patch.object(sys, 'argv', ['review_pr.py', self.url, *args]), \
                 patch.object(review, 'require_auth') as auth, contextlib.redirect_stderr(StringIO()), \
                 self.assertRaises(SystemExit) as exit_code:
                review.main()
            self.assertEqual(exit_code.exception.code, 2)
            auth.assert_not_called()

    def test_scope_heuristics(self):
        for path in ('app/view.tsx', 'shared/button.vue', 'src/locales/ja.json', 'icon.svg',
                     'templates/nav.html', 'ui/app.js', 'src/pages/index.astro', 'style.scss', 'public/a.woff2'):
            self.assertEqual(design.classify([path])[0], 'UI', path)
        self.assertEqual(design.classify(['backend/a.py', 'README.md'])[0], 'non-UI')
        self.assertEqual(design.classify(['README.md', 'src/shared.ts'])[0], 'unknown')
