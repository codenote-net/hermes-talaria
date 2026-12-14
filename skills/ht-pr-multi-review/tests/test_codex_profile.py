import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/review_pr.py"
spec = importlib.util.spec_from_file_location("multi_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class CommandOutputTest(unittest.TestCase):
    def test_successful_metadata_ignores_stderr(self):
        for value in ("example/project", json.dumps({"number": 1})):
            with self.subTest(value=value):
                command = [sys.executable, "-c", "import sys; print(sys.argv[1]); print('notice', file=sys.stderr)", value]
                self.assertEqual(review.run(command, 10, Path.cwd(), stdout_only=True), (0, value))

    def test_failed_metadata_keeps_stderr(self):
        command = [sys.executable, "-c", "import sys; sys.exit('lookup failed')"]
        self.assertEqual(review.run(command, 10, Path.cwd(), stdout_only=True), (1, "lookup failed"))

    def test_metadata_timeout_keeps_partial_stderr(self):
        error = review.subprocess.TimeoutExpired(["gh"], 10, stderr=b"retrying")
        with patch.object(review.subprocess, "run", side_effect=error):
            code, output = review.run(["gh"], 10, Path.cwd(), stdout_only=True)
        self.assertEqual(code, 124)
        self.assertIn("retrying", output)

    def test_reviewer_logs_include_stderr(self):
        command = [sys.executable, "-c", "import sys; print('review', flush=True); print('notice', file=sys.stderr)"]
        self.assertEqual(review.run(command, 10, Path.cwd()), (0, "review\nnotice"))


class CodexProfileTest(unittest.TestCase):
    def test_review_and_summary_use_the_reported_profile(self):
        url = "https://github.com/example/project/pull/1"
        commands = []

        def run(command, *_, stdout_only=False):
            self.assertEqual(stdout_only, command[:3] in (["gh", "repo", "view"], ["gh", "pr", "view"]))
            if command[:3] == ["gh", "repo", "view"]:
                return 0, "example/project"
            if command[:3] == ["gh", "pr", "view"]:
                return 0, json.dumps(dict(url=url, number=1, title="Test", baseRefName="main"))
            if command[0] == "codex":
                commands.append(command)
            return 0, "ok"

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.md"
            with patch.object(sys, "argv", ["review_pr.py", url, "--output", str(output)]), \
                 patch.object(review, "require_tools"), patch.object(review, "require_auth"), \
                 patch.object(review, "git_output", side_effect=[directory, "(command produced no output)"]), \
                 patch.object(review, "run", side_effect=run):
                self.assertEqual(review.main(), 0)
            self.assertIn('Codex: `gpt-6.3-astra`, reasoning effort `high`, service tier `default`',
                          output.read_text())

        self.assertEqual([cmd[2] for cmd in commands], ["review", "exec"])
        for cmd in commands:
            self.assertEqual(cmd[3:9], [
                "-c", 'model="gpt-6.3-astra"', "-c", 'model_reasoning_effort="high"',
                "-c", 'service_tier="default"',
            ])
