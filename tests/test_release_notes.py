"""Release-notes extraction script tests."""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "release_notes.py")


class ReleaseNotesTest(unittest.TestCase):
    def _run(self, args):
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        return subprocess.run(
            [sys.executable, SCRIPT] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def test_extracts_only_requested_version_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            changelog = os.path.join(tmp, "CHANGELOG.md")
            with open(changelog, "w", encoding="utf-8") as handle:
                handle.write(
                    "# Changelog\n\n"
                    "## [Unreleased]\n\n### Added\n- future item\n\n"
                    "## [0.2.0] - 2026-01-02\n\n### Changed\n- second item\n\n"
                    "## [0.1.0] - 2026-01-01\n\n### Added\n- first item\n"
                )
            out = os.path.join(tmp, "notes.md")
            proc = self._run(["--version", "0.1.0", "--file", changelog, "--output", out])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            with open(out, encoding="utf-8") as handle:
                notes = handle.read()
            self.assertIn("## [0.1.0] - 2026-01-01", notes)
            self.assertIn("first item", notes)
            self.assertNotIn("second item", notes)
            self.assertNotIn("future item", notes)

    def test_missing_version_exits_2(self):
        proc = self._run(["--version", "9.9.9"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("no section", proc.stderr)

    def test_default_package_version_reads_changelog(self):
        proc = self._run([])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("## [0.1.0]", proc.stdout)


if __name__ == "__main__":
    unittest.main()
