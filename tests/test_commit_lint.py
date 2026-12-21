import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "commit-lint.py")

VALID = """feat(cli): add mcp list json output

Explain user-visible fields and deterministic ordering.

Validation:
- python3 -m unittest discover -s tests

Refs: #123
"""


class CommitLintTest(unittest.TestCase):
    def run_lint(self, message, extra_args=None, stdin_text=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "msg.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(message)
            args = [sys.executable, SCRIPT, "--message-file", path]
            if extra_args:
                args.extend(extra_args)
            return subprocess.run(
                args,
                cwd=ROOT,
                input=stdin_text,
                capture_output=True,
                text=True,
            )

    def test_valid_message_with_footers(self):
        proc = self.run_lint(VALID)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK", proc.stdout)

    def test_valid_breaking_change_and_closes(self):
        msg = (
            "feat(mcp): allow custom remote servers\n\n"
            "Render remote entries for project and opencode generated configs.\n\n"
            "BREAKING CHANGE: remote entries now require a url field\n"
            "Closes: #42\n"
        )
        proc = self.run_lint(msg)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_invalid_type_and_scope(self):
        msg = "wip(BadScope): add x\n\nbody\n"
        proc = self.run_lint(msg)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("type-enum", proc.stderr)
        self.assertIn("scope-format", proc.stderr)

    def test_empty_and_long_subject_and_trailing_period(self):
        cases = [
            ("feat: \n\nbody\n", "subject-empty"),
            ("feat(cli): add " + ("x" * 70) + "\n\nbody\n", "subject-max-length"),
            ("feat(cli): add feature.\n\nbody\n", "subject-trailing-period"),
            ("feat(cli): Add feature\n\nbody\n", "subject-lowercase"),
            ("feat(cli): added feature\n\nbody\n", "subject-imperative"),
            ("feat(cli): update stuff\n\nbody\n", "subject-vague"),
            ("feat(cli): update\n\nbody\n", "subject-vague"),
            ("feat(cli): add  feature\n\nbody\n", "subject-whitespace"),
        ]
        for message, expected_rule in cases:
            proc = self.run_lint(message)
            self.assertEqual(proc.returncode, 1, message)
            self.assertIn(expected_rule, proc.stderr, message)

    def test_header_format_and_blank_line_and_body_rules(self):
        proc = self.run_lint("feat add no colon\n\nbody\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("header-format", proc.stderr)
        proc = self.run_lint("feat(cli): add feature\nbody without blank line\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("body-leading-blank", proc.stderr)
        proc = self.run_lint("feat(cli): add feature\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("body-required", proc.stderr)
        proc = self.run_lint("feat(cli): add feature\n\n" + ("x" * 101) + "\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("body-line-max-length", proc.stderr)

    def test_footer_validation(self):
        proc = self.run_lint("feat(cli): add feature\n\nbody\n\nBREAKING CHANGE missing colon\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("footer-format", proc.stderr)
        proc = self.run_lint("feat(cli): add feature\n\nbody\n\nRefs:\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("footer-format", proc.stderr)
        proc = self.run_lint("feat(cli): add feature\n\nbody\nRefs: #1\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("footer-leading-blank", proc.stderr)

    def test_json_output(self):
        proc = self.run_lint(VALID, ["--json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertTrue(data["valid"])
        self.assertEqual(data["errors"], [])
        bad = self.run_lint("fix(cli): fixed bug.\n\nbody\n", ["--json"])
        self.assertEqual(bad.returncode, 1)
        data = json.loads(bad.stdout)
        self.assertFalse(data["ok"])
        rules = [item["rule"] for item in data["errors"]]
        self.assertIn("subject-imperative", rules)
        self.assertIn("subject-trailing-period", rules)

    def test_config_require_body_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = os.path.join(tmp, "lint.json")
            with open(config_path, "w", encoding="utf-8") as handle:
                json.dump({"require_body": False}, handle)
            proc = self.run_lint("docs(readme): clarify clone placement\n", ["--config", config_path])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_usage_errors_exit_2(self):
        proc = subprocess.run(
            [sys.executable, SCRIPT, "--message-file", "/no/such/message.txt"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        proc = subprocess.run(
            [sys.executable, SCRIPT, "--message-file", "/no/such/message.txt", "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ok"])
        with tempfile.TemporaryDirectory() as tmp:
            bad_config = os.path.join(tmp, "bad.json")
            with open(bad_config, "w", encoding="utf-8") as handle:
                handle.write("{not json")
            proc = self.run_lint(VALID, ["--config", bad_config])
            self.assertEqual(proc.returncode, 2)

    def test_stdin_and_comment_lines(self):
        msg = VALID + "\n# Please enter the commit message\n"
        proc = subprocess.run(
            [sys.executable, SCRIPT, "--stdin"],
            cwd=ROOT,
            input=msg,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
