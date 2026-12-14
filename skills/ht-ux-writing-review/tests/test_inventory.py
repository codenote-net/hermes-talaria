import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import inventory


class InventoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.root = self.repo / 'app'
        self.root.mkdir()
        self.git('init', '-q')
        self.git('config', 'commit.gpgsign', 'false')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.repo, text=True).strip()

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def commit(self):
        self.git('add', '-f', '.')
        self.git('commit', '-qm', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def test_package_audit(self):
        self.put('../en.json', '"outside"')
        self.put('locales/en-US/admin/dialog.json', '{"a/b": {"~": [null,\n "Save",\n "Save"]}}')
        self.put('src/messages.ja.json', '{"hello":"こんにちは"}')
        self.put('i18n/sub/menu.json', '{"title":"Menu"}')
        self.put('ui.tsx', '<Input aria-label="Search" placeholder={"Find"}/>\n<Button>Go</Button>')
        self.put('emails/welcome.md', '# Welcome')
        self.put('help/index.md', '```js\nignored()\n```\nClick here.')
        self.put('package.json', '{"name":"not copy"}')
        head = self.commit()
        self.put('en.json', '"untracked"')
        result = inventory.scan(self.root)
        self.assertEqual(result['head'], head)
        rows = result['rows']
        self.assertCountEqual([r['text'] for r in rows], ['Save', 'Save', 'こんにちは', 'Menu', 'Search', 'Find', 'Go', 'Welcome', 'Click here.'])
        self.assertIn(dict(path='locales/en-US/admin/dialog.json', key='/a~1b/~0/1', line=2, locale='en-US', text='Save', kind='json'), rows)
        self.assertEqual(next(r for r in rows if r['locale'] == 'ja')['text'], 'こんにちは')
        self.assertEqual({r['kind'] for r in rows}, {'json', 'inline', 'help'})

    def test_exact_diff_and_worktree(self):
        old = self.put('locales/en/old.json', '{"keep":"Save","action":"Cancel","remove":"Gone"}')
        self.put('a.tsx', '<p>Move me</p><p>Keep</p>')
        self.put('help/a.md', '# Welcome')
        self.put('context.py', 'old')
        base = self.commit()
        old.unlink()
        self.put('locales/en/new.json', '{ "keep":"Save","action":"Back","new":"Save" }')
        self.put('a.tsx', '<p>Keep</p>')
        self.put('b.tsx', '<p> Move me </p><p>Continue</p>')
        self.put('help/a.md', '\n## Welcome\n')
        head = self.commit()
        result = inventory.scan(self.root, base)
        self.assertCountEqual([(r['key'], r['text']) for r in result['rows']], [('/action', 'Back'), ('/new', 'Save'), ('', 'Continue')])
        self.put('a.tsx', '<p>Later</p>')
        self.commit()
        self.put('a.tsx', '<p>WIP</p>')
        index = self.repo / '.git/index'
        before = index.read_bytes()
        audit = inventory.scan(self.root)
        self.assertIn('WIP', [r['text'] for r in audit['rows']])
        self.put('context.py', 'changed')
        self.assertNotEqual(audit['fingerprint'], inventory.scan(self.root)['fingerprint'])
        self.assertEqual(result['base'], base)
        self.assertEqual(result, inventory.scan(self.root, base, head))
        self.assertEqual(index.read_bytes(), before)
        for args in [('bad-revision',), (base, '--all'), (base, 'HEAD^{tree}')]:
            with self.assertRaises(ValueError):
                inventory.scan(self.root, *args)

    def test_new_key_reuses_previous_value_of_changed_key(self):
        self.put('ja.json', '{"logout":"サインアウト", "quote":"サインアウト"}')
        base = self.commit()
        self.put('ja.json', '{"logout":"変更", "extra":"サインアウト", "quote":"サインアウト"}')
        self.commit()
        self.assertEqual([r['key'] for r in inventory.scan(self.root, base)['rows']], ['/logout', '/extra'])

    def test_deleted_quote_does_not_hide_changed_label(self):
        self.put('ja.json', '{"logout":"ログアウト", "quote":"サインアウト"}')
        base = self.commit()
        self.put('ja.json', '{"logout":"サインアウト"}')
        self.commit()
        self.assertEqual([r['key'] for r in inventory.scan(self.root, base)['rows']], ['/logout'])

    def test_jsx_concatenation_is_not_literal(self):
        self.put('view.tsx', '<Button title={"Sign " + action + " now"}>'
                 '{"Sign " + action + " now"}</Button>')
        self.commit()
        result = inventory.scan(self.root)
        self.assertEqual(result['rows'], [])
        self.assertEqual(len(result['gaps']), 2)

    def test_inline_context_and_dynamic_gaps(self):
        self.put('ui/view.tsx', 'const View = () => (\n<Button aria-label="削除">削除</Button>\n);\n'
                 '<Button title={getTitle()}>{t(key)}</Button>')
        self.put('locales/en.json', '{"foo":"Save"}')
        self.put('locales/es.yaml', 'foo: Guardar')
        self.commit()
        result = inventory.scan(self.root)
        self.assertCountEqual([(r['text'], r['locale']) for r in result['rows']],
                              [('削除', 'unknown'), ('削除', 'unknown'), ('Save', 'en')])
        self.assertIn('ui/view.tsx:4', str(result['gaps']))

    def test_never_opens_sensitive_sources_or_blobs(self):
        paths = ['.envrc', '.authinfo', 'auth.json', 'locales/client_secret.json',
                 'secrets/en.json', 'locales/serviceAccountKey.json', '.npmrc', '.ssh/config']
        for path in paths:
            self.put(path, '"private"')
        rev = self.commit()
        with patch.object(inventory, '_read', side_effect=AssertionError('credential opened')):
            self.assertCountEqual(inventory.scan(self.root)['excluded'], paths)
        with patch.object(inventory, '_git', wraps=inventory._git) as calls:
            self.assertCountEqual(inventory.scan(self.root, rev)['excluded'], paths)
            self.assertFalse(any(call.args[1] == 'cat-file' for call in calls.call_args_list))

    def test_skips_and_gaps(self):
        skipped = ['.env.local', 'credentials.json', 'locales/secrets.json', 'dist/en.json', 'node_modules/x/en.json', 'generated/en.json', 'src/generated.tsx']
        for path in skipped:
            self.put(path, '"hidden"')
        self.put('en.json', b'\x00binary')
        self.put('a.tsx', '<Button title={name}>{message}</Button>')
        self.put('i18n/en.yaml', 'a: Value')
        self.put('locales/fr.json', '{')
        self.put('folder/en.json', '"tracked"')
        (self.root / 'link.tsx').symlink_to('a.tsx')
        self.commit()
        (self.root / 'folder').rename(self.repo / 'other')
        (self.root / 'folder').symlink_to('../other')
        result = inventory.scan(self.root)
        self.assertEqual(result['rows'], [])
        for name in skipped + ['en.json', 'link.tsx', 'folder/en.json']:
            self.assertIn(name, str(result['excluded']))
        for name in ['a.tsx', 'i18n/en.yaml', 'locales/fr.json']:
            self.assertIn(name, str(result['gaps']))


if __name__ == '__main__':
    unittest.main()
