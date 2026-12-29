# -*- coding: utf-8 -*-
"""Contract tests for the standalone read-only MCP usage report."""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "agents", "mcp-usage-report.py")
TEMPLATE = os.path.join(ROOT, "templates", "mcp-usage-report.py.tmpl")
PROVENANCE = os.path.join(ROOT, "tests", "fixtures", "opencode_schema_provenance.md")


def _load_report_module():
    spec = importlib.util.spec_from_file_location("mcp_usage_report_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _iso(delta_seconds=0):
    now = dt.datetime.now(tz=dt.timezone.utc) + dt.timedelta(seconds=delta_seconds)
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def _ms(delta_seconds=0):
    return int((time.time() + delta_seconds) * 1000)


class McpUsageReportTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.pop("AGENTS_KIT_DEV", None)
        env.pop("AGENTS_KIT_BIN", None)
        env.pop("AGENTS_KIT_FORBID_DEV", None)
        for key in ("OPENCODE_DB", "XDG_DATA_HOME", "AGENTS_KIT_LANG"):
            env.pop(key, None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def run_report(self, args, env_extra=None):
        env = dict(os.environ)
        for key in ("OPENCODE_DB", "XDG_DATA_HOME", "AGENTS_KIT_LANG"):
            env.pop(key, None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, SCRIPT] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def write(self, tmp, rel, content):
        path = os.path.join(tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def init_repo(self, tmp, memory=None):
        args = ["--repo", tmp, "init"]
        if memory:
            args += ["--memory", memory]
        proc = self.run_cli(args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.write(
            tmp,
            "pixi.toml",
            "[environments]\nserena = { features = [\"serena\"] }\n[tasks]\nmcp-serena = \"serena start-mcp-server\"\n",
        )
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def create_v2_db(self, path, repo_dir):
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE project (id TEXT PRIMARY KEY, worktree TEXT)")
        conn.execute("CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, directory TEXT)")
        conn.execute(
            "CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)"
        )
        conn.execute(
            "CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)"
        )
        conn.execute("INSERT INTO project VALUES ('p1', ?)", (repo_dir,))
        conn.execute("INSERT INTO session_v2 VALUES ('s1', 'p1', ?)", (repo_dir,))
        now_ms = _ms(-3600)
        rows = [
            (
                "m1",
                "s1",
                0,
                "tool",
                "c1",
                now_ms,
                now_ms,
                json.dumps({"name": "local-codegraph_codegraph_explore", "state": {"status": "completed"}, "prompt": "SECRET_PROMPT_CANARY"}),
            ),
            (
                "m1",
                "s1",
                1,
                "tool",
                "c2",
                now_ms + 1000,
                now_ms + 1000,
                json.dumps({"name": "local-serena_serena_repl", "state": {"status": "error"}, "args": {"token": "SECRET_ARG_CANARY"}}),
            ),
            (
                "m1",
                "s1",
                2,
                "tool",
                "c3",
                now_ms + 2000,
                now_ms + 2000,
                json.dumps({"name": "local-codegraph_codegraph_explore", "state": {"status": "streaming"}}),
            ),
            (
                "m1",
                "s1",
                3,
                "tool",
                "c4",
                now_ms + 3000,
                now_ms + 3000,
                json.dumps(
                    {
                        "name": "execute",
                        "state": {
                            "status": "completed",
                            "metadata": {"toolCalls": [{"tool": "local-codegraph_codegraph_explore", "status": "completed"}]},
                        },
                    }
                ),
            ),
        ]
        conn.executemany("INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)", rows)
        # Inline duplicate c1 (must dedupe) and unique inline c5.
        conn.execute(
            "INSERT INTO session_message VALUES (?,?,?,?,?,?,?)",
            (
                "m2",
                "s1",
                "assistant",
                0,
                now_ms + 4000,
                now_ms + 4000,
                json.dumps(
                    {
                        "content": [
                            {"type": "tool", "tool": "local-codegraph_codegraph_explore", "callID": "c1", "state": {"status": "completed"}},
                            {"type": "tool", "tool": "local-codegraph_codegraph_explore", "callID": "c5", "state": {"status": "error"}},
                        ]
                    }
                ),
            ),
        )
        conn.commit()
        conn.close()

    def create_legacy_db(self, path, repo_dir):
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE session (id TEXT PRIMARY KEY, directory TEXT)")
        conn.execute("CREATE TABLE part (id TEXT PRIMARY KEY, message_id TEXT, session_id TEXT, time_created INTEGER, data TEXT)")
        conn.execute("INSERT INTO session VALUES ('s1', ?)", (repo_dir,))
        conn.execute(
            "INSERT INTO part VALUES ('p1', 'm1', 's1', ?, ?)",
            (_ms(-1800), json.dumps({"type": "tool", "name": "local-codegraph_codegraph_explore", "state": {"status": "completed"}, "callID": "lc1"})),
        )
        conn.commit()
        conn.close()

    def test_template_parity_provenance_and_import_safety(self):
        self.assertTrue(os.path.isfile(PROVENANCE))
        with open(PROVENANCE, encoding="utf-8") as handle:
            provenance = handle.read()
        self.assertIn("session_part", provenance)
        self.assertIn("type", provenance)
        self.assertIn("call_id", provenance)
        with open(SCRIPT, "rb") as handle:
            script_bytes = handle.read()
        with open(TEMPLATE, "rb") as handle:
            self.assertEqual(script_bytes, handle.read())
        module = _load_report_module()
        self.assertIn("sqlite-snapshot", module.USAGE_SOURCES)
        self.assertEqual(module.normalize_path_for_scope("C:\\Repo\\Sub\\", "windows"), "c:/repo/sub")
        self.assertEqual(module.normalize_path_for_scope("/Repo/Sub/", "posix"), "/Repo/Sub")
        parsed = module._parse_iso8601_utc("2026-12-28T12:00:00Z")
        self.assertEqual(module._format_iso(parsed), "2026-12-28T12:00:00Z")
        parsed = module._parse_iso8601_utc("2026-12-28T13:00:00+01:00")
        self.assertEqual(module._format_iso(parsed), "2026-12-28T12:00:00Z")

    def test_v2_usage_report_schema_privacy_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            db_path = os.path.join(tmp, "opencode.db")
            self.create_v2_db(db_path, repo)
            now = _iso(10)
            proc = self.run_report(
                ["--repo", repo, "--db", db_path, "--since", "7d", "--now", now, "--json"]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["schema"], 1)
            self.assertTrue(data["ok"])
            self.assertEqual(data["errors"], [])
            self.assertEqual([s["name"] for s in data["servers"]], ["local-codegraph", "local-serena"])
            codegraph = data["servers"][0]
            serena = data["servers"][1]
            # c1 (session_part), c3 streaming, c4 nested, c5 inline = 4 calls; failures = c5 only
            self.assertEqual(codegraph["calls"], 4)
            self.assertEqual(codegraph["failures"], 1)
            self.assertEqual(serena["calls"], 1)
            self.assertEqual(serena["failures"], 1)
            self.assertEqual(data["unused"], [])
            codes = [w["code"] for w in data["warnings"]]
            self.assertIn("INCOMPLETE_TOOL_CALL", codes)
            self.assertEqual([t["name"] for t in codegraph["tools"]], ["codegraph_explore"])
            self.assertNotIn("SECRET_PROMPT_CANARY", proc.stdout)
            self.assertNotIn("SECRET_ARG_CANARY", proc.stdout)
            self.assertNotIn("s1", json.dumps(data))  # no full session IDs emitted
            # --server filter
            proc = self.run_report(
                ["--repo", repo, "--db", db_path, "--since", "7d", "--now", now, "--json", "--server", "local-serena"]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            filtered = json.loads(proc.stdout)
            self.assertEqual([s["name"] for s in filtered["servers"]], ["local-serena"])
            # human localization
            proc = self.run_report(
                ["--repo", repo, "--db", db_path, "--since", "7d", "--now", now, "--lang", "zh-CN"]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("MCP 使用报告", proc.stdout)

    def test_legacy_shape_and_unknown_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            legacy = os.path.join(tmp, "legacy.db")
            self.create_legacy_db(legacy, repo)
            proc = self.run_report(["--repo", repo, "--db", legacy, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["servers"][0]["calls"], 1)
            unknown = os.path.join(tmp, "unknown.db")
            conn = sqlite3.connect(unknown)
            conn.execute("CREATE TABLE mystery (id INTEGER PRIMARY KEY, payload TEXT)")
            conn.commit()
            conn.close()
            proc = self.run_report(["--repo", repo, "--db", unknown, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 2)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertEqual(data["errors"][0]["code"], "SCHEMA_UNSUPPORTED")
            self.assertNotIn("unused", data)

    def test_stamp_staleness_missing_and_source_unsupported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            db_path = os.path.join(tmp, "opencode.db")
            self.create_v2_db(db_path, repo)
            proc = self.run_report(["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json", "--source", "nope"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "USAGE_SOURCE_UNSUPPORTED")
            # Edit config without sync -> stale.
            mcp_path = os.path.join(repo, ".agents", "mcp.json")
            with open(mcp_path, encoding="utf-8") as handle:
                data = json.load(handle)
            data["servers"]["local-codegraph"]["enabled"] = False
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
            proc = self.run_report(["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "CONFIG_STALE")
            os.unlink(os.path.join(repo, ".cache", "agents-kit", "mcp-sync.json"))
            proc = self.run_report(["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "CONFIG_MISSING")

    def test_snapshot_modes_quiesced_guard_and_host_immutability(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            db_path = os.path.join(tmp, "opencode.db")
            self.create_v2_db(db_path, repo)
            # Cleanly closed WAL database: force WAL cleanup by opening and closing checkpoint.
            conn = sqlite3.connect(db_path)
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.close()
            def _hash(path):
                with open(path, "rb") as handle:
                    return hashlib.sha256(handle.read()).hexdigest()

            before = {}
            for suffix in ("", "-wal", "-shm", "-journal"):
                p = db_path + suffix
                if os.path.exists(p):
                    before[suffix] = _hash(p)
            proc = self.run_report(["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            for suffix in before:
                p = db_path + suffix
                if os.path.exists(p):
                    self.assertEqual(_hash(p), before[suffix])
            # Active WAL must fail closed without --quiesce-confirm.
            conn = sqlite3.connect(db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE IF NOT EXISTS extra (id INTEGER)")
            conn.execute("INSERT INTO extra VALUES (1)")
            conn.commit()
            self.assertTrue(os.path.isfile(db_path + "-wal") and os.path.getsize(db_path + "-wal") > 0)
            before_wal = {}
            for suffix in ("", "-wal", "-shm", "-journal"):
                p = db_path + suffix
                if os.path.exists(p):
                    before_wal[suffix] = _hash(p)
            proc = self.run_report(
                ["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json", "--snapshot-mode", "quiesced-copy"]
            )
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "SNAPSHOT_SOURCE_ACTIVE_WAL")
            for suffix in before_wal:
                p = db_path + suffix
                if os.path.exists(p):
                    self.assertEqual(_hash(p), before_wal[suffix])
            conn.close()

    def test_per_row_cap_and_disk_usage_seam(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            db_path = os.path.join(tmp, "opencode.db")
            self.create_v2_db(db_path, repo)
            proc = self.run_report(
                [
                    "--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json",
                    "--max-value-bytes", "120",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn("ROW_TOO_LARGE", [w["code"] for w in data["warnings"]])
            module = _load_report_module()
            old = module.disk_usage
            try:
                module.disk_usage = lambda _path: type("Usage", (), {"free": 0})()
                with self.assertRaises(module.ReportError) as ctx:
                    module._preflight_space(tmp, db_path, module.DEFAULT_MAX_DB_BYTES)
                self.assertEqual(ctx.exception.code, "INSUFFICIENT_DISK_SPACE")
            finally:
                module.disk_usage = old

    def test_default_discovery_never_spawns_opencode_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            data_home = os.path.join(tmp, "xdg")
            db_dir = os.path.join(data_home, "opencode")
            os.makedirs(db_dir)
            db_path = os.path.join(db_dir, "opencode.db")
            self.create_v2_db(db_path, repo)
            shim_dir = os.path.join(tmp, "bin")
            os.makedirs(shim_dir)
            marker = os.path.join(tmp, "spawned")
            shim = os.path.join(shim_dir, "opencode")
            with open(shim, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\ntouch '%s'\necho '%s'\n" % (marker, db_path))
            os.chmod(shim, 0o755)
            env = {"XDG_DATA_HOME": data_home, "PATH": shim_dir + os.pathsep + os.environ.get("PATH", "")}
            proc = self.run_report(["--repo", repo, "--since", "7d", "--now", _iso(10), "--json"], env_extra=env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse(os.path.exists(marker))
            # directory as --db rejected
            proc = self.run_report(["--repo", repo, "--db", tmp, "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "DB_INVALID")
            # :memory: fails closed
            proc = self.run_report(["--repo", repo, "--json"], env_extra={"OPENCODE_DB": ":memory:"})
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "DB_UNSUPPORTED")

    def test_sync_materialization_tamper_restore_and_zero_enabled_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            cache = os.path.join(repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
            self.assertTrue(os.path.isfile(cache))
            with open(TEMPLATE, "rb") as handle:
                template_bytes = handle.read()
            with open(cache, "rb") as handle:
                self.assertEqual(handle.read(), template_bytes)
            # Tamper cache; sync restores it byte-identically and check remains clean.
            with open(cache, "wb") as handle:
                handle.write(b"# tampered\n")
            proc = self.run_cli(["--repo", repo, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", repo, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(cache, "rb") as handle:
                self.assertEqual(handle.read(), template_bytes)
            # Zero enabled servers removes cached report; re-enable + sync restores it.
            mcp_path = os.path.join(repo, ".agents", "mcp.json")
            with open(mcp_path, encoding="utf-8") as handle:
                data = json.load(handle)
            for item in data["servers"].values():
                item["enabled"] = False
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
            proc = self.run_cli(["--repo", repo, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(os.path.exists(cache))
            data["servers"]["local-codegraph"]["enabled"] = True
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
            proc = self.run_cli(["--repo", repo, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(cache, "rb") as handle:
                self.assertEqual(handle.read(), template_bytes)

    def test_derived_memory_classification_and_golden_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo, memory="sqlite-fts5")
            db_path = os.path.join(tmp, "opencode.db")
            self.create_v2_db(db_path, repo)
            proc = self.run_report(["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            names = [s["name"] for s in data["servers"]]
            self.assertIn("local-memory-sqlite-fts5", names)
            memory = [s for s in data["servers"] if s["name"] == "local-memory-sqlite-fts5"][0]
            self.assertTrue(memory["derived"])
            self.assertFalse(memory["unused"])
            self.assertEqual(data["unused"], [])
            self.assertIn("since", data["scope"])
            self.assertIn("now", data["scope"])
            self.assertEqual(data["warnings"], sorted(data["warnings"], key=lambda w: (w["code"], w["message"])))
            self.assertEqual(data["errors"], [])


    def test_partial_schema_malformed_rows_and_project_directory_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            # Partial session_part schema must fail closed without unused.
            partial = os.path.join(tmp, "partial.db")
            conn = sqlite3.connect(partial)
            conn.execute("CREATE TABLE session_part (type TEXT, data TEXT)")
            conn.commit()
            conn.close()
            proc = self.run_report(["--repo", repo, "--db", partial, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["errors"][0]["code"], "SCHEMA_UNSUPPORTED")
            self.assertNotIn("unused", data)
            # Malformed JSON rows are skipped with ROW_MALFORMED while valid rows count.
            db_path = os.path.join(tmp, "malformed.db")
            conn = sqlite3.connect(db_path)
            conn.execute("CREATE TABLE project (id TEXT PRIMARY KEY, worktree TEXT)")
            conn.execute("CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, directory TEXT)")
            conn.execute("CREATE TABLE project_directory (project_id TEXT, directory TEXT, type TEXT, strategy TEXT, time_created INTEGER)")
            conn.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)")
            conn.execute("CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)")
            conn.execute("INSERT INTO project VALUES ('p1', '')")
            conn.execute("INSERT INTO session_v2 VALUES ('s1', 'p1', '')")
            conn.execute("INSERT INTO project_directory VALUES ('p1', ?, 'project', 'fixed', 1)", (repo,))
            now_ms = _ms(-600)
            conn.execute("INSERT INTO session_part VALUES ('m','s1',0,'tool','c1',?,?,?)", (now_ms, now_ms, json.dumps({"name": "local-codegraph_codegraph_explore", "state": {"status": "completed"}})))
            conn.execute("INSERT INTO session_part VALUES ('m','s1',1,'tool','c2',?,?,?)", (now_ms, now_ms, "{not-json"))
            conn.commit()
            conn.close()
            proc = self.run_report(["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            codegraph = [s for s in data["servers"] if s["name"] == "local-codegraph"][0]
            self.assertEqual(codegraph["calls"], 1)
            self.assertIn("ROW_MALFORMED", [w["code"] for w in data["warnings"]])

    def test_nested_parent_failure_and_legacy_state_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            self.init_repo(repo)
            db_path = os.path.join(tmp, "nested.db")
            conn = sqlite3.connect(db_path)
            conn.execute("CREATE TABLE project (id TEXT PRIMARY KEY, worktree TEXT)")
            conn.execute("CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, directory TEXT)")
            conn.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)")
            conn.execute("CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)")
            conn.execute("INSERT INTO project VALUES ('p1', ?)", (repo,))
            conn.execute("INSERT INTO session_v2 VALUES ('s1', 'p1', ?)", (repo,))
            now_ms = _ms(-600)
            data = {
                "name": "execute",
                "state": {
                    "status": "error",
                    "metadata": {"toolCalls": [{"tool": "local-codegraph_codegraph_explore", "status": "completed"}]},
                },
            }
            conn.execute("INSERT INTO session_part VALUES ('m','s1',0,'tool','c1',?,?,?)", (now_ms, now_ms, json.dumps(data)))
            conn.commit()
            conn.close()
            proc = self.run_report(["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            codegraph = [s for s in data["servers"] if s["name"] == "local-codegraph"][0]
            self.assertEqual(codegraph["calls"], 1)
            self.assertEqual(codegraph["failures"], 1)
            # Legacy state.time timestamp is honored.
            legacy = os.path.join(tmp, "legacy-time.db")
            conn = sqlite3.connect(legacy)
            conn.execute("CREATE TABLE session (id TEXT PRIMARY KEY, directory TEXT)")
            conn.execute("CREATE TABLE part (id TEXT PRIMARY KEY, message_id TEXT, session_id TEXT, time_created INTEGER, data TEXT)")
            conn.execute("INSERT INTO session VALUES ('s1', ?)", (repo,))
            conn.execute(
                "INSERT INTO part VALUES ('p1', 'm1', 's1', NULL, ?)",
                (json.dumps({"type": "tool", "name": "local-serena_serena_repl", "state": {"status": "completed", "time": _ms(-600)}}),),
            )
            conn.commit()
            conn.close()
            proc = self.run_report(["--repo", repo, "--db", legacy, "--since", "7d", "--now", _iso(10), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            serena = [s for s in data["servers"] if s["name"] == "local-serena"][0]
            self.assertEqual(serena["calls"], 1)

    def test_stale_snapshot_sweep_and_server_warning_filter(self):
        module = _load_report_module()
        stale = tempfile.mkdtemp(prefix=module.TEMP_PREFIX)
        try:
            old = time.time() - 48 * 3600
            os.utime(stale, (old, old))
            module._sweep_stale_temp()
            self.assertFalse(os.path.exists(stale))
        finally:
            if os.path.exists(stale):
                os.rmdir(stale)
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            proc = self.run_cli(["--repo", repo, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            # No pixi.toml: local-serena is ineligible and emits a per-server warning.
            proc = self.run_cli(["--repo", repo, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            db_path = os.path.join(tmp, "opencode.db")
            self.create_v2_db(db_path, repo)
            proc = self.run_report(
                ["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json", "--server", "local-codegraph"]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertNotIn("MCP_PIXI_MANIFEST_MISSING", [w["code"] for w in data["warnings"]])
            proc = self.run_report(
                ["--repo", repo, "--db", db_path, "--since", "7d", "--now", _iso(10), "--json", "--server", "local-serena"]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn("MCP_PIXI_MANIFEST_MISSING", [w["code"] for w in data["warnings"]])


if __name__ == "__main__":
    unittest.main()
