from pathlib import Path
import unittest


class FastSkillTest(unittest.TestCase):
    def test_fast_skill_uses_the_installed_base_runner(self):
        skills = Path(__file__).resolve().parents[2]
        source = (skills / 'ht-pr-multi-review-fast/SKILL.md').read_text(encoding='utf-8')
        header, body = source.split('\n---\n', 1)
        self.assertIn('name: ht-pr-multi-review-fast', header.splitlines())
        self.assertIn('`ht-pr-multi-review`', body)
        self.assertIn('usage credits', body)
        self.assertIn('python3 "$BASE_SKILL_DIR/scripts/review_pr.py" "$PR_URL" --fast', body)
