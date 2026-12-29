import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.config import ConfigError
from agents_kit.mcp import (  # noqa: E402
    MCP_CONFIG_REL,
    effective_launcher,
    launcher_invocation,
    load_catalog,
    load_effective_mcp,
    load_mcp_config,
    migrate_schema1_to_schema2,
    resolve_servers,
)
from agents_kit.layout import resolve_path_context  # noqa: E402
from tests._support import cli_env, run_cli as _shared_run_cli, scrub_env  # noqa: E402


class CliMixin:
    def run_cli(self, args, env_extra=None, cwd=None):
        return _shared_run_cli(args, env_extra=env_extra, cwd=cwd)

    def init_repo(self, tmp, extra=None):
        args = ["--repo", tmp, "init"]
        if extra:
            args.extend(extra)
        proc = self.run_cli(args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(os.path.join(tmp, "pixi.toml"), "w", encoding="utf-8") as handle:
            handle.write("[environments]\nserena = { features = [\"serena\"] }\n[tasks]\nmcp-serena = \"serena start-mcp-server --context=ide --project-from-cwd\"\n")
        return proc

    def read_json(self, path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def write_json(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def read_text(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def run_launcher(self, tmp, *args, env_extra=None):
        rel = effective_launcher("scripts/agents/mcp-launch.sh")
        launcher = os.path.join(tmp, *rel.split(os.sep))
        if os.name == "nt":
            cmd = ["cmd", "/c", launcher] + list(args)
        else:
            cmd = [launcher] + list(args)
        env = cli_env(env_extra=env_extra)
        return subprocess.run(cmd, capture_output=True, text=True, env=env)


class CatalogAndConfigTest(unittest.TestCase):
    def test_catalog_has_four_builtins_schema2(self):
        catalog = load_catalog()
        self.assertEqual(catalog["schema"], 2)
        servers = catalog["servers"]
        self.assertEqual(
            list(servers.keys()),
            ["local-codegraph", "local-playwright", "local-serena", "local-mcap"],
        )
        codegraph = servers["local-codegraph"]
        self.assertEqual(codegraph["pkg"], "@colbymchenry/codegraph")
        self.assertEqual(codegraph["version"], "1.6.7")
        self.assertEqual(codegraph["args"], ["serve", "--mcp"])
        self.assertIn("node", codegraph["requires"])
        self.assertTrue(codegraph["default_enabled"])
        playwright = servers["local-playwright"]
        self.assertEqual(playwright["pkg"], "@playwright/mcp")
        self.assertEqual(playwright["version"], "0.0.82")
        self.assertIn("node", playwright["requires"])
        self.assertIn("chromium", playwright["requires"])
        self.assertFalse(playwright["default_enabled"])
        serena = servers["local-serena"]
        self.assertEqual(serena["kind"], "pixi")
        self.assertEqual(serena["pixi_env"], "serena")
        self.assertEqual(serena["task"], "mcp-serena")
        self.assertEqual(serena["version"], "2.1.0")
        self.assertIn("pixi", serena["requires"])
        self.assertTrue(serena["default_enabled"])
        mcap = servers["local-mcap"]
        self.assertEqual(mcap["kind"], "project")
        self.assertEqual(mcap["provider"], "MediaServo")
        self.assertIn("python3", mcap["requires"])
        self.assertIn("provider", mcap["requires"])
        self.assertFalse(mcap["default_enabled"])

    def test_schema2_defaults_overrides_custom_and_missing_builtin(self):
        catalog = load_catalog()
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            mcp_path = os.path.join(tmp, MCP_CONFIG_REL)
            data = {
                "schema": 2,
                "launcher": "scripts/agents/mcp-launch.sh",
                "servers": {
                    "local-codegraph": {
                        "enabled": True,
                        "command": sys.executable,
                        "args": ["-c", "print('cg')"],
                        "version": "9.9.9",
                        "env": {"FOO": "bar"},
                    },
                    "local-playwright": {"enabled": True},
                    "custom-stdio": {
                        "enabled": True,
                        "type": "stdio",
                        "command": "my-mcp",
                        "args": ["--flag"],
                        "env": {"CUSTOM": "1"},
                    },
                    "custom-remote": {"enabled": True, "type": "remote", "url": "https://example.test/mcp"},
                    "custom-off": {"enabled": False, "type": "stdio", "command": "off-mcp"},
                },
            }
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
            pathctx = resolve_path_context(tmp)
            config = load_effective_mcp(pathctx)
            self.assertEqual(config.schema, 2)
            self.assertFalse(config.legacy)
            resolved = resolve_servers(catalog, config, tmp)
            by_name = {entry["name"]: entry for entry in resolved}
            self.assertEqual(
                [e["name"] for e in resolved],
                ["local-codegraph", "local-playwright", "local-serena", "local-mcap", "custom-off", "custom-remote", "custom-stdio"],
            )
            self.assertTrue(by_name["local-codegraph"]["enabled"])
            self.assertEqual(by_name["local-codegraph"]["source"], "project")
            self.assertTrue(by_name["local-codegraph"]["allow_fetch"])
            self.assertTrue(by_name["local-serena"]["allow_fetch"])
            self.assertEqual(by_name["local-codegraph"]["command"], [sys.executable, "-c", "print('cg')"])
            self.assertEqual(by_name["local-codegraph"]["env"], {"FOO": "bar"})
            self.assertEqual(by_name["local-codegraph"]["version"], "9.9.9")
            self.assertTrue(by_name["local-playwright"]["enabled"])
            # Omitted built-ins follow catalog default_enabled.
            self.assertTrue(by_name["local-serena"]["enabled"])
            self.assertEqual(by_name["local-serena"]["source"], "default")
            self.assertFalse(by_name["local-mcap"]["enabled"])
            self.assertTrue(by_name["custom-stdio"]["builtin"] is False)
            self.assertEqual(by_name["custom-stdio"]["command"], ["my-mcp", "--flag"])
            self.assertEqual(by_name["custom-remote"]["type"], "remote")
            self.assertFalse(by_name["custom-off"]["enabled"])

    def test_schema1_legacy_read_and_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            legacy = {
                "schema": 1,
                "mcpServers": {
                    "local-codegraph": {"command": sys.executable, "args": ["-c", "print('cg')"], "environment": {"A": "B"}},
                    "legacy-custom": {"command": sys.executable, "args": ["-c", "print('legacy')"], "enabled": True},
                },
            }
            path = os.path.join(tmp, MCP_CONFIG_REL)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(legacy, handle)
            config = load_mcp_config(path)
            self.assertTrue(config.legacy)
            self.assertEqual(config.schema, 1)
            resolved = resolve_servers(load_catalog(), config, tmp)
            self.assertEqual([e["name"] for e in resolved], ["local-codegraph", "legacy-custom"])
            self.assertEqual(resolved[0]["source"], "legacy")
            self.assertEqual(resolved[0]["env"], {"A": "B"})
            migrated = migrate_schema1_to_schema2(legacy, catalog=load_catalog())
            self.assertEqual(migrated["schema"], 2)
            self.assertTrue(migrated["servers"]["local-codegraph"]["enabled"])
            self.assertTrue(migrated["servers"]["legacy-custom"]["enabled"])
            self.assertFalse(migrated["servers"]["local-serena"]["enabled"])
            self.assertFalse(migrated["servers"]["local-mcap"]["enabled"])

    def test_probe_provider_and_schema1_validation(self):
        from agents_kit.mcp.resolve import probe_dependency

        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts", "agents"))
            provider = os.path.join(tmp, "scripts", "agents", "mcp-mcap.py")
            with open(provider, "w", encoding="utf-8") as handle:
                handle.write("# provider\n")
            probed = probe_dependency(
                "provider",
                tmp,
                {},
                {"provider_paths": ["scripts/agents/mcp-mcap.py"]},
            )
            self.assertTrue(probed["ok"], probed)
            for bad in (
                {"mcpServers": {"bad": {"command": "x", "args": "abc"}}},
                {"mcpServers": {"bad": {"command": "x", "env": {"A": 1}}}},
                {"mcpServers": {"bad": {"url": "   "}}},
            ):
                with self.assertRaises(ConfigError):
                    migrate_schema1_to_schema2(bad)

    def test_invalid_mcp_config_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            path = os.path.join(tmp, MCP_CONFIG_REL)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"schema": 99, "servers": {}}, handle)
            with self.assertRaises(ConfigError):
                load_mcp_config(path)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{bad json")
            with self.assertRaises(ConfigError):
                load_mcp_config(path)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"schema": 2, "allow_fetch": "yes", "servers": {}}, handle)
            with self.assertRaises(ConfigError):
                load_mcp_config(path)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"schema": 2, "servers": {"local-codegraph": {"allow_fetch": "no"}}}, handle)
            with self.assertRaises(ConfigError):
                load_mcp_config(path)


class CrossPlatformTest(CliMixin, unittest.TestCase):
    def test_effective_launcher_and_invocation_per_platform(self):
        posix = effective_launcher("scripts/agents/mcp-launch.sh", is_windows=False)
        self.assertEqual(posix, "scripts/agents/mcp-launch.sh")
        self.assertEqual(
            launcher_invocation("scripts/agents/mcp-launch.sh", "local-serena", is_windows=False),
            ["scripts/agents/mcp-launch.sh", "local-serena"],
        )
        win = effective_launcher("scripts/agents/mcp-launch.sh", is_windows=True)
        self.assertEqual(win, "scripts\\agents\\mcp-launch.cmd")
        self.assertEqual(
            launcher_invocation("scripts/agents/mcp-launch.sh", "local-serena", is_windows=True),
            ["cmd", "/c", "scripts\\agents\\mcp-launch.cmd", "local-serena"],
        )
        self.assertEqual(
            effective_launcher("tools/run.cmd", is_windows=False),
            "tools/run.sh",
        )

    def test_init_writes_cross_platform_launchers_and_windows_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            for rel in (
                "scripts/agents/mcp-launch.py",
                "scripts/agents/mcp-launch.sh",
                "scripts/agents/mcp-launch.cmd",
            ):
                self.assertTrue(os.path.isfile(os.path.join(tmp, *rel.split("/"))), rel)
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "scripts", "agents-kit.cmd")))
            self.assertTrue(
                os.path.isfile(os.path.join(ROOT, "templates", "agents-kit.shim.cmd.tmpl"))
            )
            self.assertTrue(
                os.path.isfile(os.path.join(ROOT, "templates", "mcp-launch.cmd.tmpl"))
            )


class InitAndMcpCliTest(CliMixin, unittest.TestCase):
    def test_init_rejects_unknown_hosts_before_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--hosts", "opencode,opencdoe"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("unknown host", proc.stderr.lower())
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents")))
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "init", "--hosts", "opencode,opencdoe"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("未知宿主标签", proc.stderr)

    def test_mcp_invalid_field_types_and_invalid_targets_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            mcp_path = os.path.join(tmp, MCP_CONFIG_REL)
            with open(mcp_path, encoding="utf-8") as handle:
                original = json.load(handle)
            cases = [
                ("command must be", {"local-codegraph": {"command": {"bad": 1}}}),
                ("args must be a list of strings", {"custom-stdio": {"enabled": True, "command": "x", "args": [1]}}),
                ("url must be a non-empty string", {"custom-remote": {"enabled": True, "type": "remote", "url": {"x": 1}}}),
                ("env must map strings to strings", {"local-codegraph": {"env": {"A": 1}}}),
                ("provider_path must be", {"local-mcap": {"provider_path": {"x": 1}}}),
                ("requires must be a list", {"custom": {"enabled": True, "command": "x", "requires": 5}}),
                ("environment must map strings to strings", {"local-codegraph": {"environment": {"A": 1}}}),
            ]
            for expected, mutation in cases:
                data = json.loads(json.dumps(original))
                data["servers"].update(mutation)
                self.write_json(mcp_path, data)
                proc = self.run_cli(["--repo", tmp, "mcp", "list", "--json"])
                self.assertEqual(proc.returncode, 2, expected + proc.stdout + proc.stderr)
                self.assertIn(expected, proc.stderr)
                proc = self.run_cli(["--repo", tmp, "check", "--json"])
                self.assertEqual(proc.returncode, 2, expected + proc.stdout + proc.stderr)
                self.assertIn("error", json.loads(proc.stdout))
                proc = self.run_cli(["--repo", tmp, "sync"])
                self.assertEqual(proc.returncode, 2, expected + proc.stdout + proc.stderr)
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(original, handle)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            with open(targets_path, encoding="utf-8") as handle:
                targets = json.load(handle)
            targets["packs"] = 123
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "mcp", "list", "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("packs must be a list of strings", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "mcp", "enable", "local-playwright"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("packs must be a list of strings", proc.stderr)

    def test_init_default_generates_explicit_four_and_executable_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            data = self.read_json(os.path.join(tmp, MCP_CONFIG_REL))
            self.assertEqual(data["schema"], 2)
            self.assertEqual(data["launcher"], "scripts/agents/mcp-launch.sh")
            self.assertEqual(list(data["servers"].keys()), [
                "local-codegraph", "local-playwright", "local-serena", "local-mcap"
            ])
            self.assertTrue(data["servers"]["local-codegraph"]["enabled"])
            self.assertTrue(data["servers"]["local-serena"]["enabled"])
            self.assertFalse(data["servers"]["local-playwright"]["enabled"])
            self.assertFalse(data["servers"]["local-mcap"]["enabled"])
            launcher = os.path.join(tmp, "scripts", "agents", "mcp-launch.sh")
            self.assertTrue(os.path.isfile(launcher))
            self.assertTrue(os.path.isfile(os.path.join(tmp, "scripts", "agents", "mcp-launch.py")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, "scripts", "agents", "mcp-launch.cmd")))
            if os.name != "nt":
                self.assertTrue(os.access(launcher, os.X_OK))
            targets = self.read_json(os.path.join(tmp, ".agents", "targets.json"))
            self.assertEqual(targets["schema"], 3)

    def test_init_mcp_none_all_and_list(self):
        with tempfile.TemporaryDirectory() as tmp_none:
            self.init_repo(tmp_none, ["--mcp", "none"])
            data = self.read_json(os.path.join(tmp_none, MCP_CONFIG_REL))
            self.assertEqual(len(data["servers"]), 4)
            self.assertTrue(all(not item["enabled"] for item in data["servers"].values()))
        with tempfile.TemporaryDirectory() as tmp_all:
            self.init_repo(tmp_all, ["--mcp", "all"])
            data = self.read_json(os.path.join(tmp_all, MCP_CONFIG_REL))
            self.assertTrue(all(item["enabled"] for item in data["servers"].values()))
        with tempfile.TemporaryDirectory() as tmp_list:
            self.init_repo(tmp_list, ["--mcp", "local-playwright,local-mcap"])
            data = self.read_json(os.path.join(tmp_list, MCP_CONFIG_REL))
            self.assertFalse(data["servers"]["local-codegraph"]["enabled"])
            self.assertTrue(data["servers"]["local-playwright"]["enabled"])
            self.assertFalse(data["servers"]["local-serena"]["enabled"])
            self.assertTrue(data["servers"]["local-mcap"]["enabled"])
        with tempfile.TemporaryDirectory() as tmp_bad:
            proc = self.run_cli(["--repo", tmp_bad, "init", "--mcp", "does-not-exist"])
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(os.path.exists(os.path.join(tmp_bad, ".agents")))

    def test_mcp_list_json_and_repo_positions(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "mcp", "list", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(len(data["servers"]), 4)
            names = [s["name"] for s in data["servers"]]
            self.assertEqual(names, ["local-codegraph", "local-playwright", "local-serena", "local-mcap"])
            for entry in data["servers"]:
                self.assertIn("dependencies", entry)
                self.assertIn("enabled", entry)
                self.assertIn("source", entry)
            # --repo after action and between mcp/action
            proc2 = self.run_cli(["mcp", "list", "--json", "--repo", tmp])
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertEqual(len(json.loads(proc2.stdout)["servers"]), 4)
            proc3 = self.run_cli(["mcp", "--repo", tmp, "list", "--json"])
            self.assertEqual(proc3.returncode, 0, proc3.stderr)
            self.assertEqual(len(json.loads(proc3.stdout)["servers"]), 4)
            # relative --repo
            parent = os.path.dirname(tmp)
            rel = os.path.basename(tmp)
            proc4 = self.run_cli(["mcp", "list", "--json", "--repo", rel], cwd=parent)
            self.assertEqual(proc4.returncode, 0, proc4.stderr)

    def test_mcp_enable_disable_only_changes_config_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "mcp", "enable", "local-playwright"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("sync", proc.stdout)
            self.assertIn("check", proc.stdout)
            data = self.read_json(os.path.join(tmp, MCP_CONFIG_REL))
            self.assertTrue(data["servers"]["local-playwright"]["enabled"])
            # Enable/disable must not create generated layer files.
            self.assertFalse(os.path.exists(os.path.join(tmp, ".mcp.json")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".opencode", "opencode.json")))
            proc = self.run_cli(["--repo", tmp, "mcp", "disable", "local-playwright"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = self.read_json(os.path.join(tmp, MCP_CONFIG_REL))
            self.assertFalse(data["servers"]["local-playwright"]["enabled"])
            # unknown name
            proc = self.run_cli(["--repo", tmp, "mcp", "enable", "nope"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unknown", proc.stderr.lower())
            # uninitialized target
            with tempfile.TemporaryDirectory() as empty:
                proc = self.run_cli(["--repo", empty, "mcp", "disable", "local-playwright"])
                self.assertEqual(proc.returncode, 2)

    def test_mcp_status_json_reflects_enablement_and_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "mcp", "status", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(
                data["config"]["enabled"],
                ["local-codegraph", "local-serena"],
            )
            self.assertFalse(data["generated"]["mcp_json"]["exists"])
            self.assertFalse(data["consistent"])
            self.run_cli(["--repo", tmp, "sync"])
            proc = self.run_cli(["--repo", tmp, "mcp", "status", "--json"])
            data = json.loads(proc.stdout)
            self.assertTrue(data["consistent"])
            self.assertTrue(data["generated"]["mcp_json"]["consistent"])
            self.assertTrue(data["generated"]["opencode"]["consistent"])
            # status summary includes MCP info
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            status_data = json.loads(proc.stdout)
            self.assertEqual(status_data["mcp"]["total"], 4)
            self.assertIn("local-codegraph", status_data["mcp"]["enabled"])
            proc = self.run_cli(["--repo", tmp, "status"])
            self.assertIn("mcp:", proc.stdout.lower())

    def test_repo_validation_exit_2(self):
        proc = self.run_cli(["--repo", "/definitely/not/a/dir", "status"])
        self.assertEqual(proc.returncode, 2)
        with tempfile.NamedTemporaryFile() as handle:
            proc = self.run_cli(["--repo", handle.name, "mcp", "list"])
            self.assertEqual(proc.returncode, 2)

    def test_doctor_reports_mcp_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "doctor", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            names = [c["name"] for c in data["checks"]]
            self.assertIn("node", names)
            self.assertIn("pixi", names)
            self.assertIn("provider", names)


class SyncAndCheckTest(CliMixin, unittest.TestCase):
    def test_sync_generates_idempotent_preserves_non_mcp_and_omits_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            opencode_path = os.path.join(tmp, ".opencode", "opencode.json")
            self.write_json(
                opencode_path,
                {
                    "$schema": "https://opencode.ai/config.json",
                    "model": "provider/model",
                    "instructions": [".agents/rules/common/security.md"],
                    "mcp": {"stale": {"type": "stdio", "enabled": True, "command": ["old"]}},
                    "lsp": {"clangd": {"command": ["clangd"]}},
                },
            )
            proc = self.run_cli(["--repo", tmp, "sync", "--force"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            mcp_json_path = os.path.join(tmp, ".mcp.json")
            mcp_data = self.read_json(mcp_json_path)
            self.assertEqual(
                set(mcp_data["mcpServers"].keys()),
                {"local-codegraph", "local-serena"},
            )
            self.assertNotIn("local-playwright", mcp_data["mcpServers"])
            self.assertNotIn("local-mcap", mcp_data["mcpServers"])
            codegraph = mcp_data["mcpServers"]["local-codegraph"]
            invocation = launcher_invocation("scripts/agents/mcp-launch.sh", "local-codegraph")
            self.assertEqual(codegraph["command"], invocation[0])
            self.assertEqual(codegraph["args"], invocation[1:])
            opencode_data = self.read_json(opencode_path)
            self.assertEqual(opencode_data["model"], "provider/model")
            self.assertEqual(opencode_data["instructions"], [".agents/rules/common/security.md"])
            self.assertIn("lsp", opencode_data)
            self.assertEqual(set(opencode_data["mcp"].keys()), {"local-codegraph", "local-serena"})
            # Existing type stdio is preserved as the local style.
            self.assertEqual(opencode_data["mcp"]["local-codegraph"]["type"], "stdio")
            self.assertEqual(
                opencode_data["mcp"]["local-codegraph"]["command"],
                launcher_invocation("scripts/agents/mcp-launch.sh", "local-codegraph"),
            )
            self.assertNotIn("stale", opencode_data["mcp"])
            before_mcp = self.read_text(mcp_json_path)
            before_opencode = self.read_text(opencode_path)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(before_mcp, self.read_text(mcp_json_path))
            self.assertEqual(before_opencode, self.read_text(opencode_path))
            self.assertNotIn("wrote .mcp.json", proc.stdout)
            self.assertNotIn("wrote .opencode/opencode.json", proc.stdout)

    def test_sync_creates_opencode_base_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = self.read_json(os.path.join(tmp, ".opencode", "opencode.json"))
            self.assertEqual(data["$schema"], "https://opencode.ai/config.json")
            self.assertEqual(set(data["mcp"]["servers"].keys()), {"local-codegraph", "local-serena"})
            self.assertEqual(data["mcp"]["servers"]["local-codegraph"]["type"], "local")
            self.assertNotIn("local-codegraph", data["mcp"])

    def test_sync_dry_run_and_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "sync", "--dry-run", "--diff"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("--- a/.mcp.json", proc.stdout)
            self.assertIn("+++ b/.mcp.json", proc.stdout)
            self.assertIn('"local-codegraph"', proc.stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".mcp.json")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".opencode", "opencode.json")))

    def test_sync_custom_and_overrides_and_disabled_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            mcp_config_path = os.path.join(tmp, MCP_CONFIG_REL)
            data = self.read_json(mcp_config_path)
            data["servers"]["local-codegraph"] = {
                "enabled": True,
                "command": sys.executable,
                "args": ["-c", "print('cg')"],
                "env": {"FOO": "bar"},
            }
            data["servers"]["local-playwright"] = {"enabled": False}
            data["servers"]["custom"] = {
                "enabled": True,
                "type": "stdio",
                "command": "custom-cmd",
                "args": ["x"],
            }
            data["servers"]["remote"] = {
                "enabled": True,
                "type": "remote",
                "url": "https://example.test/mcp",
            }
            self.write_json(mcp_config_path, data)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            generated = self.read_json(os.path.join(tmp, ".mcp.json"))
            names = set(generated["mcpServers"].keys())
            self.assertEqual(names, {"local-codegraph", "local-serena", "custom", "remote"})
            self.assertNotIn("local-playwright", names)
            self.assertNotIn("local-mcap", names)
            self.assertEqual(generated["mcpServers"]["custom"]["command"], "custom-cmd")
            self.assertEqual(generated["mcpServers"]["custom"]["args"], ["x"])
            self.assertEqual(generated["mcpServers"]["remote"]["url"], "https://example.test/mcp")
            opencode = self.read_json(os.path.join(tmp, ".opencode", "opencode.json"))
            self.assertEqual(opencode["mcp"]["servers"]["remote"]["type"], "remote")
            self.assertEqual(opencode["mcp"]["servers"]["custom"]["command"], ["custom-cmd", "x"])

    def test_check_consistency_drift_disabled_residue_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.run_cli(["--repo", tmp, "sync"])
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["findings"], [])
            # drift in .mcp.json
            mcp_json_path = os.path.join(tmp, ".mcp.json")
            generated = self.read_json(mcp_json_path)
            generated["mcpServers"]["local-codegraph"]["args"] = ["wrong"]
            self.write_json(mcp_json_path, generated)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            data = json.loads(proc.stdout)
            codes = [f["code"] for f in data["findings"]]
            self.assertIn("MCP_DRIFT", codes)
            self.assertTrue(all("severity" in f for f in data["findings"]))
            # disabled residue in opencode
            self.run_cli(["--repo", tmp, "sync"])
            opencode_path = os.path.join(tmp, ".opencode", "opencode.json")
            opencode = self.read_json(opencode_path)
            opencode["mcp"]["servers"]["local-playwright"] = {
                "type": "local",
                "disabled": True,
                "command": ["x"],
            }
            self.write_json(opencode_path, opencode)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("MCP_DISABLED_RESIDUE", codes)

    def test_init_languages_materializes_rule_packs_and_rejects_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--languages", "rust,cpp"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(os.path.join(tmp, "pixi.toml"), "w", encoding="utf-8") as handle:
                handle.write("[environments]\nserena = { features = [\"serena\"] }\n[tasks]\nmcp-serena = \"serena start-mcp-server --context=ide --project-from-cwd\"\n")
            for lang in ("rust", "cpp"):
                installed = os.path.join(tmp, ".agents", "rules", lang, "coding-style.md")
                self.assertTrue(os.path.isfile(installed), installed)
                with open(installed, "rb") as handle:
                    installed_bytes = handle.read()
                with open(os.path.join(ROOT, ".agents", "rules", lang, "coding-style.md"), "rb") as handle:
                    self.assertEqual(installed_bytes, handle.read())
            targets = self.read_json(os.path.join(tmp, ".agents", "targets.json"))
            self.assertIn("rules/rust", targets["packs"])
            self.assertIn("rules/cpp", targets["packs"])
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["findings"], [])
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--languages", "does-not-exist"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unknown language pack", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents")))

    def test_check_local_mcap_missing_provider_and_provider_fix(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp, ["--mcp", "local-mcap"])
            self.run_cli(["--repo", tmp, "sync"])
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("MCP_PROVIDER_MISSING", codes)
            provider = os.path.join(tmp, "scripts", "agents", "mcp-mcap.py")
            with open(provider, "w", encoding="utf-8") as handle:
                handle.write("import sys\nprint('mcap')\n")
            self.run_cli(["--repo", tmp, "sync"])
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # explicit command also satisfies provider requirement
            os.remove(provider)
            mcp_config_path = os.path.join(tmp, MCP_CONFIG_REL)
            data = self.read_json(mcp_config_path)
            data["servers"]["local-mcap"]["command"] = sys.executable
            data["servers"]["local-mcap"]["args"] = ["-c", "print('mcap')"]
            self.write_json(mcp_config_path, data)
            self.run_cli(["--repo", tmp, "sync"])
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_check_launcher_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.run_cli(["--repo", tmp, "sync"])
            rel = effective_launcher("scripts/agents/mcp-launch.sh")
            os.remove(os.path.join(tmp, *rel.split(os.sep)))
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("MCP_LAUNCHER_MISSING", codes)

    def test_check_invalid_config_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            with open(os.path.join(tmp, MCP_CONFIG_REL), "w", encoding="utf-8") as handle:
                handle.write("{invalid")
            proc = self.run_cli(["--repo", tmp, "check"])
            self.assertEqual(proc.returncode, 2)

    def test_sync_guard_forbidden_and_symlink_no_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            targets["forbidden_paths"] = [".mcp.json"]
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".mcp.json")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".opencode", "opencode.json")))
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            os.makedirs(os.path.join(tmp, ".opencode"))
            real = os.path.join(tmp, "real-opencode.json")
            with open(real, "w", encoding="utf-8") as handle:
                handle.write('{"keep": true}\n')
            try:
                os.symlink("../real-opencode.json", os.path.join(tmp, ".opencode", "opencode.json"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not available on this platform")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".mcp.json")))
            self.assertEqual(self.read_text(real), '{"keep": true}\n')

    def test_local_override_not_rendered_and_check_flags_inside_generated(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write_json(
                os.path.join(tmp, ".agents", "mcp.local.json"),
                {"schema": 2, "servers": {"local-codegraph": {"env": {"API_TOKEN": "local-secret-xyz"}}}},
            )
            self.run_cli(["--repo", tmp, "sync"])
            for rel in (".mcp.json", ".opencode/opencode.json"):
                content = self.read_text(os.path.join(tmp, rel))
                self.assertNotIn("local-secret-xyz", content)
                self.assertNotIn("mcp.local.json", content)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # Secret-like env injected into generated file is flagged.
            mcp_json_path = os.path.join(tmp, ".mcp.json")
            data = self.read_json(mcp_json_path)
            data["mcpServers"]["local-codegraph"]["env"] = {"API_TOKEN": "local-secret-xyz"}
            self.write_json(mcp_json_path, data)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("MCP_LOCAL_SECRET_LEAK", codes)

    def test_legacy_status_adopt_check_and_migrate(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            self.write_json(
                os.path.join(tmp, ".agents", "targets.json"),
                {"schema": 3, "kit_version": "0.1.0", "hosts": [{"label": "opencode", "kind": "opencode"}, {"label": "project", "kind": "mcp"}]},
            )
            self.write_json(
                os.path.join(tmp, MCP_CONFIG_REL),
                {"schema": 1, "mcpServers": {"local-codegraph": {"command": sys.executable, "args": ["-c", "print('cg')"]}}},
            )
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["mcp"]["legacy_schema"])
            self.assertTrue(data["mcp"]["migration_needed"])
            proc = self.run_cli(["--repo", tmp, "adopt", "--check"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("schema 1", proc.stdout)
            self.assertIn("mcp", proc.stdout.lower())
            proc = self.run_cli(["--repo", tmp, "adopt", "--write"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            migrated = self.read_json(os.path.join(tmp, MCP_CONFIG_REL))
            self.assertEqual(migrated["schema"], 2)
            self.assertTrue(migrated["servers"]["local-codegraph"]["enabled"])
            self.assertFalse(migrated["servers"]["local-serena"]["enabled"])
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            generated = self.read_json(os.path.join(tmp, ".mcp.json"))
            self.assertEqual(set(generated["mcpServers"].keys()), {"local-codegraph"})
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_pmode_source_target_root_parent_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            src_agents = os.path.join(tmp, "sub", ".agents")
            shell = os.path.join(tmp, "shell")
            os.makedirs(src_agents)
            os.makedirs(os.path.join(shell, ".agents"))
            self.write_json(
                os.path.join(src_agents, "mcp.json"),
                {"schema": 2, "servers": {
                    "local-codegraph": {"enabled": True},
                    "local-playwright": {"enabled": False},
                }},
            )
            self.write_json(
                os.path.join(shell, ".agents", "mcp.json"),
                {"schema": 2, "servers": {"local-playwright": {"enabled": True}}},
            )
            self.write_json(
                os.path.join(shell, ".agents", "targets.json"),
                {"schema": 3, "kit_version": "0.1.0", "hosts": [{"label": "opencode", "kind": "opencode"}, {"label": "project", "kind": "mcp"}]},
            )
            args = [
                "--repo", tmp, "sync",
                "--source", "sub/.agents",
                "--target-root", "shell",
                "--targets", "shell/.agents/targets.json",
            ]
            proc = self.run_cli(args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            generated = self.read_json(os.path.join(shell, ".mcp.json"))
            names = set(generated["mcpServers"].keys())
            self.assertIn("local-codegraph", names)
            self.assertIn("local-playwright", names)
            self.assertIn("local-serena", names)
            self.assertNotIn("local-mcap", names)
            # Project source config must not be written.
            self.assertFalse(os.path.exists(os.path.join(src_agents, "targets.json")))

    def test_mcp_allow_fetch_config_env_and_launcher_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "mcp", "list", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["servers"][0]["allow_fetch"])
            by_name = {entry["name"]: entry for entry in data["servers"]}
            self.assertTrue(by_name["local-codegraph"]["allow_fetch"])
            self.assertTrue(by_name["local-serena"]["allow_fetch"])
            proc = self.run_cli(["--repo", tmp, "doctor", "--json"])
            checks = {c["name"]: c for c in json.loads(proc.stdout)["checks"]}
            self.assertIn("mcp_fetch", checks)
            self.assertIn("allowed", checks["mcp_fetch"]["detail"])

            mcp_path = os.path.join(tmp, MCP_CONFIG_REL)
            original = self.read_json(mcp_path)
            data_cfg = json.loads(json.dumps(original))
            data_cfg["allow_fetch"] = False
            self.write_json(mcp_path, data_cfg)
            proc = self.run_cli(["--repo", tmp, "mcp", "list", "--json"])
            data = json.loads(proc.stdout)
            self.assertFalse(data["servers"][0]["allow_fetch"])
            self.assertFalse(data["allow_fetch"])
            self.assertFalse(data["offline_forced"])
            # Server-level allow_fetch overrides top-level default.
            data_cfg["servers"]["local-codegraph"]["allow_fetch"] = True
            self.write_json(mcp_path, data_cfg)
            proc = self.run_cli(["--repo", tmp, "mcp", "list", "--json"])
            by_name = {entry["name"]: entry for entry in json.loads(proc.stdout)["servers"]}
            self.assertTrue(by_name["local-codegraph"]["allow_fetch"])
            self.assertFalse(by_name["local-serena"]["allow_fetch"])
            # Env offline forces every entry off regardless of config.
            proc = self.run_cli(
                ["--repo", tmp, "mcp", "list", "--json"],
                env_extra={"AGENTS_KIT_MCP_OFFLINE": "1"},
            )
            offline_list = json.loads(proc.stdout)
            self.assertTrue(offline_list["offline_forced"])
            by_name = {entry["name"]: entry for entry in offline_list["servers"]}
            self.assertFalse(by_name["local-codegraph"]["allow_fetch"])
            self.assertFalse(by_name["local-serena"]["allow_fetch"])
            proc = self.run_cli(
                ["--repo", tmp, "doctor", "--json"],
                env_extra={"AGENTS_KIT_MCP_OFFLINE": "1"},
            )
            checks = {c["name"]: c for c in json.loads(proc.stdout)["checks"]}
            self.assertIn("disabled", checks["mcp_fetch"]["detail"])

            if os.name == "nt":
                return
            # Launcher default fetch -> npx --yes; offline env -> npm offline preflight, no npx;
            # config allow_fetch=false -> npx --offline and pixi --as-is.
            fake_bin = os.path.join(tmp, "fake-bin")
            os.makedirs(fake_bin)
            marker = os.path.join(tmp, "launch-marker.txt")
            for name, body in (
                ("node", "#!/bin/sh\nexit 0\n"),
                ("npm", "#!/bin/sh\necho \"npm $*\" >> \"%s\"\nexit ${FAKE_NPM_RC:-1}\n" % marker),
                ("npx", "#!/bin/sh\necho \"npx $*\" >> \"%s\"\nexit 0\n" % marker),
                ("pixi", "#!/bin/sh\necho \"pixi $*\" >> \"%s\"\nexit 0\n" % marker),
            ):
                path = os.path.join(fake_bin, name)
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(body)
                os.chmod(path, 0o755)
            env_path = {"PATH": fake_bin + os.pathsep + os.environ.get("PATH", "")}
            # restore default config (allow_fetch true)
            original["servers"].pop("allow_fetch", None)
            self.write_json(mcp_path, original)
            proc = self.run_launcher(tmp, "local-codegraph", env_extra=env_path)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                self.assertIn("npx --yes @colbymchenry/codegraph@1.6.7 serve --mcp", handle.read())
            os.unlink(marker)
            proc = self.run_launcher(tmp, "local-codegraph", env_extra={"PATH": env_path["PATH"], "AGENTS_KIT_MCP_OFFLINE": "1"})
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertIn("local npm cache", proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                offline_marker = handle.read()
            self.assertNotIn("npx ", offline_marker)
            self.assertIn("npm exec --offline", offline_marker)
            os.unlink(marker)
            data_cfg = json.loads(json.dumps(original))
            data_cfg["allow_fetch"] = False
            self.write_json(mcp_path, data_cfg)
            proc = self.run_launcher(
                tmp,
                "local-codegraph",
                env_extra={"PATH": env_path["PATH"], "FAKE_NPM_RC": "0"},
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("npm exec --offline --yes --package=@colbymchenry/codegraph@1.6.7", text)
            self.assertIn("npx --offline --yes @colbymchenry/codegraph@1.6.7 serve --mcp", text)
            os.unlink(marker)
            proc = self.run_launcher(tmp, "local-serena", env_extra={"PATH": env_path["PATH"]})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                self.assertIn("pixi run --as-is -e serena mcp-serena", handle.read())
            # Runtime local server override beats project config; env force-off beats local.
            local_path = os.path.join(tmp, ".agents", "mcp.local.json")
            self.write_json(
                local_path,
                {"schema": 2, "servers": {"local-codegraph": {"allow_fetch": True}}},
            )
            os.unlink(marker)
            proc = self.run_launcher(tmp, "local-codegraph", env_extra={"PATH": env_path["PATH"]})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                self.assertIn("npx --yes @colbymchenry/codegraph@1.6.7 serve --mcp", handle.read())
            os.unlink(marker)
            proc = self.run_launcher(
                tmp,
                "local-codegraph",
                env_extra={"PATH": env_path["PATH"], "AGENTS_KIT_MCP_OFFLINE": "1"},
            )
            self.assertEqual(proc.returncode, 2, proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                offline_marker = handle.read()
            self.assertNotIn("npx ", offline_marker)
            self.assertIn("npm exec --offline", offline_marker)
            # Local global override beats project server-level true.
            self.write_json(local_path, {"schema": 2, "allow_fetch": False})
            self.write_json(mcp_path, data_cfg)  # currently top-level false; set server true below
            cfg = json.loads(json.dumps(original))
            cfg["servers"]["local-codegraph"]["allow_fetch"] = True
            self.write_json(mcp_path, cfg)
            os.unlink(marker)
            proc = self.run_launcher(
                tmp,
                "local-codegraph",
                env_extra={"PATH": env_path["PATH"], "FAKE_NPM_RC": "0"},
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("npm exec --offline", text)
            self.assertIn("npx --offline --yes @colbymchenry/codegraph@1.6.7 serve --mcp", text)
            os.unlink(local_path)

    def test_launcher_explicit_override_and_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp, ["--mcp", "local-codegraph,local-mcap"])
            mcp_config_path = os.path.join(tmp, MCP_CONFIG_REL)
            data = self.read_json(mcp_config_path)
            data["servers"]["local-codegraph"] = {
                "enabled": True,
                "command": sys.executable,
                "args": ["-c", "import sys; print('launched', sys.argv[1:])"],
            }
            self.write_json(mcp_config_path, data)
            proc = self.run_launcher(tmp, "local-codegraph", "extra")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("launched ['extra']", proc.stdout)
            # provider path
            provider_dir = os.path.join(tmp, "scripts", "agents")
            os.makedirs(provider_dir, exist_ok=True)
            provider = os.path.join(provider_dir, "mcp-mcap.py")
            with open(provider, "w", encoding="utf-8") as handle:
                handle.write("import sys\nprint('provider-ok', sys.argv[1:])\n")
            proc = self.run_launcher(tmp, "local-mcap", "arg")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("provider-ok ['arg']", proc.stdout)
            os.remove(provider)
            proc = self.run_launcher(tmp, "local-mcap")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("provider", proc.stderr.lower())

    def test_help_contains_repo_semantics_en_and_zh(self):
        english = self.run_cli(["--help"])
        self.assertEqual(english.returncode, 0)
        self.assertIn("--repo", english.stdout)
        self.assertIn("AGENTS_KIT_DEV", english.stdout)
        self.assertIn("--source", english.stdout)
        self.assertIn("--target-root", english.stdout)
        self.assertIn("--targets", english.stdout)
        chinese = self.run_cli(["--lang", "zh-CN", "--help"])
        self.assertEqual(chinese.returncode, 0)
        self.assertIn("--repo", chinese.stdout)
        self.assertIn("AGENTS_KIT_DEV", chinese.stdout)
        self.assertIn("--source", chinese.stdout)
        self.assertIn("--target-root", chinese.stdout)
        self.assertIn("--targets", chinese.stdout)
        for args in (
            ["mcp", "--help"],
            ["mcp", "enable", "--help"],
            ["mcp", "disable", "--help"],
            ["mcp", "list", "--help"],
            ["mcp", "status", "--help"],
            ["sync", "--help"],
            ["check", "--help"],
        ):
            proc = self.run_cli(args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("--repo", proc.stdout)
            proc_zh = self.run_cli(["--lang", "zh-CN"] + args)
            self.assertEqual(proc_zh.returncode, 0, proc_zh.stderr)
            self.assertIn("--repo", proc_zh.stdout)


if __name__ == "__main__":
    unittest.main()
