"""Contract tests for glossary validation and lossless JSON edits."""

import json
from pathlib import Path
import sys
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rules import edit_json, load_rules


TERM = dict(id='logout', locale='ja', preferred='ログアウト', alternatives=['サインアウト'],
            description='End current session', scope=['ui'], exceptions=['Official quotes'],
            status='approved')


def load(*terms):
    return load_rules(yaml.safe_dump({'terms': list(terms)}, allow_unicode=True))


class RulesTest(unittest.TestCase):
    def test_effective_status_and_output(self):
        self.assertEqual(load_rules('terms: []'), [])
        self.assertEqual(load(TERM), [dict(TERM, conflict=False, status='proposed')])
        for status in ('approved', 'proposed'):
            term = dict(TERM, decision_ref='ADR-1', status=status, exceptions=[])
            self.assertEqual(load(term), [dict(term, conflict=False)])

    def test_yaml_structure(self):
        for text in (None, '', 'terms: [', '[]', '{}', 'terms: {}', 'terms: [null]',
                     'terms: []\nterms: []', 'terms: []\nother: 1', 'terms: []\n---\nterms: []',
                     'terms: !!python/object:foo {}', 'terms: &t [*t]',
                     yaml.safe_dump({'terms': [TERM]}).replace('id: logout', 'id: logout\n  id: logout')):
            with self.subTest(text=text), self.assertRaises(ValueError):
                load_rules(text)

    def test_required_fields_and_types(self):
        for field in TERM:
            with self.subTest(field=field), self.assertRaises(ValueError):
                load({k: v for k, v in TERM.items() if k != field})
        for field in (*TERM, 'decision_ref'):
            for bad in (None, False, 1, {}, '  '):
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    load(dict(TERM, **{field: bad}))
        for field in ('scope', 'alternatives', 'exceptions'):
            for bad in ('single', ['x', 'x'], [42], [''], [[]]):
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    load(dict(TERM, **{field: bad}))
        for change in (dict(scope=[]), dict(alternatives=[]), dict(status='pending'),
                       dict(conflict=False), dict(alternatives=[TERM['preferred']])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                load(dict(TERM, **change))

    def test_identity_and_scope(self):
        with self.assertRaises(ValueError):
            load(TERM, dict(TERM, scope=['docs']))
        terms = load(TERM, dict(TERM, locale='en'), dict(TERM, id='other', scope=['docs']))
        self.assertEqual([t['conflict'] for t in terms], [False, False, False])

    def test_shared_source_chain_and_cycle_flag_all_participants(self):
        for other in (dict(preferred='Exit'), dict(alternatives=['ログアウト'], preferred='Exit'),
                      dict(preferred='サインアウト', alternatives=['ログアウト']), {}):
            with self.subTest(other=other):
                second = dict(TERM, id='second', decision_ref='ADR-2', scope=['docs', 'ui'], **other)
                safe = dict(TERM, id='safe', preferred='別の語', alternatives=['別の表記'])
                result = load(TERM, second, safe)
                self.assertEqual([t['conflict'] for t in result], [True, True, False])


class EditTest(unittest.TestCase):
    def test_preserves_untouched_tokens_and_formatting(self):
        text = (' {\r\n\t"a/b": [true, null, -1.00e+02, {"~": "\\u0041"}],'
                ' "A":"A", "other":"\\\"\\/\\u0062", "":"A" }\r\n')
        expected = text.replace('"\\u0041"', '"ログアウト"').replace('"":"A"', '"":"Done"')
        self.assertEqual(edit_json(text, {'/': ('A', 'Done'), '/a~1b/3/~0': ('A', 'ログアウト')}), expected)
        self.assertEqual(edit_json(text, {}), text)

    def test_root_and_distinct_literal_keys(self):
        self.assertEqual(edit_json(' "Old" ', {'': ('Old', "Don't stop")}), ' "Don\'t stop" ')
        text = r'{"~1":"A","/":"A","00":"A","\u0061":{"b":"A"},"a/b":"A"}'
        result = edit_json(text, {'/~01': ('A', 'B'), '/00': ('A', 'C'), '/a/b': ('A', 'D')})
        self.assertEqual(json.loads(result), {'~1': 'B', '/': 'A', '00': 'C', 'a': {'b': 'D'}, 'a/b': 'A'})

    def test_invalid_json_even_outside_edits(self):
        for text in (None, '', '{} {}', '[1,]', 'NaN', '[Infinity]', '-Infinity',
                     r'{"x":[{"a":1,"\u0061":2}]}', '{"a":1,"a":1}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                edit_json(text, {})

    def test_invalid_requests_and_stale_matches(self):
        text = '{"x":["Old", 1, true, null],"y":"Older"}'
        for pointer in ('', 'x/0', '#/x/0', '/x', '/x/00', '/x/-', '/x/1', '/x/2', '/x/3',
                        '/x/4', '/~2', '/x/~', '/y', '/z', None):
            with self.subTest(pointer=pointer), self.assertRaises(ValueError):
                edit_json(text, {pointer: ('Old', 'New')})
        for edits in (None, [], {'/x/0': 'AB'}, {'/x/0': ('Old',)}, {'/x/0': ('Old', 1)},
                      {'/x/0': ('Old', 'New'), '/y': ('Old', 'New')}):
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                edit_json(text, edits)

    def test_unsafe_inputs_and_outputs(self):
        for value in ('', ' ', '<b>Hi</b>', '&amp;', '[Hi](url)', '**Hi**', '_Hi_', '`Hi`',
                      'Hello {name}', '{{name}}', '${name}', '%1$s', '%(name)s', '%@', '$1',
                      'Hi :name', '$(label)', '% d', '%#x', 'Hello @:profile', '＇引用＇',
                      '{n, plural, one {cat} other {cats}}', '「引用」', '『引用』', '“Hello”',
                      'They said "Hi"', "He said 'Hi'", 'Hi\nthere', '\ud800'):
            for old, new in ((value, 'Plain'), ('Plain', value)):
                with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                    edit_json(json.dumps(old), {'': (old, new)})


if __name__ == '__main__':
    unittest.main()
