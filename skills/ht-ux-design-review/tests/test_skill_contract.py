from pathlib import Path
import re
import unittest


class SkillContractTest(unittest.TestCase):
    def test_standalone_entry_and_links(self):
        skill = Path(__file__).resolve().parents[1]
        start, header, body = (skill / 'SKILL.md').read_text(encoding='utf-8').split('---', 2)
        self.assertEqual(start, '')
        self.assertIn('name: ht-ux-design-review', header.splitlines())
        self.assertIn('description:', header)
        for value in ('--before', '--after', '--goal', '--evidence', 'PARTIAL', 'BLOCKED',
                      'scripts/review_design.py', 'Anthropic', 'OpenAI', 'Never publish'):
            self.assertIn(value, body)
        for link in re.findall(r'\]\((references/[^)]+)\)', body):
            self.assertTrue((skill / link).is_file(), link)
