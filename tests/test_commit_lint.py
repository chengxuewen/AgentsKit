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

    def test_diagnostics_use_original_line_numbers(self):
        proc = self.run_lint("feat(cli): add feature\n\n\n\n" + ("x" * 101) + "\n")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[body-line-max-length]", proc.stderr)
        self.assertIn("(line 5)", proc.stderr)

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

    def run_tool(self, args, cwd=ROOT):
        return subprocess.run(
            [sys.executable, SCRIPT] + list(args),
            cwd=cwd,
            capture_output=True,
            text=True,
        )

    def test_commit_range_lint_valid_fail_json_and_errors(self):
        git = subprocess.run(["git", "--version"], capture_output=True, text=True)
        if git.returncode != 0:
            self.skipTest("git not available")
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with tempfile.TemporaryDirectory() as tmp:
            init = subprocess.run(["git", "init", "-q", tmp], capture_output=True, text=True, env=clean_env)
            if init.returncode != 0:
                self.skipTest("git init not available")

            def commit(message):
                msg_path = os.path.join(tmp, "commit-msg.txt")
                with open(msg_path, "w", encoding="utf-8") as handle:
                    handle.write(message)
                proc = subprocess.run(
                    [
                        "git", "-C", tmp,
                        "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "commit", "--allow-empty", "-q", "-F", msg_path,
                    ],
                    capture_output=True,
                    text=True,
                    env=clean_env,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                return subprocess.run(
                    ["git", "-C", tmp, "rev-parse", "HEAD"],
                    capture_output=True,
                    text=True,
                    env=clean_env,
                ).stdout.strip()

            good = commit("docs(cli): document range lint\n\nExplain the range mode.\n")
            bad = commit("fix(cli): fixed bug.\n\nBody.\n")
            self.assertTrue(os.path.isdir(os.path.join(tmp, ".git")))

            proc = self.run_tool(["--range", "HEAD~1"], cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("commit-lint: OK (1 commit(s) checked)", proc.stdout)

            proc = self.run_tool(["--range", "HEAD~1..HEAD"], cwd=tmp)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("subject-imperative", proc.stderr)
            self.assertIn("subject-trailing-period", proc.stderr)
            self.assertIn(bad[:12], proc.stderr)

            proc = self.run_tool(["--range", "HEAD~1..HEAD", "--json"], cwd=tmp)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertFalse(data["valid"])
            self.assertEqual(data["mode"], "range")
            self.assertEqual(data["range"], "HEAD~1..HEAD")
            self.assertEqual(data["commits_checked"], 1)
            self.assertEqual(data["commits"][0]["commit"], bad)
            self.assertFalse(data["commits"][0]["ok"])
            rules = [item["rule"] for item in data["errors"]]
            self.assertIn("subject-imperative", rules)
            self.assertEqual(data["errors"], data["violations"])
            self.assertEqual(data["errors"][0]["commit"], bad)

            proc = self.run_tool(["--range", "HEAD..HEAD"], cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("commit-lint: OK (0 commit(s) checked)", proc.stdout)

            proc = self.run_tool(["--range", "HEAD..HEAD", "--json"], cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["commits_checked"], 0)
            self.assertEqual(data["errors"], [])

            proc = self.run_tool(["--range", "no-such-rev..HEAD"], cwd=tmp)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("cannot read commit range", proc.stderr)

            proc = self.run_tool(["--range=-bad"], cwd=tmp)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid revision range", proc.stderr)

            proc = self.run_tool(["--range", "HEAD", "--stdin"], cwd=tmp)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("use --range alone", proc.stderr)

    def test_ci_workflow_runs_commit_range_lint(self):
        with open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8") as handle:
            workflow = handle.read()
        self.assertIn("--range", workflow)
        self.assertIn("pull_request", workflow)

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
