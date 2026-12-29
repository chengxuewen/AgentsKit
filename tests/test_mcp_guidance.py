# -*- coding: utf-8 -*-
"""SDD/contract tests for deterministic MCP guidance router and marker lifecycle."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.mcp.eligibility import annotate_eligibility  # noqa: E402
from agents_kit.render_docs import (  # noqa: E402
    MCP_MARKER,
    render_mcp_section,
    render_minimal_root_doc,
)


class McpGuidanceTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.pop("AGENTS_KIT_DEV", None)
        env.pop("AGENTS_KIT_BIN", None)
        env.pop("AGENTS_KIT_FORBID_DEV", None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def read(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def write(self, tmp, rel, content):
        path = os.path.join(tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def write_pixi(self, tmp, env_name="serena", task_name="mcp-serena"):
        self.write(
            tmp,
            "pixi.toml",
            "[environments]\n%s = { features = [\"%s\"] }\n[tasks]\n%s = \"serena start-mcp-server\"\n"
            % (env_name, env_name, task_name),
        )

    def test_router_renders_known_servers_conditional_serena_and_budget(self):
        entries = [
            {"name": "local-codegraph", "enabled": True, "eligible": True, "source": "default"},
            {"name": "local-playwright", "enabled": True, "eligible": True, "source": "project"},
            {"name": "local-serena", "enabled": True, "eligible": True, "source": "default"},
            {"name": "local-mcap", "enabled": True, "eligible": True, "source": "project"},
        ]
        en = render_mcp_section(entries, "en")
        zh = render_mcp_section(entries, "zh-CN")
        self.assertIn("local-codegraph_codegraph_explore", en)
        self.assertIn('tools["local-codegraph"].codegraph_explore', en)
        self.assertIn("serena_repl", en)
        self.assertIn("classic symbol tools", en)
        self.assertIn('tools["local-serena"].serena_repl', en)
        self.assertIn("Playwright MCP", en)
        self.assertIn("MediaServo", en)
        self.assertIn("Serena classic symbol tools", zh)
        for text in (en, zh):
            self.assertLessEqual(len(text.encode("utf-8")), 1500)
            self.assertLessEqual(len(text.splitlines()), 20)
        # no enabled/eligible entries -> exactly empty
        self.assertEqual(render_mcp_section([], "en"), "")
        # unsafe custom names are omitted from router
        unsafe = render_mcp_section(
            [{"name": "bad\n<!-- BEGIN:agents-mcp -->", "enabled": True, "eligible": True, "source": "custom"}],
            "en",
        )
        self.assertNotIn("BEGIN:agents-mcp", unsafe)
        self.assertEqual(unsafe, "")

    def test_pixi_eligibility_and_host_availability_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            resolved = [
                {
                    "name": "local-serena",
                    "enabled": True,
                    "builtin": True,
                    "kind": "pixi",
                    "pixi_env": "serena",
                    "task": "mcp-serena",
                    "error": None,
                    "type": "stdio",
                    "command": ["pixi", "run", "-e", "serena", "mcp-serena"],
                    "available": False,
                }
            ]
            out = annotate_eligibility(resolved, tmp, "scripts/agents/mcp-launch.sh")
            self.assertFalse(out[0]["eligible"])
            self.assertEqual(out[0]["eligibility_reason"], "MCP_PIXI_MANIFEST_MISSING")
            self.write_pixi(tmp, task_name="other-task")
            out = annotate_eligibility(resolved, tmp, "scripts/agents/mcp-launch.sh")
            self.assertEqual(out[0]["eligibility_reason"], "MCP_PIXI_TASK_MISSING")
            self.write_pixi(tmp)
            self.write(tmp, "scripts/agents/mcp-launch.sh", "#!/bin/sh\n")
            out = annotate_eligibility(resolved, tmp, "scripts/agents/mcp-launch.sh")
            self.assertTrue(out[0]["eligible"])

    def test_pixi_manifest_accepts_subtable_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            resolved = [
                {
                    "name": "local-serena",
                    "enabled": True,
                    "builtin": True,
                    "kind": "pixi",
                    "pixi_env": "serena",
                    "task": "mcp-serena",
                    "error": None,
                    "type": "stdio",
                    "command": ["pixi", "run", "-e", "serena", "mcp-serena"],
                    "available": False,
                }
            ]
            self.write(
                tmp,
                "pixi.toml",
                "[environments.serena]\nfeatures = [\"serena\"]\n[tasks.mcp-serena]\ncmd = \"serena start-mcp-server\"\n",
            )
            self.write(tmp, "scripts/agents/mcp-launch.sh", "#!/bin/sh\n")
            out = annotate_eligibility(resolved, tmp, "scripts/agents/mcp-launch.sh")
            self.assertTrue(out[0]["eligible"], out)

    def test_init_without_pixi_omits_serena_and_warns_then_manifest_enables(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            hub = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertIn("<!-- BEGIN:agents-mcp -->", hub)
            self.assertNotIn("`local-serena`:", hub)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            codes = [f["code"] for f in data["findings"]]
            self.assertIn("MCP_PIXI_MANIFEST_MISSING", codes)
            # Adding the deterministic manifest/env/task makes serena eligible.
            self.write_pixi(tmp)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            hub = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertIn("`local-serena`:", hub)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["findings"], [])

    def test_minimal_renderer_empty_memory_and_mcp_shared_by_init_and_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--with-root-docs", "--mcp", "none"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            content = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertNotIn("{{", content)
            self.assertIn("<!-- BEGIN:agents-skills -->", content)
            self.assertIn("<!-- BEGIN:agents-memory -->\n<!-- END:agents-memory -->", content)
            self.assertIn("<!-- BEGIN:agents-mcp -->\n<!-- END:agents-mcp -->", content)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            hub_after = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertEqual(content, hub_after)
            proc = self.run_cli(["--repo", tmp, "sync", "--dry-run", "--diff"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(proc.stdout.strip(), "")

    def test_markerless_existing_doc_gains_only_agents_mcp_when_mcp_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.write(tmp, "AGENTS.md", "# Custom Hub\n\nKeep this narrative.\n")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            text = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertIn("Keep this narrative.", text)
            self.assertIn("<!-- BEGIN:agents-mcp -->", text)
            self.assertNotIn("<!-- BEGIN:agents-skills -->", text)
            self.assertNotIn("<!-- BEGIN:agents-memory -->", text)
            self.assertIn("local-codegraph", text)

    def test_malformed_markers_fail_closed_zero_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.write(tmp, "AGENTS.md", "# Hub\n<!-- BEGIN:agents-skills -->\nunclosed\n")
            agents_before = self.read(os.path.join(tmp, "AGENTS.md"))
            mcp_before = self.read(os.path.join(tmp, ".mcp.json")) if os.path.isfile(os.path.join(tmp, ".mcp.json")) else None
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertEqual(self.read(os.path.join(tmp, "AGENTS.md")), agents_before)
            if mcp_before is not None:
                self.assertEqual(self.read(os.path.join(tmp, ".mcp.json")), mcp_before)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("DRIFT_MARKER_UNCLOSED", codes)

    def test_invalid_mcp_config_sanitized_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            secret = "SECRET_CANARY_9f3a"
            mcp_path = os.path.join(tmp, ".agents", "mcp.json")
            data = json.loads(self.read(mcp_path))
            data["servers"]["bad"] = {
                "enabled": True,
                "type": "badtype\x1b[31m" + secret,
                "command": "x",
            }
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
            before_hub = self.read(os.path.join(tmp, "AGENTS.md"))
            before_gen = self.read(os.path.join(tmp, ".mcp.json"))
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertNotIn(secret, proc.stdout + proc.stderr)
            self.assertNotIn("\x1b[", proc.stdout + proc.stderr)
            self.assertEqual(self.read(os.path.join(tmp, "AGENTS.md")), before_hub)
            self.assertEqual(self.read(os.path.join(tmp, ".mcp.json")), before_gen)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertNotIn(secret, proc.stdout + proc.stderr)
            self.assertNotIn("\x1b[", proc.stdout + proc.stderr)

    def test_unsafe_name_warning_is_sanitized_and_present_in_sync_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            mcp_path = os.path.join(tmp, ".agents", "mcp.json")
            data = json.loads(self.read(mcp_path))
            raw_name = "bad\n<!-- BEGIN:agents-mcp -->"
            data["servers"][raw_name] = {
                "enabled": True,
                "type": "stdio",
                "command": "python3",
                "args": ["-c", "print('ok')"],
            }
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("BEGIN:agents-mcp", proc.stdout + proc.stderr)
            self.assertIn("MCP_UNSAFE_SERVER_NAME", proc.stderr)
            hub = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertNotIn(raw_name, hub)
            # region-structure is preserved
            self.assertEqual(hub.count("<!-- BEGIN:agents-mcp -->"), 1)
            self.assertEqual(hub.count("<!-- END:agents-mcp -->"), 1)


if __name__ == "__main__":
    unittest.main()
