import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
import review_design as runner


class TransportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        images = [{'name': '1.png', 'side': 'before'}, {'name': '2.png', 'side': 'after'}]
        for image in images:
            (self.out / image['name']).write_bytes(image['side'].encode())
        self.bundle = {'cases': [{'id': 'home', 'images': images}], 'goal': '読む', 'gaps': []}

    def test_shared_input_and_restricted_transports(self):
        claude, stream = runner.request('Claude', self.bundle, self.out)
        blocks = json.loads(stream)['message']['content']
        self.assertEqual([base64.b64decode(block['source']['data']) for block in blocks[:-1]],
                         [b'before', b'after'])
        self.assertEqual(claude[claude.index('--tools') + 1], '')
        for flag in ('--safe-mode', '--restricted', '--no-session-persistence', '--strict-mcp-config'):
            self.assertIn(flag, claude)
        codex, prompt = runner.request('Codex', self.bundle, self.out)
        self.assertEqual(codex[codex.index('--sandbox') + 1], 'read-only')
        self.assertIn('--ignore-user-config', codex)
        self.assertIn('--ephemeral', codex)
        self.assertNotIn('--yolo', codex)
        self.assertIn('service_tier="default"', codex)
        self.assertEqual([codex[i + 1] for i, arg in enumerate(codex) if arg == '-i'], ['1.png', '2.png'])
        self.assertEqual(codex[-1], '-')
        for text in (blocks[-1]['text'], prompt):
            self.assertIn('読む', text)
            self.assertLess(text.index('1.png'), text.index('2.png'))
            self.assertNotIn(str(self.out), text)

    def test_claude_requires_one_successful_result_and_no_tools(self):
        init = {'type': 'system', 'subtype': 'init', 'model': runner.CLAUDE_MODEL, 'tools': []}
        result = {'type': 'result', 'is_error': False, 'result': 'reply'}
        def stream(*messages):
            return '\n'.join(map(json.dumps, messages))
        self.assertEqual(runner.claude_result(stream(init, result)), 'reply')
        for events in ([init], [init, dict(result, is_error=True)], [init, result, result],
                       [dict(init, tools=['Bash']), result], [dict(init, model='other'), result]):
            with self.subTest(events=events), self.assertRaises(ValueError):
                runner.claude_result(stream(*events))

    def test_failures_preserve_diagnostics_without_retry(self):
        for failure in (FileNotFoundError(), subprocess.TimeoutExpired('cmd', 5, stderr=b'deadline'),
                        subprocess.CompletedProcess([], 1, 'partial', 'error'),
                        subprocess.CompletedProcess([], 0, '', 'notice')):
            with self.subTest(failure=failure), patch.object(subprocess, 'run') as run:
                if isinstance(failure, Exception):
                    run.side_effect = failure
                else:
                    run.return_value = failure
                result = runner.review('Codex', self.bundle, self.out, 5)
                self.assertTrue(result['error'])
                self.assertIsNone(result['data'])
                run.assert_called_once()
                self.assertEqual(run.call_args.kwargs['timeout'], 5)
                if isinstance(failure, subprocess.TimeoutExpired):
                    self.assertIn('deadline', (self.out / 'codex.stderr').read_text())

    def test_no_implicit_provider_override(self):
        with patch.dict(os.environ, {'ANTHROPIC_BASE_URL': 'https://example.org',
                                     'OPENAI_BASE_URL': 'https://example.org'}):
            with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', '')) as run:
                runner.review('Claude', self.bundle, self.out, 60)
                env = run.call_args.kwargs['env']
                self.assertNotIn('ANTHROPIC_BASE_URL', env)
                self.assertNotIn('OPENAI_BASE_URL', env)

    def test_no_model_calls_when_no_images_are_usable(self):
        with patch.object(runner, 'review') as call, patch.object(Path, 'home', return_value=self.out):
            code = runner.main(['--after', str(self.out / 'missing.png'), '--goal', 'Read'])
            self.assertNotEqual(code, 0)
            call.assert_not_called()

    def test_both_reviewers_attempted_and_private_reports_retained(self):
        failure = {'model': 'test', 'error': 'unavailable', 'data': None}
        with patch.object(Path, 'home', return_value=self.out), \
             patch.object(runner, 'stage', return_value=self.bundle), \
             patch.object(runner, 'review', return_value=failure) as call:
            code = runner.main(['--after', 'page.png', '--goal', 'Read'])
        self.assertEqual(code, 1)
        self.assertEqual([c.args[0] for c in call.call_args_list], ['Claude', 'Codex'])
        path, = self.out.rglob('review.json')
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(json.loads(path.read_text())['coverage'], 'BLOCKED')
        self.assertTrue(path.with_suffix('.md').is_file())


if __name__ == '__main__':
    unittest.main()
