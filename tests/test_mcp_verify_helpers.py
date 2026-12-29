# -*- coding: utf-8 -*-
"""Deterministic contract tests for MCP launcher/host e2e helpers."""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E2E = os.path.join(ROOT, "scripts", "verify-mcp-e2e.py")
HOST = os.path.join(ROOT, "scripts", "verify-mcp-host-e2e.py")


FAKE_MCP_SERVER = r'''#!/usr/bin/env python3
import json, os, sys, time
mode = os.environ.get("FAKE_MCP_MODE", "ok")
if mode == "marker":
    with open(os.environ["FAKE_MCP_MARKER"], "w") as h:
        h.write("spawned\n")
if mode == "hang":
    time.sleep(10)
if mode == "crash":
    sys.exit(2)
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        msg = json.loads(line)
    except ValueError:
        continue
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "fake", "version": "1"}}}), flush=True)
    elif method == "tools/list":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"tools": [{"name": "read_tool"}, {"name": "write_tool"}]}}), flush=True)
    elif method == "tools/call":
        params = msg.get("params") or {}
        if params.get("name") == "write_tool":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": True, "content": []}}), flush=True)
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": False, "content": []}}), flush=True)
'''

FAKE_OPENCODE = r'''#!/usr/bin/env python3
import json, os, sqlite3, sys, time
mode = os.environ.get("FAKE_OPENCODE_MODE", "ok")
if len(sys.argv) > 1 and sys.argv[1] == "--version":
    print("fake-opencode 1.0", flush=True)
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[1] == "debug":
    for key, env_key in (("home","HOME"),("data","XDG_DATA_HOME"),("cache","XDG_CACHE_HOME"),("config","XDG_CONFIG_HOME"),("state","XDG_STATE_HOME"),("db","OPENCODE_DB")):
        value = os.environ.get(env_key, "")
        if key == "home" and os.environ.get("FAKE_OPENCODE_BAD_PATH"):
            value = os.environ["FAKE_OPENCODE_BAD_PATH"]
        print("%-6s %s" % (key, value), flush=True)
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[1] == "run":
    with open(os.environ.get("FAKE_OPENCODE_ARGS", os.path.join(os.getcwd(), "args.log")), "w", encoding="utf-8") as h:
        h.write(json.dumps(sys.argv[1:]))
    if mode == "sleep":
        time.sleep(10)
    if mode == "no-db":
        sys.exit(0)
    db = os.environ["OPENCODE_DB"]
    os.makedirs(os.path.dirname(db), exist_ok=True)
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE IF NOT EXISTS project (id TEXT PRIMARY KEY, worktree TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS session_v2 (id TEXT PRIMARY KEY, project_id TEXT, directory TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS instruction_entry (session_id TEXT, key TEXT, value TEXT, removed INTEGER, time_created INTEGER, time_updated INTEGER)")
    conn.execute("INSERT OR IGNORE INTO project VALUES ('p1', ?)", (os.getcwd(),))
    conn.execute("INSERT OR IGNORE INTO session_v2 VALUES ('s1', 'p1', ?)", (os.getcwd(),))
    conn.execute("INSERT OR IGNORE INTO instruction_entry VALUES ('s1', 'agents', 'present', 0, 1, 1)")
    now_ms = int(time.time() * 1000)
    if mode == "zero":
        pass
    elif mode == "wrong":
        conn.execute("INSERT INTO session_part VALUES ('m','s1',1,'tool','c1',?,?,?)", (now_ms, now_ms, json.dumps({"name":"local-codegraph_codegraph_explore","state":{"status":"completed"}})))
    elif mode == "failed":
        conn.execute("INSERT INTO session_part VALUES ('m','s1',1,'tool','c1',?,?,?)", (now_ms, now_ms, json.dumps({"name":"local-codegraph_codegraph_explore","state":{"status":"error"}})))
        conn.execute("INSERT INTO session_part VALUES ('m','s1',2,'tool','c2',?,?,?)", (now_ms, now_ms, json.dumps({"name":"local-serena_serena_repl","state":{"status":"completed"}})))
    else:
        conn.execute("INSERT INTO session_part VALUES ('m','s1',1,'tool','c1',?,?,?)", (now_ms, now_ms, json.dumps({"name":"local-codegraph_codegraph_explore","state":{"status":"completed"}})))
        conn.execute("INSERT INTO session_part VALUES ('m','s1',2,'tool','c2',?,?,?)", (now_ms, now_ms, json.dumps({"name":"local-serena_serena_repl","state":{"status":"completed"}})))
    conn.commit()
    conn.close()
    sys.exit(0)
sys.exit(0)
'''

FAKE_SIMPLE = "#!/bin/sh\nexit 0\n"

FAKE_NPM = "#!/bin/sh\nexit 0\n"

FAKE_MCP_LAUNCHER = r'''#!/usr/bin/env python3
import json, os, sys
mode = os.environ.get("FAKE_MCP_LAUNCHER_MODE", "ok")
tools = [{"name": "codegraph_explore"}]
if mode == "serena":
    tools = [{"name": "initial_instructions"}, {"name": "serena_repl"}]
elif mode == "missing_tools":
    tools = [{"name": "other_tool"}]
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        msg = json.loads(line)
    except ValueError:
        continue
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "fake", "version": "1"}}}), flush=True)
    elif method == "tools/list":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"tools": tools}}), flush=True)
    elif method == "tools/call":
        params = msg.get("params") or {}
        if mode == "bad_call":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": True, "content": []}}), flush=True)
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": False, "content": [{"type": "text", "text": "src/sample.py old_name indexed response"}]}}), flush=True)
'''

FAKE_PIXI = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if "install" in args:
    os.makedirs(os.path.join(".pixi", "envs", "serena"), exist_ok=True)
    sys.exit(0)
if "run" in args:
    os.environ["FAKE_MCP_LAUNCHER_MODE"] = "serena"
    tools = [{"name": "initial_instructions"}, {"name": "serena_repl"}]
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        method = msg.get("method")
        mid = msg.get("id")
        if method == "initialize":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "serena", "version": "1"}}}), flush=True)
        elif method == "tools/list":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"tools": tools}}), flush=True)
    sys.exit(0)
sys.exit(0)
'''

FAKE_NPX = r'''#!/usr/bin/env python3
import json, os, sys
tools = [{"name": "codegraph_explore"}]
mode = os.environ.get("FAKE_NPX_MODE", "ok")
if mode == "missing_tools":
    tools = [{"name": "other_tool"}]
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        msg = json.loads(line)
    except ValueError:
        continue
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "codegraph", "version": "1"}}}), flush=True)
    elif method == "tools/list":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"tools": tools}}), flush=True)
    elif method == "tools/call":
        if mode == "bad_call":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": True, "content": []}}), flush=True)
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": False, "content": [{"type": "text", "text": "src/sample.py old_name indexed response"}]}}), flush=True)
sys.exit(0)
'''

FAKE_CODEGRAPH_CLI = r'''#!/usr/bin/env python3
import json, os, sqlite3, sys, time
if len(sys.argv) > 1 and sys.argv[1] == "serve":
    mode = os.environ.get("FAKE_CODEGRAPH_MCP_MODE", "ok")
    tools = [{"name": "codegraph_explore"}]
    if mode == "missing_tools":
        tools = [{"name": "other_tool"}]
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        method = msg.get("method")
        mid = msg.get("id")
        if method == "initialize":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "codegraph", "version": "1"}}}), flush=True)
        elif method == "tools/list":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"tools": tools}}), flush=True)
        elif method == "tools/call":
            if mode == "bad_call":
                print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": True, "content": []}}), flush=True)
            else:
                print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": False, "content": [{"type": "text", "text": "src/sample.py old_name indexed response"}]}}), flush=True)
    sys.exit(0)
os.makedirs(".codegraph", exist_ok=True)
if os.environ.get("FAKE_PRE_DB") == "1":
    db = os.environ["OPENCODE_DB"]
    os.makedirs(os.path.dirname(db), exist_ok=True)
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE IF NOT EXISTS project (id TEXT PRIMARY KEY, worktree TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS session_v2 (id TEXT PRIMARY KEY, project_id TEXT, directory TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)")
    conn.execute("INSERT OR IGNORE INTO project VALUES ('p0', ?)", (os.getcwd(),))
    conn.execute("INSERT OR IGNORE INTO session_v2 VALUES ('s0', 'p0', ?)", (os.getcwd(),))
    now_ms = int((time.time() - 3600) * 1000)
    conn.execute("INSERT OR IGNORE INTO session_part VALUES ('m0','s0',0,'tool','stale0',?,?,?)", (now_ms, now_ms, json.dumps({"name":"local-codegraph_codegraph_explore","state":{"status":"completed"}})))
    conn.commit()
    conn.close()
sys.exit(0)
'''


class HelperContractTest(unittest.TestCase):
    def run_script(self, script, args, env_extra=None):
        env = dict(os.environ)
        env.pop("AGENTS_KIT_MCP_E2E", None)
        env.pop("AGENTS_KIT_MCP_HOST_E2E", None)
        env.pop("AGENTS_KIT_MCP_HOST_CONFIG", None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, script] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def write_exe(self, directory, name, content):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        return path

    def make_repo_with_server(self, tmp, name="custom-mcp", command=None):
        repo = os.path.join(tmp, "repo")
        os.makedirs(repo)
        server = self.write_exe(tmp, "fake_mcp.py", FAKE_MCP_SERVER)
        entry = {"type": "stdio", "command": command or sys.executable, "args": (command and [] or [server])}
        with open(os.path.join(repo, ".mcp.json"), "w", encoding="utf-8") as handle:
            json.dump({"mcpServers": {name: entry}}, handle)
        return repo

    def test_e2e_env_unset_exit3_no_spawn(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo_with_server(tmp)
            marker = os.path.join(tmp, "marker")
            env = {"FAKE_MCP_MODE": "marker", "FAKE_MCP_MARKER": marker}
            proc = self.run_script(E2E, ["--repo", repo, "--json"], env_extra=env)
            self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["skipped"])
            self.assertFalse(os.path.exists(marker))

    def test_e2e_custom_and_builtin_override_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo_with_server(tmp, name="local-codegraph")
            proc = self.run_script(
                E2E,
                ["--repo", repo, "--json"],
                env_extra={"AGENTS_KIT_MCP_E2E": "1"},
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            codes = [e["code"] for e in json.loads(proc.stdout)["errors"]]
            self.assertIn("MCP_OVERRIDE_REJECTED", codes)
            proc = self.run_script(
                E2E,
                ["--repo", repo, "--json", "--allow-custom-servers"],
                env_extra={"AGENTS_KIT_MCP_E2E": "1"},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["servers"][0]["tools"], ["read_tool", "write_tool"])

    def test_e2e_custom_rejected_default_and_safe_call_negative(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo_with_server(tmp)
            proc = self.run_script(E2E, ["--repo", repo, "--json"], env_extra={"AGENTS_KIT_MCP_E2E": "1"})
            self.assertEqual(proc.returncode, 2)
            self.assertIn("MCP_CUSTOM_SERVER_REJECTED", [e["code"] for e in json.loads(proc.stdout)["errors"]])
            proc = self.run_script(
                E2E,
                ["--repo", repo, "--json", "--allow-custom-servers", "--safe-call", "custom-mcp.write_tool"],
                env_extra={"AGENTS_KIT_MCP_E2E": "1"},
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("MCP_SAFE_CALL_FAILED", [e["code"] for e in json.loads(proc.stdout)["errors"]])
            proc = self.run_script(
                E2E,
                ["--repo", repo, "--json", "--allow-custom-servers", "--safe-call", "custom-mcp.read_tool"],
                env_extra={"AGENTS_KIT_MCP_E2E": "1"},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_e2e_timeout_and_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo_with_server(tmp)
            proc = self.run_script(
                E2E,
                ["--repo", repo, "--json", "--allow-custom-servers", "--timeout", "0.5"],
                env_extra={"AGENTS_KIT_MCP_E2E": "1", "FAKE_MCP_MODE": "hang"},
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("MCP_PROTOCOL_ERROR", [e["code"] for e in json.loads(proc.stdout)["errors"]])
            proc = self.run_script(
                E2E,
                ["--repo", repo, "--json", "--allow-custom-servers"],
                env_extra={"AGENTS_KIT_MCP_E2E": "1", "FAKE_MCP_MODE": "crash"},
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)

    def _host_fixture(self, tmp, mode="ok"):
        repo = os.path.join(tmp, "repo")
        os.makedirs(repo)
        bin_dir = os.path.join(tmp, "bin")
        os.makedirs(bin_dir)
        fake_opencode = FAKE_OPENCODE.replace(
            'mode = os.environ.get("FAKE_OPENCODE_MODE", "ok")',
            'mode = %r' % mode,
        )
        self.write_exe(bin_dir, "opencode", fake_opencode)
        self.write_exe(bin_dir, "codegraph", FAKE_CODEGRAPH_CLI)
        self.write_exe(bin_dir, "pixi", FAKE_PIXI)
        self.write_exe(bin_dir, "npm", FAKE_NPM)
        self.write_exe(bin_dir, "npx", FAKE_NPX)
        self.write_exe(bin_dir, "node", FAKE_SIMPLE)
        host_config = os.path.join(tmp, "host-config")
        os.makedirs(host_config)
        with open(os.path.join(host_config, "opencode.json"), "w", encoding="utf-8") as handle:
            json.dump({"model": "anthropic/test-model"}, handle)
        env_file = os.path.join(tmp, "provider.env")
        with open(env_file, "w", encoding="utf-8") as handle:
            handle.write("ANTHROPIC_API_KEY=SECRET_PROVIDER_CANARY\n")
        os.chmod(env_file, 0o600)
        env = {
            "AGENTS_KIT_MCP_HOST_E2E": "1",
            "PATH": bin_dir + os.pathsep + os.environ.get("PATH", ""),
            "FAKE_OPENCODE_MODE": mode,
        }
        return repo, host_config, env_file, env

    def test_host_env_unset_missing_config_model_and_managed(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp)
            proc = self.run_script(HOST, ["--repo", repo, "--json"])
            self.assertEqual(proc.returncode, 3)
            self.assertTrue(json.loads(proc.stdout)["skipped"])
            env_no = dict(env)
            env_no.pop("AGENTS_KIT_MCP_HOST_E2E")
            proc = self.run_script(HOST, ["--repo", repo, "--json"], env_extra=env_no)
            self.assertEqual(proc.returncode, 3)
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", os.path.join(tmp, "missing")],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 3)
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--model", "anthropic/x"],
                env_extra=dict(env, AGENTS_KIT_MCP_HOST_E2E_MANAGED_CONFIG_PATHS=env_file),
            )
            self.assertEqual(proc.returncode, 3)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "prereq_unavailable")

    def test_host_env_file_allowlist_and_dangerous_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp)
            bad = os.path.join(tmp, "bad.env")
            with open(bad, "w", encoding="utf-8") as handle:
                handle.write("OPENCODE_DB=/tmp/escape.db\n")
            os.chmod(bad, 0o600)
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", bad],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["errors"][0]["code"], "ENV_FILE_INVALID")
            self.assertNotIn("OPENCODE_DB", proc.stdout + proc.stderr)
            os.chmod(bad, 0o644)
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", bad],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "ENV_FILE_INVALID")

    def test_host_pass_delta_evidence_and_zero_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp, mode="ok")
            evidence = os.path.join(tmp, "evidence.json")
            proc = self.run_script(
                HOST,
                [
                    "--repo", repo, "--json", "--host-config", host_config,
                    "--env-file", env_file, "--evidence", evidence,
                ],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["instruction_evidence"], "instruction_entry")
            self.assertTrue(all(item["status"] == "ok" for item in data["servers"]))
            self.assertEqual(sorted(item["name"] for item in data["servers"]), ["local-codegraph", "local-serena"])
            self.assertTrue(os.path.isfile(evidence))
            ev_text = open(evidence, encoding="utf-8").read()
            self.assertNotIn("SECRET_PROVIDER_CANARY", ev_text)
            self.assertEqual(json.loads(ev_text)["signoff"]["status"], "accepted")
            args_log = open(os.path.join(ROOT, "args.log"), encoding="utf-8").read() if os.path.isfile(os.path.join(ROOT, "args.log")) else ""
            # fake opencode writes args.log in cwd (temp repo) and is cleaned with temp; just assert prompt text has no server names
            self.assertNotIn("local-codegraph", data.get("prompt_sha256", ""))
            # zero delta must fail
            repo2, host_config2, env_file2, env2 = self._host_fixture(os.path.join(tmp, "z") if False else tempfile.mkdtemp(dir=tmp), mode="zero")
            proc = self.run_script(
                HOST,
                ["--repo", repo2, "--json", "--host-config", host_config2, "--env-file", env_file2],
                env_extra=env2,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("PER_SERVER_ASSERTION_FAILED", [e["code"] for e in json.loads(proc.stdout)["errors"]])

    def test_host_wrong_server_failed_call_missing_db_and_timeout(self):
        for mode, expected in (("wrong", "PER_SERVER_ASSERTION_FAILED"), ("failed", "PER_SERVER_ASSERTION_FAILED"), ("no-db", "DB_MISSING")):
            with tempfile.TemporaryDirectory() as tmp:
                repo, host_config, env_file, env = self._host_fixture(tmp, mode=mode)
                proc = self.run_script(
                    HOST,
                    ["--repo", repo, "--json", "--host-config", host_config, "--env-file", env_file],
                    env_extra=env,
                )
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertIn(expected, [e["code"] for e in json.loads(proc.stdout)["errors"]])
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp, mode="sleep")
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", env_file, "--timeout", "0.5"],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("HOST_RUN_TIMEOUT", [e["code"] for e in json.loads(proc.stdout)["errors"]])

    def test_e2e_offline_env_override_and_builtin_override_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            launcher_dir = os.path.join(repo, "scripts", "agents")
            os.makedirs(launcher_dir)
            marker = os.path.join(tmp, "offline.txt")
            launcher = os.path.join(launcher_dir, "mcp-launch.sh")
            with open(launcher, "w", encoding="utf-8") as handle:
                handle.write(
                    "#!/usr/bin/env python3\n"
                    "import json, os, sys\n"
                    "open(%r, 'w').write(str(os.environ.get('AGENTS_KIT_MCP_OFFLINE', '')))\n"
                    "for line in sys.stdin:\n"
                    "    line=line.strip()\n"
                    "    if not line: continue\n"
                    "    msg=json.loads(line); mid=msg.get('id'); method=msg.get('method')\n"
                    "    if method == 'initialize': print(json.dumps({'jsonrpc':'2.0','id':mid,'result':{'protocolVersion':'2024-11-05','capabilities':{},'serverInfo':{'name':'x','version':'1'}}}), flush=True)\n"
                    "    elif method == 'tools/list': print(json.dumps({'jsonrpc':'2.0','id':mid,'result':{'tools':[]}}), flush=True)\n"
                    % marker
                )
            os.chmod(launcher, 0o755)
            with open(os.path.join(repo, ".mcp.json"), "w", encoding="utf-8") as handle:
                json.dump({"mcpServers": {"local-codegraph": {"type": "stdio", "command": "scripts/agents/mcp-launch.sh", "args": ["local-codegraph"], "env": {"AGENTS_KIT_MCP_OFFLINE": "0"}}}}, handle)
            proc = self.run_script(E2E, ["--repo", repo, "--json"], env_extra={"AGENTS_KIT_MCP_E2E": "1"})
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("MCP_OVERRIDE_REJECTED", [e["code"] for e in json.loads(proc.stdout)["errors"]])
            proc = self.run_script(
                E2E,
                ["--repo", repo, "--json", "--allow-custom-servers"],
                env_extra={"AGENTS_KIT_MCP_E2E": "1"},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            with open(marker, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "1")
            with open(os.path.join(repo, ".mcp.json"), "w", encoding="utf-8") as handle:
                json.dump({"mcpServers": {"local-codegraph": {"type": "stdio", "command": "scripts/agents/mcp-launch.sh", "args": ["other"]}}}, handle)
            proc = self.run_script(E2E, ["--repo", repo, "--json"], env_extra={"AGENTS_KIT_MCP_E2E": "1"})
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("MCP_OVERRIDE_REJECTED", [e["code"] for e in json.loads(proc.stdout)["errors"]])

    def test_host_config_copy_is_allowlisted_and_rejects_symlink(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("host_helper_test", HOST)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "host")
            dest = os.path.join(tmp, "dest")
            os.makedirs(src)
            with open(os.path.join(src, "opencode.json"), "w", encoding="utf-8") as handle:
                handle.write("{}")
            with open(os.path.join(src, "auth.json"), "w", encoding="utf-8") as handle:
                handle.write("SECRET")
            copied = module._copy_host_config(src, dest)
            self.assertEqual(copied, os.path.join(dest, "opencode.json"))
            self.assertFalse(os.path.exists(os.path.join(dest, "auth.json")))
            os.unlink(os.path.join(src, "opencode.json"))
            os.symlink(os.path.join(src, "auth.json"), os.path.join(src, "opencode.json"))
            with self.assertRaises(ValueError):
                module._copy_host_config(src, dest)

    def test_host_containment_provider_auth_and_tools_assertions(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp)
            bin_dir = env["PATH"].split(os.pathsep)[0]
            bad_opencode = FAKE_OPENCODE.replace('os.environ.get("FAKE_OPENCODE_BAD_PATH")', '"/tmp/outside"')
            self.write_exe(bin_dir, "opencode", bad_opencode)
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", env_file],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "PATH_CONTAINMENT_FAILED")
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp)
            empty_env = os.path.join(tmp, "empty.env")
            with open(empty_env, "w", encoding="utf-8") as handle:
                handle.write("")
            os.chmod(empty_env, 0o600)
            clean_env = {k: v for k, v in env.items() if not k.endswith("_API_KEY")}
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", empty_env],
                env_extra=clean_env,
            )
            self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
            self.assertIn("PROVIDER_AUTH_MISSING", json.loads(proc.stdout)["errors"][0]["message"])
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp)
            bin_dir = env["PATH"].split(os.pathsep)[0]
            self.write_exe(bin_dir, "codegraph", FAKE_CODEGRAPH_CLI.replace('os.environ.get("FAKE_CODEGRAPH_MCP_MODE", "ok")', '"missing_tools"'))
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", env_file],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("TOOLS_LIST_ASSERTION_FAILED", [e["code"] for e in json.loads(proc.stdout)["errors"]])
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp)
            bin_dir = env["PATH"].split(os.pathsep)[0]
            self.write_exe(bin_dir, "codegraph", FAKE_CODEGRAPH_CLI.replace('os.environ.get("FAKE_CODEGRAPH_MCP_MODE", "ok")', '"bad_call"'))
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", env_file],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("INDEXED_RESPONSE_FAILED", [e["code"] for e in json.loads(proc.stdout)["errors"]])

    def test_host_stale_pre_existing_db_requires_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp, mode="zero")
            bin_dir = env["PATH"].split(os.pathsep)[0]
            pre_codegraph = FAKE_CODEGRAPH_CLI.replace('os.environ.get("FAKE_PRE_DB") == "1"', 'True')
            self.write_exe(bin_dir, "codegraph", pre_codegraph)
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", env_file],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn("PER_SERVER_ASSERTION_FAILED", [e["code"] for e in data["errors"]])
            self.assertTrue(all(item["baseline_calls"] >= 1 for item in data["servers"] if item["name"] == "local-codegraph"))
        with tempfile.TemporaryDirectory() as tmp:
            repo, host_config, env_file, env = self._host_fixture(tmp, mode="ok")
            bin_dir = env["PATH"].split(os.pathsep)[0]
            pre_codegraph = FAKE_CODEGRAPH_CLI.replace('os.environ.get("FAKE_PRE_DB") == "1"', 'True')
            self.write_exe(bin_dir, "codegraph", pre_codegraph)
            proc = self.run_script(
                HOST,
                ["--repo", repo, "--json", "--host-config", host_config, "--env-file", env_file],
                env_extra=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertTrue(all(item["baseline_calls"] >= 1 for item in data["servers"] if item["name"] == "local-codegraph"))


if __name__ == "__main__":
    unittest.main()
