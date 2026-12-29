# -*- coding: utf-8 -*-
import hashlib
import json
import os
import shutil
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
from tests._support import scrub_env  # noqa: E402


def _clean_env(extra=None):
    env = scrub_env(dict(os.environ))
    env.pop("PYTHONPATH", None)
    if extra:
        env.update(extra)
    return env


def _run(cmd, cwd, env=None, timeout=90):
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env or _clean_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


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
            with tempfile.TemporaryDirectory() as tmp:
                log = os.path.join(tmp, "cwd.log")
                fake = os.path.join(tmp, "fake-python")
                with open(fake, "w", encoding="utf-8") as handle:
                    handle.write('#!/bin/sh\npwd >> "$VERIFY_LOG"\nexit 0\n')
                os.chmod(fake, 0o755)
                proc = _run(
                    [os.path.join(ROOT, "scripts", "verify.sh")],
                    cwd=tmp,
                    env=_clean_env({"AGENTS_KIT_PYTHON": fake, "VERIFY_LOG": log}),
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                with open(log, encoding="utf-8") as handle:
                    lines = [line.strip() for line in handle if line.strip()]
                self.assertGreaterEqual(len(lines), 4)
                for line in lines:
                    self.assertEqual(os.path.realpath(line), os.path.realpath(ROOT))

    def test_usage_report_and_helper_scripts_compile(self):
        import py_compile

        for rel in (
            "scripts/agents/mcp-usage-report.py",
            "templates/mcp-usage-report.py.tmpl",
            "scripts/verify-mcp-e2e.py",
            "scripts/verify-mcp-host-e2e.py",
        ):
            path = os.path.join(ROOT, *rel.split("/"))
            self.assertTrue(os.path.isfile(path), rel)
            with tempfile.TemporaryDirectory() as tmp:
                py_compile.compile(path, cfile=os.path.join(tmp, "out.pyc"), doraise=True)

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
        self.assertTrue(resources.exists("templates/mcp-usage-report.py.tmpl"))
        # Checkout maps logical pack content to the single .agents authoring source.
        skill_rel = "packs/skills/repo-audit/SKILL.md"
        with open(os.path.join(ROOT, ".agents", "skills", "repo-audit", "SKILL.md"), encoding="utf-8") as handle:
            self.assertEqual(resources.read_text(skill_rel), handle.read())
        self.assertEqual(resources.list_files("packs/skills/repo-audit"), ["SKILL.md"])
        self.assertEqual(len(resources.list_files("packs/rules/common")), 22)
        self.assertTrue(resources.exists("packs/agents/code-reviewer.md"))
        self.assertTrue(resources.exists("packs/teams/feature-delivery-team.md"))
        # Local-only files are not exposed through logical pack paths in checkout.
        self.assertFalse(resources.exists("packs/agents/maintainer.md"))
        self.assertFalse(resources.exists("packs/rules/agentskit/constraints.md"))
        self.assertIn("repo-audit/SKILL.md", resources.list_files("packs/skills"))
        self.assertNotIn("maintainer.md", resources.list_files("packs/agents"))
        self.assertFalse(any(name.startswith("agentskit/") for name in resources.list_files("packs/rules")))
        self.assertIn("status.md", resources.list_files("packs/memorys"))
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

    def test_asset_assembly_handles_skill_assets_failures_and_hidden_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "packs"))
            os.makedirs(os.path.join(tmp, "templates"))
            skill_dir = os.path.join(tmp, ".agents", "skills", "demo")
            os.makedirs(os.path.join(skill_dir, "references"))
            with open(os.path.join(skill_dir, "SKILL.md"), "w", encoding="utf-8") as handle:
                handle.write("---\nname: demo\ndescription: Demo\n---\n\n# Demo\n")
            with open(os.path.join(skill_dir, "references", "guide.md"), "w", encoding="utf-8") as handle:
                handle.write("# Guide\n")
            with open(os.path.join(tmp, "packs", ".hidden"), "w", encoding="utf-8") as handle:
                handle.write("secret\n")
            with open(os.path.join(tmp, "templates", ".DS_Store"), "w", encoding="utf-8") as handle:
                handle.write("junk\n")
            with open(os.path.join(tmp, "packs", "index.json"), "w", encoding="utf-8") as handle:
                json.dump({"schema": 1, "entries": [{
                    "id": "skills/demo", "kind": "skill",
                    "path": "skills/demo/SKILL.md",
                }]}, handle)
            files = dict(resources.iter_asset_files(tmp))
            self.assertIn("packs/skills/demo/SKILL.md", files)
            self.assertIn("packs/skills/demo/references/guide.md", files)
            self.assertNotIn("packs/.hidden", files)
            self.assertNotIn("templates/.DS_Store", files)

            # Corrupt index and missing source fail closed instead of silently producing a partial build.
            with open(os.path.join(tmp, "packs", "index.json"), "w", encoding="utf-8") as handle:
                handle.write("{broken")
            with self.assertRaises(ValueError):
                resources.iter_asset_files(tmp)
            with open(os.path.join(tmp, "packs", "index.json"), "w", encoding="utf-8") as handle:
                json.dump({"schema": 1, "entries": [{
                    "id": "skills/missing", "kind": "skill",
                    "path": "skills/missing/SKILL.md",
                }]}, handle)
            with self.assertRaises(ValueError):
                resources.iter_asset_files(tmp)

            # Symlinked assets are rejected fail-closed.
            if os.name != "nt":
                with open(os.path.join(tmp, "packs", "index.json"), "w", encoding="utf-8") as handle:
                    json.dump({"schema": 1, "entries": [{
                        "id": "skills/demo", "kind": "skill",
                        "path": "skills/demo/SKILL.md",
                    }]}, handle)
                outside = os.path.join(tmp, "outside.txt")
                with open(outside, "w", encoding="utf-8") as handle:
                    handle.write("outside\n")
                os.symlink(outside, os.path.join(skill_dir, "linked.txt"))
                with self.assertRaises(ValueError):
                    resources.iter_asset_files(tmp)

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
                asset_files = resources.iter_asset_files(ROOT)
                self.assertTrue(asset_files)
                for rel, full in asset_files:
                    arc = "agents_kit/_assets/" + rel
                    self.assertIn(arc, names, arc)
                    with open(full, "rb") as handle:
                        self.assertEqual(zf.read(arc), handle.read(), arc)
                    mode = (zf.getinfo(arc).external_attr >> 16) & 0o777
                    self.assertEqual(mode, os.stat(full).st_mode & 0o777, arc)
                self.assertIn("agents_kit/_assets/packs/skills/repo-audit/SKILL.md", names)
                self.assertIn("agents_kit/_assets/packs/rules/common/coding-style.md", names)
                self.assertIn("agents_kit/_assets/packs/agents/code-reviewer.md", names)
                self.assertIn("agents_kit/_assets/packs/teams/feature-delivery-team.md", names)
                self.assertNotIn("agents_kit/_assets/packs/agents/maintainer.md", names)
                self.assertNotIn("agents_kit/_assets/packs/rules/agentskit/constraints.md", names)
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

    def test_build_release_validates_version_and_preserves_unrelated_sums(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = os.path.join(tmp, "dist")
            script = os.path.join(ROOT, "scripts", "build_release.py")
            proc = _run([sys.executable, script, "--version", "0.1.0", "--out", dist], cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            sums = os.path.join(dist, "SHA256SUMS")
            with open(sums, "a", encoding="utf-8") as handle:
                handle.write("deadbeef  other-agents-kit-0.1.0.pyz\n")
            proc = _run([sys.executable, script, "--version", "0.1.0", "--out", dist], cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            with open(sums, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
            self.assertIn("deadbeef  other-agents-kit-0.1.0.pyz", lines)
            current = [line for line in lines if line.endswith("  agents-kit-0.1.0.pyz")]
            self.assertEqual(len(current), 1, lines)
            for bad in ("../evil", "0.1.0/../../evil", "0.1.0\\evil"):
                proc = _run([sys.executable, script, "--version", bad, "--out", dist], cwd=tmp)
                self.assertNotEqual(proc.returncode, 0, bad)
                self.assertIn("invalid --version", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, "evil.pyz")))

    def test_wheel_embeds_assets_and_runs_outside_checkout(self):
        try:
            import setuptools  # noqa: F401
            import wheel  # noqa: F401
        except ImportError:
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
                self.assertIn("agents_kit/_assets/packs/skills/repo-audit/SKILL.md", names)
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

    def test_sdist_includes_single_source_assets_and_builds_wheel(self):
        try:
            import setuptools  # noqa: F401
            import wheel  # noqa: F401
        except ImportError:
            self.skipTest("setuptools/wheel not installed")
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "src")
            ignore = shutil.ignore_patterns(
                ".git", "dist", "build", "__pycache__", "*.pyc", "*.pyo", "*.egg-info",
                ".venv", "venv", ".pytest_cache", ".cache",
            )
            shutil.copytree(ROOT, src, ignore=ignore)
            dist = os.path.join(tmp, "dist")
            env = _clean_env()
            proc = _run([sys.executable, "setup.py", "sdist", "--dist-dir", dist], cwd=src, env=env, timeout=120)
            if proc.returncode != 0 and ("No module named" in proc.stderr or "invalid command" in proc.stderr):
                self.skipTest("sdist build dependencies unavailable: %s" % proc.stderr)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            archives = [f for f in os.listdir(dist) if f.endswith(".tar.gz")]
            self.assertEqual(len(archives), 1)
            archive = os.path.join(dist, archives[0])
            import tarfile
            with tarfile.open(archive, "r:gz") as tf:
                names = set(tf.getnames())
            prefix = archives[0][:-len(".tar.gz")]
            for rel in (
                ".agents/skills/repo-audit/SKILL.md",
                ".agents/rules/common/coding-style.md",
                ".agents/agents/code-reviewer.md",
                ".agents/teams/feature-delivery-team.md",
                "packs/index.json",
                "templates/mcp-launch.py.tmpl",
            ):
                self.assertIn(prefix + "/" + rel, names, rel)
            wheels = os.path.join(tmp, "wheels")
            proc = _run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--wheel-dir", wheels, archive],
                cwd=tmp,
                env=env,
                timeout=120,
            )
            if proc.returncode != 0 and "No module named" in proc.stderr:
                self.skipTest("pip wheel build dependencies unavailable: %s" % proc.stderr)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            whls = [f for f in os.listdir(wheels) if f.endswith(".whl")]
            self.assertEqual(len(whls), 1)
            with zipfile.ZipFile(os.path.join(wheels, whls[0])) as zf:
                wheel_names = set(zf.namelist())
            self.assertIn("agents_kit/_assets/packs/skills/repo-audit/SKILL.md", wheel_names)
            self.assertIn("agents_kit/_assets/packs/rules/common/coding-style.md", wheel_names)
            self.assertIn("agents_kit/_assets/templates/mcp-launch.py.tmpl", wheel_names)
            self.assertNotIn("agents_kit/_assets/packs/agents/maintainer.md", wheel_names)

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
