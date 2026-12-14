import re
import unittest
from pathlib import Path

import yaml

SKILL = Path(__file__).resolve().parents[1]


class Contract(unittest.TestCase):
    def test_skill(self):
        text = (SKILL / 'SKILL.md').read_text()
        start, meta, body = text.split('---', 2)
        self.assertEqual(start, '')
        self.assertEqual(yaml.safe_load(meta)['name'], SKILL.name)
        for word in ('audit', 'review', 'propose', 'fix', 'preview', 'Never publish'):
            self.assertIn(word, body)
        for path in re.findall(r'\]\(([^)]+)\)', body):
            self.assertTrue((SKILL / path).is_file(), path)
        data = yaml.safe_load((SKILL / 'templates/glossary.example.yaml').read_text())
        self.assertEqual([t['status'] for t in data['terms']], ['proposed'])
