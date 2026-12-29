"""Single-project vs root-only workspace parity tests for the shared DesiredState builder."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DesiredStateParityTest(unittest.TestCase):
    def _run(self, args, cwd=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        for key in ("AGENTS_KIT_DEV", "AGENTS_KIT_BIN", "AGENTS_KIT_FORBID_DEV"):
            env.pop(key, None)
        for key in list(env.keys()):
            if key.startswith("GIT_"):
                env.pop(key, None)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=cwd or ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    @staticmethod
    def _generated_files(repo):
        files = {}
        for dirpath, dirnames, filenames in os.walk(repo):
            rel_dir = os.path.relpath(dirpath, repo).replace(os.sep, "/")
            if rel_dir == ".":
                dirnames[:] = [name for name in dirnames if name not in (".agents", ".cache", ".git")]
            else:
                dirnames[:] = [name for name in dirnames if name != ".git"]
            for filename in filenames:
                full = os.path.join(dirpath, filename)
                rel = os.path.relpath(full, repo).replace(os.sep, "/")
                if rel.startswith(".cache/"):
                    continue
                with open(full, "rb") as handle:
                    files[rel] = handle.read()
        return files

    def test_single_sync_and_root_only_workspace_sync_match(self):
        single = tempfile.mkdtemp(prefix="agents-kit-parity-single-")
        workspace = tempfile.mkdtemp(prefix="agents-kit-parity-ws-")
        self.addCleanup(shutil.rmtree, single, True)
        self.addCleanup(shutil.rmtree, workspace, True)

        proc = self._run(["--repo", single, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self._run(["--repo", single, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        proc = self._run(["--repo", workspace, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self._run(["--repo", workspace, "workspace", "init", "--json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self._run(["--repo", workspace, "workspace", "sync", "--json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        self.assertEqual(self._generated_files(single), self._generated_files(workspace))
        with open(os.path.join(ROOT, "templates", "mcp-usage-report.py.tmpl"), "rb") as handle:
            template_bytes = handle.read()
        for repo in (single, workspace):
            cache = os.path.join(repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
            with open(cache, "rb") as handle:
                self.assertEqual(handle.read(), template_bytes)
            stamp_path = os.path.join(repo, ".cache", "agents-kit", "mcp-sync.json")
            with open(stamp_path, encoding="utf-8") as handle:
                stamp = json.load(handle)
            with open(os.path.join(repo, ".mcp.json"), "rb") as handle:
                digest = hashlib.sha256(handle.read()).hexdigest()
            self.assertEqual(stamp.get("schema"), 1)
            self.assertEqual(stamp.get("output_sha256"), digest)

        # A second workspace sync is idempotent and reports no diff.
        proc = self._run(["--repo", workspace, "workspace", "sync", "--dry-run", "--diff", "--json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["diff"], "")
        self.assertEqual(data["written"], [])


if __name__ == "__main__":
    unittest.main()
