import importlib.util
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/review_pr.py"
sys.path.insert(0, str(SCRIPT.parent))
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
    probe = ["codex", "debug", "models"]
    url = "https://github.com/example/project/pull/1"
    model = {"slug": review.CODEX_MODEL, "service_tiers": [{"id": "priority"}, {"id": "ultrafast"}]}

    def test_select_fast_tier(self):
        other = dict(self.model, slug=review.CODEX_MODEL + "-other")
        priority = dict(self.model, service_tiers=[None, {"id": []}, {"id": "priority"}])
        self.assertEqual(review.select_fast_tier({"models": [self.model]}), ("ultrafast", ""))
        self.assertEqual(review.select_fast_tier([None, other, priority]), ("priority", ""))
        invalid = [None, {}, {"models": {}}, [], [other], [{"slug": review.CODEX_MODEL}]]
        for tiers in (None, {}, [], ["priority"], [{"name": "priority"}], [{"id": "fast"}]):
            invalid.append([dict(self.model, service_tiers=tiers)])
        for data in invalid:
            with self.subTest(data=data):
                tier, reason = review.select_fast_tier(data)
                self.assertEqual(tier, "default")
                self.assertTrue(reason)

    def run_profile(self, *args, probe_result=None, tier="ultrafast", fail=False, output="pr-review-1-fast.md", timeout=1800):
        commands = []
        fast = "--fast" in args

        def run(command, seconds, cwd, *, stdout_only=False):
            commands.append(command)
            self.assertEqual(stdout_only, command[:3] in (["gh", "repo", "view"], ["gh", "pr", "view"], self.probe))
            if command[:3] == ["gh", "repo", "view"]:
                return 0, "example/project"
            if command[:3] == ["gh", "pr", "view"]:
                return 0, json.dumps(dict(url=self.url, number=1, title="Test", baseRefName="main"))
            if command == self.probe:
                self.assertEqual(seconds, 30)
                return probe_result or (0, json.dumps([self.model]))
            if command[0] in ("claude", "codex"):
                self.assertEqual(seconds, timeout)
                if fail and command[-1].startswith("/review "):
                    return 124, "partial review"
                if fail and command[2] == "exec":
                    return 1, "summary error"
            return 0, "ok"

        with tempfile.TemporaryDirectory() as directory, \
             patch.object(Path, "cwd", return_value=Path(directory)), \
             patch.object(sys, "argv", ["review_pr.py", self.url, "--design", "off", *args]), \
             patch.object(sys, "stderr", StringIO()) as stderr, patch.object(sys, "stdout", StringIO()), \
             patch.object(review, "require_tools"), patch.object(review, "require_auth"), \
             patch.object(review, "git_output", side_effect=[directory, "(command produced no output)"]), \
             patch.object(review, "run", side_effect=run):
            self.assertEqual(review.main(), 0)
            report = (Path(directory) / output).read_text()

        self.assertEqual(commands.count(self.probe), int(fast))
        if fast:
            self.assertEqual(commands[commands.index(self.probe) - 1][:2], ["git", "symbolic-ref"])
            self.assertEqual(commands[commands.index(self.probe) + 1][:3], ["gh", "pr", "checkout"])
        settings = ["--settings", '{"fastMode":true}'] if fast else []
        self.assertEqual([cmd for cmd in commands if cmd[0] == "claude"], [
            ["claude", "--permission-mode", "auto", "-p", "--model", "claude-opus-5-5", "--effort", "high",
             "--no-session-persistence", *settings, f"/{slash} {self.url}"]
            for slash in ("review", "security-review", "code-review")
        ])
        self.assertEqual(commands[-2], ["git", "checkout", "--quiet", "ok"])
        codex = [cmd for cmd in commands if cmd[0] == "codex" and cmd != self.probe]
        self.assertEqual([cmd[2] for cmd in codex], ["review", "exec"])
        self.assertEqual(codex[0][9:], ["--base", "origin/main"])
        self.assertEqual(codex[1][9:11], ["--ephemeral", "--skip-git-repo-check"])
        for cmd in codex:
            self.assertEqual(cmd[:9], [
                "codex", "--yolo", cmd[2], "-c", 'model="gpt-6.3-astra"', "-c", 'model_reasoning_effort="high"',
                "-c", f'service_tier="{tier}"',
            ])
        self.assertIn(f'Codex: `gpt-6.3-astra`, reasoning effort `high`, service tier `{tier}`', report)
        return report, stderr.getvalue()

    def test_fast_then_normal_does_not_leak_options(self):
        report, errors = self.run_profile("--fast")
        self.assertIn("requested", report)
        self.assertIn("""--settings '{"fastMode":true}'""", report)
        self.assertFalse(errors)
        report, errors = self.run_profile(output="pr-review-1.md", tier="default")
        self.assertNotIn("fast", report)
        self.assertFalse(errors)

    def test_priority_is_used_by_both_codex_calls(self):
        models = [dict(self.model, service_tiers=[{"id": "priority"}])]
        _, errors = self.run_profile("--fast", probe_result=(0, json.dumps({"models": models})), tier="priority")
        self.assertFalse(errors)

    def test_fast_overrides_and_independent_failures(self):
        report, errors = self.run_profile("--fast", "--output", "custom.md", "--timeout", "42",
                                          output="custom.md", timeout=42, fail=True)
        self.assertIn("Reviewer failed (exit code 124)", report)
        self.assertIn("partial review", report)
        self.assertIn("Summary invocation failed (exit code 1): summary error", report)
        self.assertIn("Failed sections: Claude Code `/review`", errors)

    def test_fast_fallback_is_reported_without_raw_probe_output(self):
        for result, reason in (((124, "private"), "timed out"), ((1, "private"), "exit code 1"),
                               ((0, "private"), "invalid JSON"), ((0, "[]"), "not found"),
                               ((0, json.dumps([dict(self.model, service_tiers=[])])), "no supported")):
            with self.subTest(result=result):
                report, errors = self.run_profile("--fast", probe_result=result, tier="default")
                for text in (report, errors):
                    self.assertIn("fallback", text)
                    self.assertIn(reason, text)
                    self.assertNotIn("private", text)
