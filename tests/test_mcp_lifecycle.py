# -*- coding: utf-8 -*-
"""Tests for the upstream MCP pin registry schema and lifecycle commands."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.config import ConfigError  # noqa: E402
from agents_kit.mcp.lifecycle import load_pin_registry  # noqa: E402
from tests._support import run_cli as _shared_run_cli  # noqa: E402


def sample_registry():
    return {
        "local-codegraph": {
            "kind": "npm",
            "pkg": "@colbymchenry/codegraph",
            "version": "1.6.2",
            "bin": "codegraph",
            "args": ["serve", "--mcp"],
            "probe_mode": "start",
        },
        "local-playwright": {
            "kind": "npm",
            "pkg": "@playwright/mcp",
            "version": "0.0.82",
            "bin": "playwright-mcp",
            "browser": "chromium",
            "probe_mode": "version",
            "headless": True,
        },
        "local-serena": {
            "kind": "pixi",
            "pixi_env": "serena",
            "task": "mcp-serena",
            "version": "2.1.0",
            "probe": ["serena", "--version"],
            "probe_mode": "version",
        },
    }


class PinRegistrySchemaTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write_registry(self, data):
        path = os.path.join(self.root, "pins.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        return path

    def test_valid_host_shape_and_default_path(self):
        path = self.write_registry(sample_registry())
        loaded_path, data = load_pin_registry(self.root, path)
        self.assertEqual(loaded_path, path)
        self.assertEqual(list(data), ["local-codegraph", "local-playwright", "local-serena"])
        rel = os.path.join(self.root, "scripts", "agents", "mcp-servers.json")
        os.makedirs(os.path.dirname(rel))
        with open(rel, "w", encoding="utf-8") as handle:
            json.dump(sample_registry(), handle)
        default_path, default_data = load_pin_registry(self.root)
        self.assertEqual(default_path, rel)
        self.assertEqual(len(default_data), 3)

    def test_schema_rejects_invalid_entries(self):
        cases = []
        for mutate in (
            lambda d: d.update({"bad": {"kind": "other", "version": "1"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": "latest"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": ""}}),
            lambda d: d.update({"bad": {"kind": "npm", "version": "1", "bin": "x"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "version": "1"}}),
            lambda d: d.update({"bad": {"kind": "pixi", "version": "1", "task": "t"}}),
            lambda d: d.update({"bad": {"kind": "pixi", "version": "1", "pixi_env": "e"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": "1", "args": "a"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": "1", "probe": []}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": "1", "headless": "yes"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": "1", "extra": True}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "-g", "bin": "x", "version": "1"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": "1 .0"}}),
            lambda d: d.update({"bad": {"kind": "npm", "pkg": "x", "bin": "x", "version": "-1"}}),
            lambda d: d.update({"bad": {"kind": "pixi", "pixi_env": "-e", "task": "t", "version": "1"}}),
            lambda d: d.update({"bad": {"kind": "pixi", "pixi_env": "e", "task": "a b", "version": "1"}}),
            lambda d: d.update({"bad name": {"kind": "npm", "pkg": "x", "bin": "x", "version": "1"}}),
        ):
            data = sample_registry()
            mutate(data)
            cases.append(data)
        for data in cases:
            path = self.write_registry(data)
            with self.assertRaises(ConfigError):
                load_pin_registry(self.root, path)
        bad_json = os.path.join(self.root, "bad.json")
        with open(bad_json, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        with self.assertRaises(ConfigError):
            load_pin_registry(self.root, bad_json)
        with self.assertRaises(ConfigError):
            load_pin_registry(self.root, os.path.join(self.root, "missing.json"))


class LifecycleCliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.repo = os.path.join(self.root, "repo")
        self.bin = os.path.join(self.root, "bin")
        self.log = os.path.join(self.root, "calls.log")
        os.makedirs(self.repo)
        os.makedirs(self.bin)
        with open(os.path.join(self.repo, "pixi.toml"), "w", encoding="utf-8") as handle:
            handle.write("[environments]\nserena = { features = [\"serena\"] }\n")
        self.pins = os.path.join(self.repo, "scripts", "agents", "mcp-servers.json")
        os.makedirs(os.path.dirname(self.pins))
        with open(self.pins, "w", encoding="utf-8") as handle:
            json.dump(sample_registry(), handle)

    def tearDown(self):
        self._tmp.cleanup()

    def run_cli(self, args, env_extra=None):
        return _shared_run_cli(args, env_extra=env_extra, cwd=self.repo)

    def write_tool(self, name, code):
        path = os.path.join(self.bin, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("#!%s\n%s" % (sys.executable, code))
        os.chmod(path, 0o755)
        return path

    def install_fakes(self, with_npm=True, with_pixi=True):
        if with_npm:
            bin_template = "#!__PY__\nimport json, os, sys\nlog = __LOG__\nwith open(log, 'a', encoding='utf-8') as h:\n    h.write(json.dumps({'bin': '__NAME__', 'argv': sys.argv[1:]}) + '\\n')\nif sys.argv[1:2] == ['init']:\n    os.makedirs('.codegraph', exist_ok=True)\n"
            pw_template = "#!__PY__\nimport json, os, sys\nlog = __LOG__\nwith open(log, 'a', encoding='utf-8') as h:\n    h.write(json.dumps({'tool': 'playwright', 'argv': sys.argv[1:], 'env': dict(os.environ)}) + '\\n')\nif sys.argv[1:2] == ['install']:\n    base = os.environ.get('PLAYWRIGHT_BROWSERS_PATH') or os.path.join(os.path.expanduser('~'), '.cache', 'ms-playwright')\n    os.makedirs(os.path.join(base, 'chromium-123'), exist_ok=True)\n"
            bin_src = bin_template.replace("__PY__", sys.executable).replace("__LOG__", repr(self.log))
            pw_src = pw_template.replace("__PY__", sys.executable).replace("__LOG__", repr(self.log))
            npm_script = "import json, os, sys\nlog = __LOG__\nwith open(log, 'a', encoding='utf-8') as h:\n    h.write(json.dumps({'argv': sys.argv[1:], 'env': dict(os.environ)}) + '\\n')\nBIN_SRC = __BIN_SRC__\nPW_SRC = __PW_SRC__\nif sys.argv[1] == 'install':\n    prefix = sys.argv[sys.argv.index('--prefix') + 1]\n    spec = sys.argv[-1]\n    pkg, ver = spec.rsplit('@', 1)\n    b = os.path.join(prefix, 'node_modules', '.bin')\n    os.makedirs(b, exist_ok=True)\n    name = 'codegraph' if 'codegraph' in pkg else ('playwright-mcp' if 'playwright' in pkg else pkg.split('/')[-1])\n    p = os.path.join(b, name)\n    src = BIN_SRC.replace('__NAME__', name)\n    with open(p, 'w', encoding='utf-8') as bh:\n        bh.write(src)\n    os.chmod(p, 0o755)\n    if name == 'playwright-mcp':\n        pw = os.path.join(b, 'playwright')\n        with open(pw, 'w', encoding='utf-8') as bh:\n            bh.write(PW_SRC)\n        os.chmod(pw, 0o755)\n"
            npm_script = npm_script.replace("__LOG__", repr(self.log))
            npm_script = npm_script.replace("__BIN_SRC__", repr(bin_src))
            npm_script = npm_script.replace("__PW_SRC__", repr(pw_src))
            self.write_tool("npm", npm_script)
        if with_pixi:
            pixi_script = "import json, os, sys\nlog = __LOG__\nwith open(log, 'a', encoding='utf-8') as h:\n    h.write(json.dumps({'tool': 'pixi', 'argv': sys.argv[1:], 'env': dict(os.environ)}) + '\\n')\nargs = sys.argv[1:]\nif args and args[0] == 'install':\n    env = args[args.index('-e') + 1]\n    manifest = args[args.index('--manifest-path') + 1]\n    d = os.path.join(os.path.dirname(os.path.abspath(manifest)), '.pixi', 'envs', env, 'bin')\n    os.makedirs(d, exist_ok=True)\nelif args and args[0] == 'run':\n    print('serena 2.1.0')\n"
            pixi_script = pixi_script.replace("__LOG__", repr(self.log))
            self.write_tool("pixi", pixi_script)

    def test_pins_verbatim_and_missing(self):
        proc = self.run_cli(["--repo", self.repo, "mcp", "pins"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(self.pins, encoding="utf-8") as handle:
            self.assertEqual(proc.stdout, handle.read())
        proc = self.run_cli(["--repo", self.repo, "mcp", "pins", "--pins", "missing.json"])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("missing", proc.stderr.lower())

    def test_setup_and_sync_idempotent_force_clean_env_and_skip(self):
        self.install_fakes()
        browsers = os.path.join(self.root, "browsers")
        env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", ""),
               "OPENAI_API_KEY": "secret-canary",
               "AWS_SECRET_ACCESS_KEY": "secret-canary-2",
               "PLAYWRIGHT_BROWSERS_PATH": browsers}
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("3/3 ready", proc.stdout)
        with open(os.path.join(self.repo, ".cache", "agents-kit", "mcp", "install-state.json"), encoding="utf-8") as handle:
            state = json.load(handle)
        self.assertEqual(state["servers"]["local-codegraph"]["version"], "1.6.2")
        with open(self.log, encoding="utf-8") as handle:
            calls = [json.loads(line) for line in handle.read().splitlines()]
        npm_calls = [c for c in calls if "argv" in c and c["argv"] and c["argv"][0] == "install" and "--prefix" in c["argv"]]
        self.assertTrue(npm_calls)
        allowed_env = {
            "PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE",
            "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
            "PIXI_HOME", "PIXI_BIN", "PLAYWRIGHT_BROWSERS_PATH",
            "TEMP", "TMP", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT",
        }
        for call in npm_calls:
            self.assertIn("--prefix", call["argv"])
            self.assertIn("--", call["argv"])
            self.assertNotIn("-g", call["argv"])
            self.assertNotIn("--global", call["argv"])
            self.assertIn(os.path.join(self.repo, ".cache", "agents-kit", "mcp", "npm"), call["argv"])
            self.assertNotIn("OPENAI_API_KEY", call["env"])
            self.assertNotIn("AWS_SECRET_ACCESS_KEY", call["env"])
            self.assertLessEqual(set(call["env"]), allowed_env)
        pixi_calls = [c for c in calls if c.get("tool") == "pixi"]
        self.assertTrue(pixi_calls)
        for call in pixi_calls:
            self.assertNotIn("OPENAI_API_KEY", call["env"])
            self.assertLessEqual(set(call["env"]), allowed_env)
        pw_calls = [c for c in calls if c.get("tool") == "playwright"]
        self.assertTrue(pw_calls)
        for call in pw_calls:
            self.assertEqual(call["argv"], ["install", "chromium"])
            self.assertNotIn("OPENAI_API_KEY", call["env"])
            self.assertEqual(call["env"].get("PLAYWRIGHT_BROWSERS_PATH"), browsers)
        proc = self.run_cli(["--repo", self.repo, "mcp", "sync"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("0 installed/updated, 3 present", proc.stdout)
        count_before = len([c for c in calls if c.get("argv") and c["argv"][0] == "install" and "--prefix" in c["argv"]])
        with open(self.log, encoding="utf-8") as handle:
            calls_after = [json.loads(line) for line in handle.read().splitlines()]
        self.assertEqual(
            len([c for c in calls_after if c.get("argv") and c["argv"][0] == "install" and "--prefix" in c["argv"]]),
            count_before,
        )
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup", "--force"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        with open(self.log, encoding="utf-8") as handle:
            calls_force = [json.loads(line) for line in handle.read().splitlines()]
        self.assertGreater(
            len([c for c in calls_force if c.get("argv") and c["argv"][0] == "install" and "--prefix" in c["argv"]]),
            count_before,
        )
        # browser presence created via fake Playwright browser install isn't needed
        # for this fixture (no browser entries) except local-playwright spec has one;
        # the fake keeps it absent -> setup fails for browser; see dedicated below.

    def test_setup_requires_toolchain_skip_and_invalid_registry(self):
        self.install_fakes(with_npm=False, with_pixi=False)
        env = {"PATH": self.bin, "HOME": os.path.join(self.root, "empty-home")}
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup"], env_extra=env)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("unavailable", proc.stdout)
        bad = dict(sample_registry())
        bad["broken"] = {"kind": "npm", "version": "1.0.0"}
        with open(self.pins, "w", encoding="utf-8") as handle:
            json.dump(bad, handle)
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup"], env_extra=env)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("broken.pkg", proc.stderr)

    def test_index_init_then_index_and_skip(self):
        self.install_fakes()
        # Remove local-playwright browser requirement from this fixture.
        registry = sample_registry()
        registry.pop("local-playwright")
        with open(self.pins, "w", encoding="utf-8") as handle:
            json.dump(registry, handle)
        env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "")}
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_cli(["--repo", self.repo, "mcp", "index"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        with open(self.log, encoding="utf-8") as handle:
            calls = [json.loads(line) for line in handle.read().splitlines()]
        bin_calls = [c["argv"] for c in calls if c.get("bin") == "codegraph"]
        self.assertEqual(bin_calls, [["init"], ["index"]])
        proc = self.run_cli(["--repo", self.repo, "mcp", "index"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        with open(self.log, encoding="utf-8") as handle:
            calls = [json.loads(line) for line in handle.read().splitlines()]
        self.assertEqual([c["argv"] for c in calls if c.get("bin") == "codegraph"], [["init"], ["index"], ["index"]])
        # Remove the local bin and PATH so index is a visible SKIP (3).
        os.unlink(os.path.join(self.repo, ".cache", "agents-kit", "mcp", "npm", "node_modules", ".bin", "codegraph"))
        env_nobin = {"PATH": os.path.dirname(sys.executable)}
        proc = self.run_cli(["--repo", self.repo, "mcp", "index"], env_extra=env_nobin)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)

    def test_setup_mixed_skip_exit_3_and_install_state_path(self):
        self.install_fakes(with_npm=True, with_pixi=False)
        registry = sample_registry()
        registry.pop("local-playwright")
        with open(self.pins, "w", encoding="utf-8") as handle:
            json.dump(registry, handle)
        env = {"PATH": self.bin + os.pathsep + os.path.dirname(sys.executable),
               "HOME": os.path.join(self.root, "empty-home")}
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup"], env_extra=env)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("local-codegraph [installed]", proc.stdout)
        self.assertIn("local-serena [unavailable]", proc.stdout)
        self.assertIn("0 failed, 1 unavailable", proc.stdout)
        state_path = os.path.join(self.repo, ".cache", "agents-kit", "mcp", "install-state.json")
        self.assertTrue(os.path.isfile(state_path))
        with open(state_path, encoding="utf-8") as handle:
            state = json.load(handle)
        self.assertEqual(state.get("schema"), 1)
        self.assertEqual(set(state["servers"]), {"local-codegraph"})
        # Corrupt state falls back to empty and re-provisions cleanly.
        with open(state_path, "w", encoding="utf-8") as handle:
            handle.write("{broken")
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup"], env_extra=env)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        with open(state_path, encoding="utf-8") as handle:
            state = json.load(handle)
        self.assertEqual(state["schema"], 1)
        self.assertIn("local-codegraph", state["servers"])

    def test_read_only_commands_never_provision_or_touch_toolchains(self):
        self.install_fakes()
        env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "")}
        for args in (
            ["--repo", self.repo, "mcp", "pins"],
            ["--repo", self.repo, "mcp", "list"],
            ["--repo", self.repo, "mcp", "status"],
        ):
            proc = self.run_cli(args, env_extra=env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_cli(["--repo", self.repo, "mcp", "index"], env_extra=env)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertFalse(os.path.exists(self.log), "read-only/index commands must not run npm/pixi")

    def test_status_includes_pin_registry_and_canonical_state(self):
        self.install_fakes()
        env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", ""),
               "HOME": os.path.join(self.root, "home")}
        os.makedirs(os.path.join(self.repo, ".agents"), exist_ok=True)
        with open(os.path.join(self.repo, ".agents", "mcp.json"), "w", encoding="utf-8") as handle:
            json.dump({"schema": 2, "servers": {
                "local-codegraph": {"enabled": True},
                "local-serena": {"enabled": True},
            }}, handle)
        proc = self.run_cli(["--repo", self.repo, "mcp", "status", "--json"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        pins = data["pins"]
        self.assertEqual(pins["registry"], "scripts/agents/mcp-servers.json")
        self.assertEqual(len(pins["servers"]), 3)
        names = [item["name"] for item in pins["servers"]]
        self.assertEqual(names, ["local-codegraph", "local-playwright", "local-serena"])
        self.assertEqual(pins["canonical"]["enabled"], ["local-codegraph", "local-serena"])
        self.assertIn("toolchain", pins)
        # After setup the npm/pixi pin state becomes ready.
        proc = self.run_cli(["--repo", self.repo, "mcp", "setup"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_cli(["--repo", self.repo, "mcp", "status", "--json"], env_extra=env)
        data = json.loads(proc.stdout)
        statuses = {item["name"]: item["status"] for item in data["pins"]["servers"]}
        self.assertEqual(statuses["local-codegraph"], "ready")
        self.assertEqual(statuses["local-serena"], "ready")
        proc = self.run_cli(["--repo", self.repo, "mcp", "status"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("[mcp] registry: scripts/agents/mcp-servers.json (3 server(s))", proc.stdout)
        self.assertIn("[mcp] toolchain:", proc.stdout)
        self.assertIn("canonical .agents/mcp.json: 2 server(s)", proc.stdout)
        # Explicit missing registry fails closed; absence of default registry omits pins.
        proc = self.run_cli(["--repo", self.repo, "mcp", "status", "--json", "--pins", "missing.json"], env_extra=env)
        self.assertEqual(proc.returncode, 2)
        other = os.path.join(self.root, "other")
        os.makedirs(os.path.join(other, ".agents"), exist_ok=True)
        with open(os.path.join(other, ".agents", "mcp.json"), "w", encoding="utf-8") as handle:
            json.dump({"schema": 2, "servers": {}}, handle)
        proc = self.run_cli(["--repo", other, "mcp", "status", "--json"], env_extra=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("pins", json.loads(proc.stdout))

    def test_help_and_error_contract(self):
        for args in (
            ["mcp", "--help"],
            ["mcp", "pins", "--help"],
            ["mcp", "setup", "--help"],
            ["mcp", "sync", "--help"],
            ["mcp", "index", "--help"],
        ):
            proc = self.run_cli(args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("--repo", proc.stdout)
            zh = self.run_cli(["--lang", "zh-CN"] + args)
            self.assertEqual(zh.returncode, 0, zh.stderr)
            self.assertIn("--repo", zh.stdout)
        for args in (["mcp", "setup", "--help"], ["mcp", "sync", "--help"]):
            proc = self.run_cli(args)
            self.assertIn("--force", proc.stdout)
            self.assertIn("--pins", proc.stdout)
        proc = self.run_cli(["mcp", "pins", "--help"])
        self.assertIn("--pins", proc.stdout)
        proc = self.run_cli(["mcp"])
        self.assertEqual(proc.returncode, 2)
        for word in ("pins", "setup", "sync", "index"):
            self.assertIn(word, proc.stderr)
        zh = self.run_cli(["--lang", "zh-CN", "mcp"])
        self.assertEqual(zh.returncode, 2)
        self.assertIn("pins", zh.stderr)


if __name__ == "__main__":
    unittest.main()
