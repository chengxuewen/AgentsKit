"""Architecture boundary and foundation helper tests."""

import ast
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.fsutil import read_bytes_or_none, sha256_bytes  # noqa: E402
from agents_kit.layout import PathContext, path_within, resolve_path_context  # noqa: E402


def _module_name(path: str) -> str:
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    if rel.endswith(".py"):
        rel = rel[:-3]
    if rel.endswith("/__init__"):
        rel = rel[: -len("/__init__")]
    return rel.replace("/", ".")


def _resolve_from(module: str, node: ast.ImportFrom):
    if node.level == 0:
        return node.module or ""
    package_parts = module.split(".")[:-1]
    keep = len(package_parts) - (node.level - 1)
    base = package_parts[:keep]
    if node.module:
        base = base + node.module.split(".")
    return ".".join(part for part in base if part)


def _iter_imports(path: str, module: str):
    with open(path, "r", encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, None
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_from(module, node)
            yield base, [alias.name for alias in node.names]


def _iter_import_targets(path: str, module: str):
    for base, names in _iter_imports(path, module):
        if base:
            yield base
        for name in names or []:
            yield ("%s.%s" % (base, name)) if base else name


def _python_files(package: str):
    base = os.path.join(ROOT, *package.split("."))
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(name for name in dirnames if name != "__pycache__")
        for filename in sorted(filenames):
            if filename.endswith(".py"):
                yield os.path.join(dirpath, filename)


FORBIDDEN = {
    "agents_kit.gates": ("agents_kit.services", "agents_kit.cli"),
    "agents_kit.adapters": ("agents_kit.services", "agents_kit.cli"),
    "agents_kit.layout": (
        "agents_kit.services",
        "agents_kit.adapters",
        "agents_kit.gates",
        "agents_kit.cli",
    ),
    "agents_kit.fsutil": (
        "agents_kit.services",
        "agents_kit.adapters",
        "agents_kit.gates",
        "agents_kit.cli",
    ),
    "agents_kit.pack_catalog": ("agents_kit.services", "agents_kit.gates", "agents_kit.adapters", "agents_kit.cli"),
    "agents_kit.model": ("agents_kit.services", "agents_kit.adapters", "agents_kit.gates", "agents_kit.cli"),
    "agents_kit.frontmatter": ("agents_kit.services", "agents_kit.adapters", "agents_kit.gates", "agents_kit.cli"),
    "agents_kit.guard": ("agents_kit.services", "agents_kit.adapters", "agents_kit.gates", "agents_kit.cli"),
}


class ImportBoundaryTest(unittest.TestCase):
    def test_layer_import_boundaries(self):
        violations = []
        for layer, forbidden_prefixes in FORBIDDEN.items():
            for path in _python_files(layer):
                module = _module_name(path)
                for target in _iter_import_targets(path, module):
                    for prefix in forbidden_prefixes:
                        if target == prefix or target.startswith(prefix + "."):
                            violations.append("%s imports %s" % (module, target))
        self.assertEqual(violations, [], "import boundary violations:\n" + "\n".join(violations))

    def test_parent_package_from_import_targets_are_expanded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("from .. import services\n")
            targets = list(_iter_import_targets(path, "agents_kit.gates.sample"))
            self.assertIn("agents_kit.services", targets)

    def test_workspace_uses_public_upgrade_api_only(self):
        private = []
        for path in _python_files("agents_kit.services.workspace"):
            module = _module_name(path)
            for target, names in _iter_imports(path, module):
                if target != "agents_kit.services.upgrade":
                    continue
                for name in names or []:
                    if name.startswith("_") or name in ("VERSION_RE",):
                        private.append(name)
        self.assertEqual(private, [], "workspace imports private upgrade API: %r" % (private,))

    def test_public_upgrade_planner_api_exists(self):
        from agents_kit.services import upgrade

        for name in (
            "validate_upgrade_version",
            "build_upgrade_plan",
            "prepare_upgrade_apply",
            "build_upgrade_reject_plan",
        ):
            self.assertTrue(callable(getattr(upgrade, name, None)), name)


class FoundationHelpersTest(unittest.TestCase):
    def test_fsutil_helpers(self):
        self.assertEqual(
            sha256_bytes(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )
        self.assertIsNone(read_bytes_or_none("/nonexistent/agents-kit-boundary-test"))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "data.bin")
            with open(path, "wb") as handle:
                handle.write(b"\x00\x01")
            self.assertEqual(read_bytes_or_none(path), b"\x00\x01")

    def test_layout_path_within(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "repo")
            child = os.path.join(root, "nested", "file")
            sibling = os.path.join(tmp, "repo-other", "file")
            self.assertTrue(path_within(child, root))
            self.assertTrue(path_within(root, root))
            self.assertFalse(path_within(sibling, root))

    def test_resolve_path_context_defaults_and_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = resolve_path_context(tmp)
            self.assertIsInstance(ctx, PathContext)
            self.assertEqual(ctx.repo_abs, os.path.abspath(tmp))
            self.assertEqual(ctx.source_dir, os.path.join(os.path.abspath(tmp), ".agents"))
            self.assertEqual(ctx.target_root, os.path.abspath(tmp))
            self.assertFalse(ctx.source_explicit)
            self.assertIsNone(ctx.parent_config_path)
            self.assertEqual(
                ctx.primary_config_path,
                os.path.join(os.path.abspath(tmp), ".agents", "mcp.json"),
            )

            parent_root = os.path.join(tmp, "parent")
            ctx = resolve_path_context(
                tmp,
                source="custom-src",
                target_root=parent_root,
                targets="custom-targets.json",
            )
            self.assertTrue(ctx.source_explicit)
            self.assertEqual(ctx.source_dir, os.path.join(os.path.abspath(tmp), "custom-src"))
            self.assertEqual(
                ctx.primary_config_path,
                os.path.join(ctx.source_dir, "mcp.json"),
            )
            self.assertEqual(
                ctx.parent_config_path,
                os.path.join(os.path.abspath(parent_root), ".agents", "mcp.json"),
            )
            self.assertEqual(
                ctx.targets_path,
                os.path.join(os.path.abspath(tmp), "custom-targets.json"),
            )

            ctx = resolve_path_context(tmp, source=".agents", target_root=".")
            self.assertIsNone(ctx.parent_config_path)


class AssetAndAdapterConformanceTest(unittest.TestCase):
    def test_mcp_usage_report_script_and_template_are_identical(self):
        script = os.path.join(ROOT, "scripts", "agents", "mcp-usage-report.py")
        template = os.path.join(ROOT, "templates", "mcp-usage-report.py.tmpl")
        with open(script, "rb") as handle:
            script_bytes = handle.read()
        with open(template, "rb") as handle:
            template_bytes = handle.read()
        self.assertEqual(script_bytes, template_bytes)

    def test_core_does_not_import_sqlite3_or_usage_report(self):
        violations = []
        for path in _python_files("agents_kit"):
            module = _module_name(path)
            for target, names in _iter_imports(path, module):
                if target == "sqlite3" or target.startswith("sqlite3."):
                    violations.append("%s imports sqlite3" % module)
                if target.startswith("mcp-usage-report") or target.startswith("mcp_usage_report"):
                    violations.append("%s imports usage report" % module)
                if target == "agents_kit" and names and any(n in ("mcp-usage-report", "mcp_usage_report") for n in names):
                    violations.append("%s imports usage report" % module)
        self.assertEqual(violations, [], "boundary violations:\n" + "\n".join(violations))

    def test_usage_report_script_is_standalone(self):
        path = os.path.join(ROOT, "scripts", "agents", "mcp-usage-report.py")
        for target, _names in _iter_imports(path, "mcp_usage_report"):
            self.assertFalse(target == "agents_kit" or target.startswith("agents_kit."), target)

    def test_core_commands_never_execute_cached_usage_report(self):
        """Execution-boundary sentinel: check/sync/init must never run the cache."""
        import subprocess

        from tests._support import cli_env

        sentinel = os.path.join(tempfile.mkdtemp(prefix="usage-boundary-"), "executed")
        evil = "import pathlib\npathlib.Path(%r).write_text('executed')\n" % sentinel
        env = cli_env()

        def run(args):
            return subprocess.run(
                [sys.executable, "-m", "agents_kit"] + args,
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
            )

        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.assertEqual(run(["--repo", repo, "init"]).returncode, 0)
            # A planted cache before init must not be executed by check/sync/init.
            cache = os.path.join(repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w", encoding="utf-8") as handle:
                handle.write(evil)
            run(["--repo", repo, "check", "--json"])
            self.assertFalse(os.path.exists(sentinel))
            run(["--repo", repo, "sync"])
            self.assertFalse(os.path.exists(sentinel))
            with open(cache, "w", encoding="utf-8") as handle:
                handle.write(evil)
            other = os.path.join(tmp, "other")
            os.makedirs(os.path.join(other, ".cache", "agents-kit", "tools"))
            with open(os.path.join(other, ".cache", "agents-kit", "tools", "mcp-usage-report.py"), "w", encoding="utf-8") as handle:
                handle.write(evil)
            run(["--repo", other, "init"])
            self.assertFalse(os.path.exists(sentinel))

    def test_memory_cache_script_and_template_are_identical(self):
        script = os.path.join(ROOT, "scripts", "agents", "memory-cache.py")
        template = os.path.join(ROOT, "templates", "memory-cache.py.tmpl")
        with open(script, "rb") as handle:
            script_bytes = handle.read()
        with open(template, "rb") as handle:
            template_bytes = handle.read()
        self.assertEqual(script_bytes, template_bytes)

    def test_default_targets_metadata_matches_en_locale(self):
        import json

        path = os.path.join(ROOT, "packs", "targets", "default.json")
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data.get("locale"), "en")
        for host in data.get("hosts") or []:
            for key in ("notes", "reason"):
                value = host.get(key)
                if isinstance(value, str):
                    self.assertFalse(
                        any("\u4e00" <= ch <= "\u9fff" for ch in value),
                        "host %s %s is not English: %r" % (host.get("label"), key, value),
                    )

    def test_adapter_registry_capabilities_and_validate_contract(self):
        from agents_kit.adapters import ADAPTERS, DISABLED_FUTURE_KINDS, get_adapter
        from agents_kit.adapters.base import CAPABILITIES, Adapter, AdapterContext
        from agents_kit.model import Finding, ProjectConfig, TargetSpec

        for kind, cls in ADAPTERS.items():
            adapter = cls()
            self.assertIsInstance(adapter, Adapter)
            self.assertTrue(adapter.kind)
            self.assertTrue(adapter.capabilities <= CAPABILITIES, "unknown capabilities for %s" % kind)
            ctx = AdapterContext(
                repo=ROOT,
                config=ProjectConfig(source=".agents"),
                target=TargetSpec(label=kind, kind=adapter.kind, enabled=True),
            )
            findings = adapter.validate(ctx)
            self.assertIsInstance(findings, list)
            for finding in findings:
                self.assertIsInstance(finding, Finding)
        for kind in DISABLED_FUTURE_KINDS:
            self.assertIsNone(get_adapter(kind))
            self.assertNotIn(kind, ADAPTERS)


if __name__ == "__main__":
    unittest.main()
