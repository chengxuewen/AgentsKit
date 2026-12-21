# -*- coding: utf-8 -*-
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from agents_kit import resources  # noqa: E402


def _clean_env(extra=None):
    env = dict(os.environ)
    for key in ("PYTHONPATH", "AGENTS_KIT_DEV", "AGENTS_KIT_BIN", "AGENTS_KIT_ASSETS", "AGENTS_KIT_MCP_CATALOG"):
        env.pop(key, None)
    env.pop("AGENTS_KIT_FORBID_DEV", None)
    if extra:
        env.update(extra)
    return env


def _run(cmd, cwd, env=None, timeout=90):
    return subprocess.run(cmd, cwd=cwd, env=env or _clean_env(), capture_output=True, text=True, timeout=timeout)


class PackagingTest(unittest.TestCase):
    def test_python_version_file_and_convenience_scripts(self):
        version_file = os.path.join(ROOT, ".python-version")
        self.assertTrue(os.path.isfile(version_file))
        with open(version_file, encoding="utf-8") as handle:
            self.assertEqual(handle.read().strip(), "3.8.19")
        for name in (
            "scripts/agents-kit",
            "scripts/agents-kit.cmd",
            "scripts/verify.sh",
            "scripts/verify.cmd",
            "scripts/build-release.sh",
            "scripts/build-release.cmd",
            "scripts/install-hooks.cmd",
            "templates/agents-kit.shim.tmpl",
            "templates/agents-kit.shim.cmd.tmpl",
            "templates/mcp-launch.sh.tmpl",
            "templates/mcp-launch.cmd.tmpl",
        ):
            path = os.path.join(ROOT, *name.split("/"))
            self.assertTrue(os.path.isfile(path), name)
        if os.name != "nt":
            for name in ("scripts/agents-kit", "scripts/verify.sh", "scripts/build-release.sh",
                         "templates/agents-kit.shim.tmpl", "templates/mcp-launch.sh.tmpl",
                         "scripts/agents/mcp-launch.sh"):
                path = os.path.join(ROOT, *name.split("/"))
                proc = _run(["sh", "-n", path], cwd=ROOT)
                self.assertEqual(proc.returncode, 0, (name, proc.stderr))
            # AGENTS_KIT_PYTHON override and clear failure for missing/old interpreter.
            proc = _run(
                [os.path.join(ROOT, "scripts", "agents-kit"), "--version"],
                cwd=ROOT,
                env=_clean_env({"AGENTS_KIT_PYTHON": sys.executable}),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("agents-kit 0.1.0", proc.stdout)
            proc = _run(
                [os.path.join(ROOT, "scripts", "agents-kit"), "--version"],
                cwd=ROOT,
                env=_clean_env({"AGENTS_KIT_PYTHON": os.path.join(ROOT, "does-not-exist-python")}),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Python 3.8+", proc.stderr)
            with tempfile.TemporaryDirectory() as tmp:
                fake = os.path.join(tmp, "fake-python")
                with open(fake, "w", encoding="utf-8") as handle:
                    handle.write("#!/bin/sh\nexit 1\n")
                os.chmod(fake, 0o755)
                proc = _run(
                    [os.path.join(ROOT, "scripts", "agents-kit"), "--version"],
                    cwd=ROOT,
                    env=_clean_env({"AGENTS_KIT_PYTHON": fake}),
                )
                self.assertEqual(proc.returncode, 2)
                self.assertIn("Python 3.8+", proc.stderr)

    def test_license_file_and_metadata(self):
        license_path = os.path.join(ROOT, "LICENSE")
        self.assertTrue(os.path.isfile(license_path))
        with open(license_path, encoding="utf-8") as handle:
            license_text = handle.read()
        self.assertIn("MIT License", license_text)
        self.assertIn("Copyright (c) 2026 chengxuewen", license_text)
        self.assertIn("Permission is hereby granted, free of charge", license_text)
        with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as handle:
            pyproject = handle.read()
        self.assertIn('license = { text = "MIT" }', pyproject)
        self.assertIn("License :: OSI Approved :: MIT License", pyproject)
        with open(os.path.join(ROOT, "setup.py"), encoding="utf-8") as handle:
            setup_text = handle.read()
        self.assertIn('license="MIT"', setup_text)
        self.assertIn("License :: OSI Approved :: MIT License", setup_text)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            readme = handle.read()
        self.assertIn("License: **MIT**", readme)
        with open(os.path.join(ROOT, "packs", "NOTICE.md"), encoding="utf-8") as handle:
            notice = handle.read()
        self.assertIn("AgentsKit itself is released under the MIT License", notice)

    def test_resources_env_override_and_checkout_fallback(self):
        text = resources.read_text("packs/mcp/servers.json")
        self.assertIn('"schema"', text)
        self.assertTrue(resources.exists("templates/mcp-launch.py.tmpl"))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "packs", "mcp", "servers.json")
            os.makedirs(os.path.dirname(path))
            with open(path, "w", encoding="utf-8") as handle:
                handle.write('{"custom": true}\n')
            old = os.environ.get("AGENTS_KIT_ASSETS")
            os.environ["AGENTS_KIT_ASSETS"] = tmp
            try:
                self.assertEqual(resources.read_text("packs/mcp/servers.json"), '{"custom": true}\n')
                with self.assertRaises(OSError):
                    resources.read_text("packs/missing.json")
            finally:
                if old is None:
                    os.environ.pop("AGENTS_KIT_ASSETS", None)
                else:
                    os.environ["AGENTS_KIT_ASSETS"] = old

    def test_pyz_is_self_contained_and_asset_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = os.path.join(tmp, "dist")
            proc = _run(
                [sys.executable, os.path.join(ROOT, "scripts", "build_release.py"), "--version", "0.1.0", "--out", dist],
                cwd=tmp,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            artifact = os.path.join(dist, "agents-kit-0.1.0.pyz")
            self.assertTrue(os.path.isfile(artifact))
            self.assertTrue(os.path.isfile(os.path.join(dist, "SHA256SUMS")))
            with zipfile.ZipFile(artifact) as zf:
                names = set(zf.namelist())
                self.assertIn("agents_kit/_assets/packs/mcp/servers.json", names)
                self.assertIn("agents_kit/_assets/templates/mcp-launch.py.tmpl", names)
                for top in ("packs", "templates"):
                    base = os.path.join(ROOT, top)
                    for dirpath, dirnames, filenames in os.walk(base):
                        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and not d.startswith("."))
                        for name in sorted(filenames):
                            if name.endswith((".pyc", ".pyo")):
                                continue
                            full = os.path.join(dirpath, name)
                            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
                            arc = "agents_kit/_assets/" + rel
                            self.assertIn(arc, names, arc)
                            with open(full, "rb") as handle:
                                self.assertEqual(zf.read(arc), handle.read(), arc)
            project = os.path.join(tmp, "project")
            os.makedirs(project)
            outside = os.path.join(tmp, "outside")
            os.makedirs(outside)
            env = _clean_env()
            for args in (
                ["--version"],
                ["--repo", project, "init"],
                ["--repo", project, "packs", "install", "skills/repo-audit"],
                ["--repo", project, "sync"],
                ["--repo", project, "check", "--json"],
            ):
                proc = _run([sys.executable, artifact] + args, cwd=outside, env=env)
                self.assertEqual(proc.returncode, 0, (args, proc.stdout, proc.stderr))
            self.assertTrue(os.path.isfile(os.path.join(project, ".mcp.json")))
            self.assertTrue(os.path.isfile(os.path.join(project, "scripts", "agents", "mcp-launch.py")))
            self.assertTrue(os.path.isfile(os.path.join(project, ".agents", "skills", "repo-audit", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(project, ".agents", "kit.lock")))

    def test_wheel_embeds_assets_and_runs_outside_checkout(self):
        try:
            import setuptools  # noqa: F401
            import wheel  # noqa: F401
        except Exception:
            self.skipTest("setuptools/wheel not installed")
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "src")
            ignore = shutil.ignore_patterns(
                ".git", "dist", "build", "__pycache__", "*.pyc", "*.pyo", "*.egg-info",
                ".venv", "venv", ".pytest_cache",
            )
            shutil.copytree(ROOT, src, ignore=ignore)
            wheels = os.path.join(tmp, "wheels")
            proc = _run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--wheel-dir", wheels, src],
                cwd=tmp,
                env=_clean_env(),
                timeout=120,
            )
            if proc.returncode != 0 and "No module named" in proc.stderr:
                self.skipTest("pip wheel build dependencies unavailable: %s" % proc.stderr)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            whls = [f for f in os.listdir(wheels) if f.endswith(".whl")]
            self.assertEqual(len(whls), 1)
            wheel_path = os.path.join(wheels, whls[0])
            with zipfile.ZipFile(wheel_path) as zf:
                names = set(zf.namelist())
                self.assertIn("agents_kit/_assets/packs/mcp/servers.json", names)
                self.assertIn("agents_kit/_assets/templates/mcp-launch.py.tmpl", names)
                site = os.path.join(tmp, "site")
                zf.extractall(site)
            project = os.path.join(tmp, "project")
            os.makedirs(project)
            outside = os.path.join(tmp, "outside")
            os.makedirs(outside)
            env = _clean_env({"PYTHONPATH": site})
            for args in (
                ["--version"],
                ["--repo", project, "init"],
                ["--repo", project, "packs", "install", "skills/repo-audit"],
                ["--repo", project, "sync"],
                ["--repo", project, "check", "--json"],
            ):
                proc = _run([sys.executable, "-m", "agents_kit"] + args, cwd=outside, env=env)
                self.assertEqual(proc.returncode, 0, (args, proc.stdout, proc.stderr))
            self.assertTrue(os.path.isfile(os.path.join(project, ".mcp.json")))
            self.assertTrue(os.path.isfile(os.path.join(project, ".agents", "skills", "repo-audit", "SKILL.md")))

    def test_dev_install_cache_copies_verifies_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = os.path.join(tmp, "dist")
            os.makedirs(artifact_dir)
            artifact = os.path.join(artifact_dir, "agents-kit-0.1.0.pyz")
            payload = b"dummy-pyz-content"
            with open(artifact, "wb") as handle:
                handle.write(payload)
            digest = hashlib.sha256(payload).hexdigest()
            sums = os.path.join(artifact_dir, "SHA256SUMS")
            with open(sums, "w", encoding="utf-8") as handle:
                handle.write("%s  agents-kit-0.1.0.pyz\n" % digest)
            cache = os.path.join(tmp, "cache")
            env = _clean_env({"AGENTS_KIT_CACHE": cache, "PYTHONPATH": ROOT})
            proc = _run([sys.executable, "-m", "agents_kit", "--repo", tmp, "dev", "install-cache", artifact], cwd=tmp, env=env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            dest = os.path.join(cache, "0.1.0", "agents-kit-0.1.0.pyz")
            with open(dest, "rb") as handle:
                self.assertEqual(handle.read(), payload)
            proc = _run([sys.executable, "-m", "agents_kit", "--repo", tmp, "dev", "install-cache", artifact], cwd=tmp, env=env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("already installed", proc.stdout.lower())
            with open(sums, "w", encoding="utf-8") as handle:
                handle.write("0" * 64 + "  agents-kit-0.1.0.pyz\n")
            bad_cache = os.path.join(tmp, "bad-cache")
            proc = _run(
                [sys.executable, "-m", "agents_kit", "--repo", tmp, "dev", "install-cache", artifact],
                cwd=tmp,
                env=_clean_env({"AGENTS_KIT_CACHE": bad_cache, "PYTHONPATH": ROOT}),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("SHA256SUMS mismatch", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(bad_cache, "0.1.0")))
            bad_name = os.path.join(artifact_dir, "wrong-name.pyz")
            shutil.copyfile(artifact, bad_name)
            proc = _run(
                [sys.executable, "-m", "agents_kit", "--repo", tmp, "dev", "install-cache", bad_name],
                cwd=tmp,
                env=_clean_env({"AGENTS_KIT_CACHE": cache, "PYTHONPATH": ROOT}),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("agents-kit-<version>.pyz", proc.stderr)
            # Missing SHA256SUMS is refused unless explicitly allowed for dev.
            unsigned_dir = os.path.join(tmp, "unsigned")
            os.makedirs(unsigned_dir)
            unsigned = os.path.join(unsigned_dir, "agents-kit-0.2.0.pyz")
            shutil.copyfile(artifact, unsigned)
            unverified_cache = os.path.join(tmp, "unverified-cache")
            proc = _run(
                [sys.executable, "-m", "agents_kit", "--repo", tmp, "dev", "install-cache", unsigned],
                cwd=tmp,
                env=_clean_env({"AGENTS_KIT_CACHE": unverified_cache, "PYTHONPATH": ROOT}),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("SHA256SUMS not found", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(unverified_cache, "0.2.0")))
            proc = _run(
                [sys.executable, "-m", "agents_kit", "--repo", tmp, "dev", "install-cache", unsigned, "--allow-unverified"],
                cwd=tmp,
                env=_clean_env({"AGENTS_KIT_CACHE": unverified_cache, "PYTHONPATH": ROOT}),
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(os.path.isfile(os.path.join(unverified_cache, "0.2.0", "agents-kit-0.2.0.pyz")))


if __name__ == "__main__":
    unittest.main()
