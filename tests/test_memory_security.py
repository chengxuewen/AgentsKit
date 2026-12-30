# -*- coding: utf-8 -*-
"""Deterministic security sentinel tests for memory MCP configuration."""

from __future__ import annotations

import json
import os
import socket
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit.memory import memory_descriptor, memory_mcp_entry, parse_memory_config  # noqa: E402


class MemorySecurityTest(unittest.TestCase):
    def test_basic_memory_env_forces_quiet_read_only_local_only(self):
        spec = parse_memory_config("basic-memory", present=True)
        entry = memory_mcp_entry(spec)
        env = entry["env"]
        expected = {
            "BASIC_MEMORY_READ_ONLY": "true",
            "BASIC_MEMORY_INDEX_CHANGES": "false",
            "BASIC_MEMORY_AUTO_UPDATE": "false",
            "BASIC_MEMORY_NO_PROMOS": "1",
            "BASIC_MEMORY_CLOUD_PROMO_OPT_OUT": "true",
            "BASIC_MEMORY_FORCE_LOCAL": "true",
            "BASIC_MEMORY_EXPLICIT_ROUTING": "true",
            "FASTMCP_CHECK_FOR_UPDATES": "off",
        }
        for key, value in expected.items():
            self.assertEqual(env[key], value, key)
        # FORCE_LOCAL must be accompanied by EXPLICIT_ROUTING.
        self.assertEqual(
            (env["BASIC_MEMORY_FORCE_LOCAL"], env["BASIC_MEMORY_EXPLICIT_ROUTING"]),
            ("true", "true"),
        )
        lowered = {key.upper() for key in env}
        for forbidden in (
            "BASIC_MEMORY_CLOUD_API_KEY",
            "BASIC_MEMORY_API_KEY",
            "BASIC_MEMORY_FORCE_CLOUD",
            "BASIC_MEMORY_CLOUD_MODE",
            "BASIC_MEMORY_UMAMI_HOST",
            "BASIC_MEMORY_UMAMI_SITE_ID",
            "BASIC_MEMORY_LOG_LEVEL",
        ):
            self.assertNotIn(forbidden, lowered)

    def test_forced_local_cannot_be_disabled_by_config_or_env_and_no_socket(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = os.path.join(tmp, "state")
            os.makedirs(config_dir)
            # Cloud-mode config + forged credentials must not alter generated forced-local env.
            with open(os.path.join(config_dir, "config.json"), "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "projects": {"main": {"path": tmp, "mode": "cloud"}},
                        "cloud_host": "127.0.0.1",
                        "cloud_api_key": "forged-secret-canary",
                    },
                    handle,
                )
            spec = parse_memory_config(
                {
                    "backend": "basic-memory",
                    "workspace": ".cache/agents-kit/memory/basic-memory",
                },
                present=True,
            )
            with mock.patch.dict(
                os.environ,
                {
                    "BASIC_MEMORY_FORCE_LOCAL": "false",
                    "BASIC_MEMORY_EXPLICIT_ROUTING": "false",
                    "BASIC_MEMORY_READ_ONLY": "false",
                    "BASIC_MEMORY_CLOUD_API_KEY": "forged-secret-canary",
                },
                clear=False,
            ), mock.patch.object(socket, "socket", side_effect=AssertionError("unexpected network socket")):
                entry = memory_mcp_entry(spec)
                data = memory_descriptor(spec)
            self.assertEqual(entry["env"]["BASIC_MEMORY_FORCE_LOCAL"], "true")
            self.assertEqual(entry["env"]["BASIC_MEMORY_EXPLICIT_ROUTING"], "true")
            self.assertEqual(entry["env"]["BASIC_MEMORY_READ_ONLY"], "true")
            self.assertNotIn("BASIC_MEMORY_CLOUD_API_KEY", entry["env"])
            self.assertTrue(data["supported"])
            self.assertEqual(
                entry["env"]["BASIC_MEMORY_CONFIG_DIR"],
                ".cache/agents-kit/memory/basic-memory/state",
            )
            self.assertEqual(
                entry["env"]["BASIC_MEMORY_HOME"],
                ".cache/agents-kit/memory/basic-memory/notes",
            )

    def test_non_basic_backends_fail_closed_and_command_override_keeps_env(self):
        for backend in ("reme", "sqlite-fts5"):
            spec = parse_memory_config(backend, present=True)
            d = memory_descriptor(spec)
            self.assertFalse(d["supported"])
            self.assertEqual(d["tier"], "unsupported")
            self.assertIn("basic-memory", d["reason"])
        spec = parse_memory_config(
            {
                "backend": "basic-memory",
                "command": ["bash", "scripts/launch-memory.sh", "local-memory-basic-memory"],
            },
            present=True,
        )
        entry = memory_mcp_entry(spec)
        self.assertEqual(entry["command"], "bash")
        self.assertEqual(entry["args"], ["scripts/launch-memory.sh", "local-memory-basic-memory"])
        self.assertEqual(entry["env"]["BASIC_MEMORY_FORCE_LOCAL"], "true")
        self.assertEqual(entry["env"]["BASIC_MEMORY_READ_ONLY"], "true")


if __name__ == "__main__":
    unittest.main()
