# -*- coding: utf-8 -*-
"""Offline launcher parity, probe protocol and launcher materialization tests."""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit.mcp import effective_launcher, load_catalog, render_launchers  # noqa: E402
from tests._support import cli_env, run_cli as _shared_run_cli  # noqa: E402


class LauncherParityTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = self._tmp.name
        self._run_cli(["--repo", self.repo, "init"])

    def tearDown(self):
        self._tmp.cleanup()

    def _run_cli(self, args, env_extra=None):
        return _shared_run_cli(args, env_extra=env_extra, cwd=self.repo)

    def _launcher(self):
        rel = effective_launcher("scripts/agents/mcp-launch.sh")
        return os.path.join(self.repo, *rel.split(os.sep))

    def _write_json(self, rel, data):
        path = os.path.join(self.repo, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
        return path

    def _write_exec(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(path, 0o755)
        return path

    def test_local_prefix_bin_runs_offline_with_agent_root_and_no_toolchain_fetch(self):
        if os.name == "nt":
            return
        log = os.path.join(self.repo, "bin.log")
        local_bin = os.path.join(
            self.repo, ".cache", "agents-kit", "mcp", "npm", "node_modules", ".bin", "codegraph"
        )
        self._write_exec(
            local_bin,
            "#!/bin/sh\nprintf '%s\\n' \"$*\" > \"" + log + "\"\n"
            "printf '%s\\n' \"$POLYORCH_AGENT_ROOT\" >> \"" + log + "\"\n",
        )
        # Repo pixi-env node discovery: no node on PATH, fake node in .agents/.pixi env.
        fake_node = os.path.join(self.repo, ".agents", ".pixi", "envs", "default", "bin", "node")
        self._write_exec(fake_node, "#!/bin/sh\nexit 0\n")
        env = {"PATH": os.path.dirname(sys.executable)}
        proc = self._run_cli(["--repo", self.repo, "mcp", "list"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        # Launcher writes to local bin without npm/npx invocation.
        import subprocess
        proc = subprocess.run(
            [self._launcher(), "local-codegraph"],
            cwd=self.repo,
            env=cli_env({"PATH": os.path.dirname(sys.executable)}, root=ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(log, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        self.assertIn("serve --mcp", lines[0])
        self.assertEqual(lines[1], os.path.realpath(self.repo))

    def test_pixi_serena_uses_agents_manifest_and_polyorch_agent_root(self):
        if os.name == "nt":
            return
        log = os.path.join(self.repo, "pixi.log")
        fake_bin = os.path.join(self.repo, "fakebin")
        self._write_exec(
            os.path.join(fake_bin, "pixi"),
            "#!/bin/sh\nprintf '%s\\n' \"$*\" > \"" + log + "\"\n"
            "printf '%s\\n' \"$POLYORCH_AGENT_ROOT\" >> \"" + log + "\"\n",
        )
        os.makedirs(os.path.join(self.repo, ".agents"), exist_ok=True)
        manifest = os.path.join(self.repo, ".agents", "pixi.toml")
        with open(manifest, "w", encoding="utf-8") as handle:
            handle.write("[environments]\nserena = { features = [\"serena\"] }\n")
        import subprocess
        env = cli_env({"PATH": fake_bin + os.pathsep + os.path.dirname(sys.executable)}, root=ROOT)
        proc = subprocess.run(
            [self._launcher(), "local-serena"], cwd=self.repo, env=env,
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(log, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        self.assertIn("run --as-is -e serena --manifest-path", lines[0])
        self.assertIn(manifest, lines[0])
        self.assertTrue(lines[0].endswith("mcp-serena"), lines[0])
        self.assertEqual(lines[1], os.path.realpath(self.repo))

    def test_probe_protocol_only_memory_and_validates_root(self):
        if os.name == "nt":
            return
        fake_bin = os.path.join(self.repo, "fakebin")
        marker = os.path.join(self.repo, "probe.log")
        self._write_exec(
            os.path.join(fake_bin, "node"),
            "#!/bin/sh\nexit 0\n",
        )
        self._write_exec(
            os.path.join(fake_bin, "pixi"),
            "#!/bin/sh\nexit 0\n",
        )
        self._write_json(
            ".agents/targets.json",
            {"schema": 3, "memory": "basic-memory", "hosts": [{"kind": "opencode", "label": "opencode", "enabled": True}]},
        )
        self._write_json(
            ".agents/mcp.json",
            {
                "schema": 2,
                "servers": {
                    "local-memory-basic-memory": {
                        "enabled": True,
                        "command": sys.executable,
                        "args": [
                            "-c",
                            "import os,sys; open(%r,'w').write(' '.join(sys.argv[1:])+'\\n'+os.environ.get('POLYORCH_AGENT_ROOT',''))" % marker,
                        ],
                    }
                },
            },
        )
        import subprocess
        env = cli_env({"PATH": fake_bin + os.pathsep + os.path.dirname(sys.executable)}, root=ROOT)
        private = tempfile.mkdtemp(prefix="mcp-probe-root-", dir="/tmp")
        os.chmod(private, 0o700)
        try:
            proc = subprocess.run(
                [self._launcher(), "local-codegraph", "--probe-mode", "--probe-root", private],
                cwd=self.repo, env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("only supported for the memory server", proc.stderr)
            proc = subprocess.run(
                [self._launcher(), "local-memory-basic-memory", "--probe-root", private],
                cwd=self.repo, env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("--probe-root requires --probe-mode", proc.stderr)
            proc = subprocess.run(
                [self._launcher(), "local-memory-basic-memory", "--probe-mode", "--probe-root", private],
                cwd=self.repo, env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
            self.assertIn("--probe-mode --probe-root " + private, lines[0])
            self.assertEqual(lines[1], os.path.realpath(self.repo))
            loose = tempfile.mkdtemp(prefix="mcp-probe-loose-", dir="/tmp")
            try:
                os.chmod(loose, 0o755)
                proc = subprocess.run(
                    [self._launcher(), "local-memory-basic-memory", "--probe-mode", "--probe-root", loose],
                    cwd=self.repo, env=env, capture_output=True, text=True,
                )
                self.assertEqual(proc.returncode, 2)
                self.assertIn("mode", proc.stderr.lower())
            finally:
                os.rmdir(loose)
        finally:
            os.rmdir(private)

    def test_sync_launchers_materializes_idempotently_and_refuses_collision(self):
        launcher_dir = os.path.join(self.repo, "scripts", "agents")
        launcher_files = [
            os.path.join(launcher_dir, name)
            for name in ("mcp-launch.py", "mcp-launch.sh", "mcp-launch.cmd")
        ]
        for path in launcher_files:
            os.unlink(path)
        proc = self._run_cli(["--repo", self.repo, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(os.path.exists(launcher_files[0]), "plain sync must not materialize launchers")
        proc = self._run_cli(["--repo", self.repo, "sync", "--dry-run", "--launchers"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(os.path.exists(launcher_files[0]), "dry-run must not write launchers")
        proc = self._run_cli(["--repo", self.repo, "sync", "--launchers"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        expected = render_launchers(load_catalog())
        for rel, content in expected.items():
            path = os.path.join(self.repo, *rel.split("/"))
            self.assertTrue(os.path.isfile(path), rel)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), content)
        self.assertTrue(os.stat(launcher_files[1]).st_mode & stat.S_IXUSR)
        with open(os.path.join(self.repo, "AGENTS.md"), encoding="utf-8") as handle:
            agents_md = handle.read()
        self.assertIn("local-codegraph", agents_md)
        before = {p: os.stat(p).st_mtime_ns for p in launcher_files}
        proc = self._run_cli(["--repo", self.repo, "sync", "--launchers"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("wrote scripts/agents/mcp-launch", proc.stdout)
        self.assertEqual({p: os.stat(p).st_mtime_ns for p in launcher_files}, before)

        # Non-kit collision fails closed with zero writes.
        for path in launcher_files:
            os.unlink(path)
        with open(launcher_files[1], "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\n# host custom launcher\nexit 0\n")
        os.chmod(launcher_files[1], 0o755)
        mcp_json = os.path.join(self.repo, ".mcp.json")
        if os.path.exists(mcp_json):
            os.unlink(mcp_json)
        proc = self._run_cli(["--repo", self.repo, "sync", "--launchers"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("collision", proc.stderr)
        with open(launcher_files[1], encoding="utf-8") as handle:
            self.assertIn("host custom launcher", handle.read())
        self.assertFalse(os.path.exists(launcher_files[0]))
        self.assertFalse(os.path.exists(mcp_json))


if __name__ == "__main__":
    unittest.main()
