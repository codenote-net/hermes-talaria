import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
CLI = HERE.parent / 'scripts/ht_ux_writing.py'
JA = 'apps/settings/locales/ja.json'


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.root = self.home / 'product'
        shutil.copytree(HERE / 'fixtures/product', self.root)
        self.git('init', '-q')
        self.git('config', 'commit.gpgsign', 'false')
        self.git('config', 'user.email', 'test@example.org')
        self.git('config', 'user.name', 'Test')
        self.commit()
        self.number = 0
        self.label = self.root / JA
        self.original = self.label.read_bytes()

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, text=True).strip()

    def commit(self):
        self.git('add', '-f', '.')
        self.git('commit', '-qm', 'fixture')

    def cli(self, *args, fail=False):
        self.number += 1
        out = self.home / str(self.number)
        proc = subprocess.run([sys.executable, '-B', CLI, *args, '--repo', self.root,
                               '--out', out], cwd=self.home, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2 if fail else 0, proc.stderr)
        return out

    def approve(self, status='approved'):
        docs = self.root / 'docs/content'
        docs.mkdir(parents=True)
        rule = dict(id='logout', locale='ja', scope=['ui'], description='End session',
                    preferred='ログアウト', alternatives=['サインアウト'], exceptions=['Quotes'],
                    status=status, decision_ref='D1')
        (docs / 'glossary.yaml').write_text(yaml.safe_dump({'terms': [rule]}))
        (docs / 'decisions.md').write_text('D1: UI logout approved by Editor on 2026-01-01')
        self.commit()
        self.checks = self.home / 'checks.json'
        self.checks.write_text(json.dumps([dict(path=JA, key='/logout', rule='logout',
                                                scope='ui', decision_ref='D1',
                                                evidence='Editor, decisions.md D1',
                                                context='view.tsx:7 ends the session',
                                                all_uses_verified=True)]))
        return ['fix', '--checks', self.checks]

    def test_read_only(self):
        audit = self.cli('audit') / 'audit.json'
        data = json.loads(audit.read_text())
        self.assertEqual(data['counts']['ja']['サインアウト'], 2)
        self.assertEqual(data['counts']['en']['Sign out'], 1)
        out = self.cli('propose', '--audit', audit)
        self.assertIn('解除', (out / 'proposals.md').read_text())
        self.assertFalse(json.loads((self.cli('audit', '--baseline', audit) / 'audit.json').read_text())['delta'])
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.label.write_text('{}')
        self.cli('propose', '--audit', audit, fail=True)

    def test_review(self):
        self.label.write_bytes(self.original.replace(b'"logout":', b'"logout": "Changed", "extra":', 1))
        self.commit()
        self.label.write_text('{}')
        report = self.cli('review', '--base', 'HEAD~1') / 'review.json'
        self.assertEqual({r['key'] for r in json.loads(report.read_text())['rows']}, {'/extra', '/logout'})
        self.cli('review', '--base', 'missing', fail=True)

    def test_apply_only_verified_leaf(self):
        args = self.approve()
        self.assertEqual((self.cli('fix') / 'changes.patch').read_bytes(), b'')
        out = self.cli(*args)
        self.assertEqual(self.label.read_bytes(), self.original)
        self.assertIn('ログアウト', (out / 'changes.patch').read_text())
        applied = self.cli(*args, '--apply', '--preview', out / 'preview.json')
        self.assertTrue((applied / 'audit.json').exists())
        self.assertEqual(self.label.read_bytes(), self.original.replace('サインアウト'.encode(), 'ログアウト'.encode(), 1))
        self.assertEqual(self.git('diff', '--name-only'), JA)
        self.assertEqual((self.cli(*args) / 'changes.patch').read_bytes(), b'')
        self.commit()
        self.assertEqual((self.cli(*args) / 'changes.patch').read_bytes(), b'')

    def test_output_inside_target_rejected(self):
        out = self.root / 'reports'
        result = subprocess.run([sys.executable, '-B', CLI, 'audit', '--repo', self.root,
                                 '--out', out], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(out.exists())

    def test_existing_work_is_preserved(self):
        args = self.approve()
        self.label.write_bytes(self.original + b' ')
        self.assertEqual((self.cli(*args) / 'changes.patch').read_bytes(), b'')
        self.assertEqual(self.label.read_bytes(), self.original + b' ')

    def test_stale_context(self):
        args = self.approve()
        preview = self.cli(*args) / 'preview.json'
        (self.root / 'apps/settings/view.tsx').write_text('changed')
        self.cli(*args, '--apply', '--preview', preview, fail=True)
        self.assertEqual(self.label.read_bytes(), self.original)

    def test_proposed(self):
        args = self.approve('proposed')
        self.assertEqual((self.cli(*args) / 'changes.patch').read_bytes(), b'')
        self.assertEqual(self.label.read_bytes(), self.original)
