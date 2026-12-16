import base64
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import evidence
import review_design as runner
from test_evidence import png


class PRIntegrationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.file = self.home / 'cases.json'
        (self.home / 'private.png').write_bytes(png())
        self.pr = dict(url='https://github.com/Org/project.name/pull/2', base_oid='a' * 40,
                       head_oid='b' * 40, merge_base_oid='c' * 40)
        case = dict(id='home', route='/', state='ready', viewport='390x844', scale=2,
                    theme='dark', locale='en', new=True, after='private.png')
        self.manifest = dict(version=1, goal='private goal', cases=[case], pr=self.pr)
        self.file.write_text(json.dumps(self.manifest))
        self.args = ['--evidence', str(self.file), '--pr-scope', json.dumps(self.pr), '--timeout', '37']
        self.reply = json.dumps(dict(verdict='none observed', findings=[], observations=[
            dict(image='01.png', status='ok', detail='Private observation in the footer.')]))
        init = dict(type='system', subtype='init', model=runner.CLAUDE_MODEL, tools=[])
        result = dict(type='result', is_error=False, result=self.reply)
        self.claude = subprocess.CompletedProcess([], 0, json.dumps(init) + '\n' + json.dumps(result), 'private log')
        self.codex = subprocess.CompletedProcess([], 0, self.reply, 'private log')

    def invoke(self, args, replies=()):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(Path, 'home', return_value=self.home), redirect_stdout(out), redirect_stderr(err), \
             patch.object(subprocess, 'run', side_effect=replies) as run:
            try:
                code = runner.main(args)
            except SystemExit as exc:
                code = exc.code
        for secret in ('private goal', 'private.png', 'Private observation', 'private log',
                       base64.b64encode(png()).decode()):
            self.assertNotIn(secret, out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue(), run.call_args_list

    def test_report_pointer_and_exit_status_for_all_coverage_levels(self):
        failed = subprocess.CompletedProcess([], 1, 'private goal', 'private log')
        for coverage, status, replies in [('COMPLETE', 0, [self.claude, self.codex]),
                                          ('PARTIAL', 1, [self.claude, failed]),
                                          ('BLOCKED', 1, [failed, failed])]:
            with self.subTest(coverage=coverage), patch.object(evidence, '_read', wraps=evidence._read) as read:
                code, out, err, calls = self.invoke(self.args, replies)
                self.assertEqual(code, status, err)
                self.assertEqual([c.args[0] for c in read.call_args_list], [self.file, Path('private.png')])
                self.assertEqual(len(calls), 2)
                self.assertIn('Sending approved images', err)
                path = Path(json.loads(out)['report'])
                self.assertEqual(out.splitlines(), [out.strip()])
                self.assertEqual(json.loads(out), {'report': str(path.absolute())})
                self.assertEqual(path.name, 'review.json')
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                report = json.loads(path.read_text())
                self.assertEqual(report['bundle']['pr'], self.pr)
                self.assertEqual(report['coverage'], coverage)

    def test_profiles_are_per_invocation_without_probe_or_retry(self):
        for tier in ('default', 'priority', 'ultrafast', None):
            args = self.args + (['--fast-tier', tier] if tier else [])
            with self.subTest(tier=tier):
                code, _, err, calls = self.invoke(args, [self.claude, self.codex])
                self.assertEqual(code, 0, err)
                self.assertEqual([c.kwargs['timeout'] for c in calls], [37, 37])
                claude, codex = [c.args[0] for c in calls]
                self.assertIn('--restricted', claude)
                self.assertEqual(claude[claude.index('--effort') + 1], 'high')
                self.assertEqual('--settings' in claude, tier is not None)
                if tier:
                    self.assertEqual(claude[claude.index('--settings') + 1], '{"fastMode":true}')
                self.assertIn('read-only', codex)
                self.assertIn('model_reasoning_effort="high"', codex)
                self.assertEqual([v for v in codex if v.startswith('service_tier=')],
                                 [f'service_tier="{tier or "default"}"'])
                for call in calls:
                    self.assertNotIn(self.pr['url'], call.kwargs['input'])

    def reject(self, args):
        with patch.object(evidence, '_read', wraps=evidence._read) as read:
            code, out, _, calls = self.invoke(args)
        self.assertEqual((code, calls), (2, []))
        if '--pr-scope' in args:
            self.assertEqual(out, '')
        self.assertTrue(all(c.args[0] == self.file for c in read.call_args_list))
        self.assertFalse(list(self.home.rglob('01.png')))

    def test_identity_is_required_before_image_access(self):
        no_pr = {k: v for k, v in self.manifest.items() if k != 'pr'}
        for obj in [no_pr, dict(self.manifest, extra=True), dict(self.manifest, version=2),
                    dict(self.manifest, pr=dict(self.pr, url=self.pr['url'] + '1')),
                    *(dict(self.manifest, pr=dict(self.pr, **{key: 'd' * 40}))
                      for key in ('base_oid', 'head_oid', 'merge_base_oid'))]:
            self.file.write_text(json.dumps(obj))
            self.reject(self.args)
        for key in ('pr', 'url'):
            self.file.write_text(json.dumps(self.manifest).replace(f'"{key}":', f'"{key}":null,"{key}":'))
            self.reject(self.args)

    def test_invalid_scope_even_if_identical_or_standalone(self):
        for pr in [None, [], {}, dict(self.pr, extra=True), dict(self.pr, head_oid=123),
                   dict(self.pr, base_oid='a' * 39), dict(self.pr, merge_base_oid='C' * 40),
                   *(dict(self.pr, url=url) for url in (True, 'http://github.com/a/b/pull/2',
                     self.pr['url'] + '/', self.pr['url'] + '?q', 'https://github.com/a/b/pull/01'))]:
            self.file.write_text(json.dumps(dict(self.manifest, pr=pr)))
            self.reject(self.args[:3] + [json.dumps(pr)])
            self.reject(self.args[:2])

    def test_bad_cli_input_and_storage_failure_print_no_pointer(self):
        self.reject(self.args[:3] + ['{"url":null,' + self.args[3][1:]])
        self.reject(self.args[:3] + ['{'])
        self.reject(self.args[:2] + ['--fast-tier', 'priority'])
        self.reject(self.args + ['--fast-tier', 'other'])
        self.reject(self.args + ['--goal', 'read'])
        self.reject(self.args[2:] + ['--goal', 'read', '--after', str(self.home / 'private.png')])
        with patch.object(runner, 'save', side_effect=OSError('private log')):
            code, out, _, _ = self.invoke(self.args, [self.claude, self.codex])
            self.assertEqual((code, out), (2, ''))

    def test_standalone_manifest_with_attestation_keeps_human_output(self):
        code, out, err, calls = self.invoke(self.args[:2], [self.claude, self.codex])
        self.assertEqual(code, 0, err)
        self.assertIn('Private evidence:', out)
        self.assertIn('COMPLETE: ', out)
        self.assertTrue(out.strip().endswith('/review.md'))
        self.assertNotIn('--settings', calls[0].args[0])
        self.assertIn('service_tier="default"', calls[1].args[0])
        path, = self.home.rglob('review.json')
        report = json.loads(path.read_text())
        self.assertEqual(report['bundle']['pr'], self.pr)
        self.assertIn('not a live test', report['scope'])
        self.assertIn('PR revisions are user-attested', report['scope'])
