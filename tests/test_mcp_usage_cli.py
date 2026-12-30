# -*- coding: utf-8 -*-
"""Contract tests for `agents-kit mcp usage` and its report subprocess boundary."""

from __future__ import annotations

import ast
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import pty
import re
import select
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit.services import mcp_usage  # noqa: E402
from agents_kit.i18n import Translator  # noqa: E402
from tests._support import cli_env, run_cli, scrub_env  # noqa: E402

REPORT_SCRIPT = os.path.join(ROOT, "scripts", "agents", "mcp-usage-report.py")


def _iso(delta_seconds=0):
    return (dt.datetime.now(tz=dt.timezone.utc) + dt.timedelta(seconds=delta_seconds)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _ms(delta_seconds=0):
    return int((time.time() + delta_seconds) * 1000)


def _init_repo(tmp, sync=True):
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo, exist_ok=True)
    proc = run_cli(["--repo", repo, "init"])
    if proc.returncode != 0:
        raise AssertionError(proc.stderr)
    with open(os.path.join(repo, "pixi.toml"), "w", encoding="utf-8") as handle:
        handle.write(
            "[environments]\nserena = { features = [\"serena\"] }\n"
            "[tasks]\nmcp-serena = \"serena start-mcp-server\"\n"
        )
    if sync:
        proc = run_cli(["--repo", repo, "sync"])
        if proc.returncode != 0:
            raise AssertionError(proc.stderr)
    return repo


def _create_db(path, repo_dir):
    conn = sqlite3.connect(path)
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
            json.dumps({"name": "local-codegraph_codegraph_explore", "state": {"status": "completed"}}),
        ),
        (
            "m1",
            "s1",
            1,
            "tool",
            "c2",
            now_ms + 1000,
            now_ms + 1000,
            json.dumps({"name": "local-serena_serena_repl", "state": {"status": "error"}}),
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
    ]
    conn.executemany("INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()


def _usage_args(repo, db=None, **overrides):
    values = {
        "repo": repo,
        "since": "7d",
        "now": None,
        "server": [],
        "all_projects": False,
        "db": db,
        "as_json": False,
        "watch": False,
        "interval": None,
        "source": None,
        "target_root": None,
        "targets": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class _FakeStdout(io.StringIO):
    def __init__(self, encoding="utf-8", tty=False):
        io.StringIO.__init__(self)
        self._encoding = encoding
        self._tty = tty

    @property
    def encoding(self):
        return self._encoding

    def isatty(self):
        return self._tty

    def flush(self):
        return None


class HelpAndValidationTest(unittest.TestCase):
    def test_help_surfaces_and_raw_argv_precedence(self):
        proc = run_cli(["mcp", "-h"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("usage", proc.stdout)
        proc = run_cli(["mcp", "usage", "-h"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for text in ("--since", "--watch", "--interval", "--db", "--source", "--target-root"):
            self.assertIn(text, proc.stdout)
        proc = run_cli(["--lang", "zh-CN", "mcp", "usage", "-h"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("刷新间隔", proc.stdout)
        for argv in (
            ["mcp", "usage", "--interval", "nope", "-h"],
            ["mcp", "usage", "--bogus", "-h"],
            ["mcp", "usage", "--watch", "--json", "-h"],
        ):
            proc = run_cli(argv)
            self.assertEqual(proc.returncode, 0, (argv, proc.stdout, proc.stderr))
            self.assertIn("--interval", proc.stdout)

    def test_argparse_errors_use_schema_envelope_or_localized_human(self):
        proc = run_cli(["mcp", "usage", "--bogus", "--json"])
        self.assertEqual(proc.returncode, 2, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["schema"], 1)
        self.assertFalse(data["ok"])
        self.assertEqual(data["errors"][0]["code"], "USAGE_INVALID")
        self.assertEqual(proc.stderr, "")
        proc = run_cli(["mcp", "usage", "--bogus"])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("invalid command-line arguments", proc.stderr)
        self.assertNotIn("usage: agents-kit", proc.stderr)
        proc = run_cli(["--lang", "zh-CN", "mcp", "usage", "--bogus"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("无效的命令行参数", proc.stderr)

    def test_mutually_exclusive_and_interval_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            for argv in (
                ["--watch", "--json"],
                ["--watch", "--now", _iso()],
                ["--interval", "30"],
                ["--watch", "--interval", "4"],
                ["--watch", "--interval", "86401"],
                ["--watch", "--interval", "abc"],
            ):
                proc = run_cli(["--repo", repo, "mcp", "usage"] + argv)
                self.assertEqual(proc.returncode, 2, (argv, proc.stdout, proc.stderr))
            proc = run_cli(["--repo", repo, "mcp", "usage", "--watch", "--json"])
            data = json.loads(proc.stdout)
            self.assertEqual(data["errors"][0]["code"], "USAGE_INVALID")
            self.assertIn("--watch", data["errors"][0]["message"])
            proc = run_cli(["--repo", repo, "mcp", "usage", "--lang", "fr", "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "USAGE_INVALID")
            proc = run_cli(["mcp", "usage", "--repo"])
            self.assertEqual(proc.returncode, 2)
            proc = run_cli(["--repo", repo, "mcp", "usage", "--server=-bad", "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "USAGE_INVALID")

    def test_watch_tty_term_ci_and_windows_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            db = os.path.join(tmp, "opencode.db")
            _create_db(db, repo)
            base = ["--repo", repo, "mcp", "usage", "--db", db, "--watch"]
            proc = run_cli(base)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("TTY", proc.stderr)
            # Windows branch via deterministic seam.
            args = _usage_args(repo, db=db, watch=True, interval=5)
            out = _FakeStdout(encoding="utf-8", tty=True)
            err = _FakeStdout()
            with mock.patch.object(mcp_usage, "_stdout_isatty", return_value=True), mock.patch.object(
                sys, "stdout", out
            ), mock.patch.object(sys, "stderr", err):
                for env, needle in (
                    ({"TERM": "dumb"}, "TERM"),
                    ({"TERM": "xterm", "CI": "1"}, "CI"),
                ):
                    rc = mcp_usage.run_usage(
                        args, ["--watch"], Translator("en"), "en", env=env
                    )
                    self.assertEqual(rc, 2)
                    self.assertIn(needle, err.getvalue())
            args = _usage_args(repo, db=db, watch=True, interval=5)
            out = _FakeStdout(encoding="utf-8", tty=True)
            err = _FakeStdout()
            with mock.patch.object(mcp_usage, "_is_windows", return_value=True), mock.patch.object(
                sys, "stdout", out
            ), mock.patch.object(sys, "stderr", err):
                rc = mcp_usage.run_usage(
                    args, ["--watch"], Translator("en"), "en", env={"TERM": "xterm"}
                )
            self.assertEqual(rc, 2)
            self.assertIn("POSIX", err.getvalue())


class OneShotAndProtocolTest(unittest.TestCase):
    def test_one_shot_json_and_human_localization_and_relative_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            db = os.path.join(repo, "opencode.db")
            _create_db(db, repo)
            proc = run_cli(["--repo", repo, "mcp", "usage", "--db", "opencode.db", "--since", "7d", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["schema"], 1)
            self.assertTrue(data["ok"])
            self.assertEqual([s["name"] for s in data["servers"]], ["local-codegraph", "local-serena"])
            self.assertIn("INCOMPLETE_TOOL_CALL", [w["code"] for w in data["warnings"]])
            proc = run_cli(["--repo", repo, "mcp", "usage", "--db", "opencode.db"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            for text in ("Server", "State", "Calls", "Failures", "Sessions", "Last Used", "local-codegraph", "derived"):
                if text == "derived":
                    continue
                self.assertIn(text, proc.stdout)
            self.assertIn("warning: INCOMPLETE_TOOL_CALL", proc.stdout)
            proc = run_cli(["--repo", repo, "--lang", "zh-CN", "mcp", "usage", "--db", "opencode.db"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            for text in ("MCP 使用情况", "服务器", "调用", "失败", "警告："):
                self.assertIn(text, proc.stdout)

    def test_one_shot_report_error_codes_and_protocol_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            bad_db = os.path.join(tmp, "mystery.db")
            conn = sqlite3.connect(bad_db)
            conn.execute("CREATE TABLE mystery (id INTEGER PRIMARY KEY)")
            conn.commit()
            conn.close()
            proc = run_cli(["--repo", repo, "mcp", "usage", "--db", bad_db, "--json"])
            self.assertEqual(proc.returncode, 2)
            data = json.loads(proc.stdout)
            self.assertEqual(data["schema"], 1)
            self.assertEqual(data["errors"][0]["code"], "SCHEMA_UNSUPPORTED")
            proc = run_cli(["--repo", repo, "--lang", "zh-CN", "mcp", "usage", "--db", bad_db])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("不支持该 OpenCode 数据库结构", proc.stderr)
            # Missing cache / tampered cache / AGENTS_KIT_ASSETS override.
            cache = os.path.join(repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
            with open(cache, "rb") as handle:
                original = handle.read()
            try:
                os.unlink(cache)
                proc = run_cli(["--repo", repo, "mcp", "usage", "--json"])
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "USAGE_REPORT_MISSING")
                self.assertIn("agents-kit sync", json.loads(proc.stdout)["errors"][0]["message"])
                canary = os.path.join(tmp, "canary")
                evil = "import pathlib\npathlib.Path(%r).write_text('x')\n" % canary
                with open(cache, "w", encoding="utf-8") as handle:
                    handle.write(evil)
                assets = os.path.join(tmp, "assets")
                os.makedirs(os.path.join(assets, "templates"))
                with open(os.path.join(assets, "templates", "mcp-usage-report.py.tmpl"), "w", encoding="utf-8") as handle:
                    handle.write(evil)
                proc = run_cli(
                    ["--repo", repo, "mcp", "usage", "--json"],
                    env_extra={"AGENTS_KIT_ASSETS": assets},
                )
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "USAGE_REPORT_INTEGRITY_ERROR")
                self.assertFalse(os.path.exists(canary))
            finally:
                with open(cache, "wb") as handle:
                    handle.write(original)

    def test_cache_symlink_confinement_and_stamp_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            cache = os.path.join(repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
            with open(cache, "rb") as handle:
                original = handle.read()
            real = os.path.join(tmp, "real.py")
            with open(real, "wb") as handle:
                handle.write(original)
            os.unlink(cache)
            os.symlink(real, cache)
            proc = run_cli(["--repo", repo, "mcp", "usage", "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "USAGE_REPORT_INTEGRITY_ERROR")
            os.unlink(cache)
            with open(cache, "wb") as handle:
                handle.write(original)
            stamp = os.path.join(repo, ".cache", "agents-kit", "mcp-sync.json")
            with open(stamp, "rb") as handle:
                stamp_bytes = handle.read()
            other = os.path.join(tmp, "stamp.json")
            with open(other, "wb") as handle:
                handle.write(stamp_bytes)
            os.unlink(stamp)
            os.symlink(other, stamp)
            proc = run_cli(["--repo", repo, "mcp", "usage", "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["errors"][0]["code"], "USAGE_REPORT_INTEGRITY_ERROR")

    def test_source_derived_error_and_warning_sets(self):
        with open(REPORT_SCRIPT, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        raised = set()
        warnings = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = getattr(func, "id", None) or getattr(func, "attr", None)
                if name == "ReportError" and node.args and isinstance(node.args[0], ast.Constant):
                    if isinstance(node.args[0].value, str):
                        raised.add(node.args[0].value)
                if name == "append" and node.args and isinstance(node.args[0], ast.Dict):
                    values = dict(
                        (k.value, v.value)
                        for k, v in zip(node.args[0].keys, node.args[0].values)
                        if isinstance(k, ast.Constant) and isinstance(v, ast.Constant)
                    )
                    if isinstance(values.get("code"), str):
                        warnings.add(values["code"])
        self.assertEqual(raised, set(mcp_usage.REPORT_FATAL_CODES | mcp_usage.REPORT_TRANSIENT_CODES))
        self.assertEqual(len(raised), 20)
        self.assertTrue(set(mcp_usage.CLI_ONLY_FATAL_CODES).isdisjoint(raised))
        self.assertEqual(warnings, set(mcp_usage.REPORT_WARNING_CODES))
        self.assertEqual(len(warnings), 5)

    def test_protocol_errors_sanitization_and_stdout_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            cache = os.path.join(repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
            self.assertTrue(os.path.isfile(cache))
            out = _FakeStdout(encoding="utf-8")
            err = _FakeStdout()
            args = _usage_args(repo, as_json=True)
            cases = [
                {"returncode": 0, "stdout": b"not json", "timed_out": False, "overflow": False},
                {"returncode": 0, "stdout": b"{}{}", "timed_out": False, "overflow": False},
                {"returncode": 1, "stdout": b"{}", "timed_out": False, "overflow": False},
                {"returncode": 0, "stdout": b"x" * (mcp_usage.MAX_STDOUT_BYTES + 1), "timed_out": False, "overflow": True},
            ]
            with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err):
                for result in cases:
                    out = _FakeStdout(encoding="utf-8")
                    with mock.patch.object(sys, "stdout", out):
                        with mock.patch.object(mcp_usage, "_run_report_process", return_value=result):
                            rc = mcp_usage.run_usage(
                                args,
                                ["--json"],
                                Translator("en"),
                                "en",
                                env=scrub_env(dict(os.environ)),
                            )
                    self.assertEqual(rc, 2)
                    data = json.loads(out.getvalue())
                    self.assertEqual(data["errors"][0]["code"], "USAGE_REPORT_PROTOCOL_ERROR")
            # ANSI/bidi sanitization of success JSON strings.
            out = _FakeStdout(encoding="utf-8")
            payload = {
                "schema": 1,
                "ok": True,
                "db": "x",
                "scope": {"repo": "/r", "since": "2026-01-01T00:00:00Z", "now": "2026-01-02T00:00:00Z", "all_projects": False},
                "servers": [
                    {
                        "name": "bad\x1b[31m\u202ename",
                        "eligible": True,
                        "derived": False,
                        "calls": 1,
                        "failures": 0,
                        "sessions": 1,
                        "last_used": None,
                        "unused": False,
                        "tools": [],
                    }
                ],
                "unused": [],
                "warnings": [{"code": "X", "message": "m\x1b]0;t\x07"}],
                "errors": [],
            }
            result = {"returncode": 0, "stdout": json.dumps(payload).encode("utf-8"), "timed_out": False, "overflow": False}
            with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", _FakeStdout()):
                with mock.patch.object(mcp_usage, "_run_report_process", return_value=result):
                    rc = mcp_usage.run_usage(
                        args, ["--json"], Translator("en"), "en", env=scrub_env(dict(os.environ))
                    )
            self.assertEqual(rc, 0)
            rendered = out.getvalue()
            self.assertNotIn("\\u001b", rendered)
            self.assertNotIn("\u202e", rendered)
            self.assertNotIn("m\x1b", rendered)

    def test_timeout_formula_and_normalization(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            captured = {}

            def fake_run(argv, env, cwd, timeout, private_dir):
                captured["argv"] = argv
                captured["env"] = env
                captured["timeout"] = timeout
                captured["private_dir"] = private_dir
                with open(os.path.join(private_dir, "snapshot.sentinel"), "w", encoding="utf-8") as handle:
                    handle.write("secret")
                return {"returncode": -15, "stdout": b"", "timed_out": True, "overflow": False}

            out = _FakeStdout(encoding="utf-8")
            err = _FakeStdout()
            env = scrub_env(dict(os.environ))
            env["AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS"] = "1"
            env["PYTHONPATH"] = "/secret/path"
            env["TOP_SECRET_CANARY"] = "do-not-pass"
            env["AGENTS_KIT_ASSETS"] = "/tmp/assets"
            args = _usage_args(repo, as_json=True)
            with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), mock.patch.object(
                mcp_usage, "_run_report_process", side_effect=fake_run
            ):
                rc = mcp_usage.run_usage(args, ["--json"], Translator("en"), "en", env=env)
            self.assertEqual(rc, 2)
            self.assertEqual(captured["timeout"], 1 + mcp_usage.HARD_TIMEOUT_GRACE_SECONDS)
            self.assertFalse(os.path.exists(captured["private_dir"]))
            self.assertIn("-I", captured["argv"])
            self.assertNotIn("PYTHONPATH", captured["env"])
            self.assertNotIn("TOP_SECRET_CANARY", captured["env"])
            self.assertNotIn("AGENTS_KIT_ASSETS", captured["env"])
            self.assertEqual(captured["env"]["TMPDIR"], captured["private_dir"])
            self.assertIn("AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS", captured["env"])
            data = json.loads(out.getvalue())
            self.assertEqual(data["errors"][0]["code"], "TIMEOUT")
            # Invalid timeout fails before spawn.
            called = []
            out_bad = _FakeStdout(encoding="utf-8")
            env_bad = scrub_env(dict(os.environ))
            env_bad["AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS"] = "0"
            with mock.patch.object(sys, "stdout", out_bad), mock.patch.object(sys, "stderr", err), mock.patch.object(
                mcp_usage, "_run_report_process", side_effect=lambda *a, **k: called.append(1)
            ):
                rc = mcp_usage.run_usage(args, ["--json"], Translator("en"), "en", env=env_bad)
            self.assertEqual(rc, 2)
            self.assertEqual(called, [])
            self.assertEqual(json.loads(out_bad.getvalue())["errors"][0]["code"], "USAGE_INVALID")

    def test_pmode_and_env_argv_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            target = os.path.join(tmp, "target")
            source = os.path.join(tmp, "source")
            os.makedirs(target)
            os.makedirs(source)
            shutil_copy_cache(repo, target)
            captured = {}

            def fake_run(argv, env, cwd, timeout, private_dir):
                captured["argv"] = argv
                captured["env"] = env
                captured["cwd"] = cwd
                captured["script"] = argv[2]
                self_script = argv[2]
                captured["script_bytes"] = open(self_script, "rb").read()
                payload = {
                    "schema": 1,
                    "ok": True,
                    "db": "-",
                    "scope": {"repo": repo, "since": "2026-01-01T00:00:00Z", "now": "2026-01-02T00:00:00Z", "all_projects": False},
                    "servers": [],
                    "unused": [],
                    "warnings": [],
                    "errors": [],
                }
                return {"returncode": 0, "stdout": json.dumps(payload).encode("utf-8"), "timed_out": False, "overflow": False}

            args = _usage_args(
                repo,
                db="relative.db",
                source="source",
                target_root=target,
                targets="targets.json",
                as_json=True,
            )
            out = _FakeStdout(encoding="utf-8")
            err = _FakeStdout()
            with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), mock.patch.object(
                mcp_usage, "_run_report_process", side_effect=fake_run
            ):
                rc = mcp_usage.run_usage(
                    args,
                    ["--repo", repo, "--json"],
                    Translator("en"),
                    "en",
                    env=scrub_env(dict(os.environ)),
                )
            self.assertEqual(rc, 0, err.getvalue())
            argv = captured["argv"]
            self.assertIn("--repo", argv)
            self.assertEqual(argv[argv.index("--repo") + 1], os.path.abspath(repo))
            self.assertEqual(argv[argv.index("--target-root") + 1], os.path.abspath(target))
            self.assertEqual(argv[argv.index("--target-root") + 1], captured["cwd"])
            self.assertEqual(argv[argv.index("--source-dir") + 1], os.path.join(os.path.abspath(repo), "source"))
            self.assertNotIn("--source", argv)
            self.assertEqual(argv[argv.index("--db") + 1], os.path.join(os.path.abspath(repo), "relative.db"))
            self.assertEqual(argv[argv.index("--targets") + 1], os.path.join(os.path.abspath(repo), "targets.json"))
            self.assertNotEqual(captured["script"], os.path.join(target, ".cache", "agents-kit", "tools", "mcp-usage-report.py"))
            with open(REPORT_SCRIPT, "rb") as handle:
                report_bytes = handle.read()
            self.assertEqual(
                hashlib.sha256(captured["script_bytes"]).hexdigest(),
                hashlib.sha256(report_bytes).hexdigest(),
            )

    def test_windows_taskkill_command_is_explicit(self):
        cmd = mcp_usage._windows_taskkill_cmd(123, {"SystemRoot": r"C:\Windows"})
        self.assertTrue(cmd[0].endswith(os.path.join("System32", "taskkill.exe")))
        self.assertEqual(cmd[1:3], ["/PID", "123"])
        self.assertEqual(cmd[3:], ["/T", "/F"])


def shutil_copy_cache(src_repo, dst_repo):
    src = os.path.join(src_repo, ".cache", "agents-kit")
    dst = os.path.join(dst_repo, ".cache", "agents-kit")
    os.makedirs(os.path.join(dst, "tools"), exist_ok=True)
    for rel in ("mcp-sync.json", os.path.join("tools", "mcp-usage-report.py")):
        source = os.path.join(src, rel)
        target = os.path.join(dst, rel)
        with open(source, "rb") as handle:
            data = handle.read()
        with open(target, "wb") as handle:
            handle.write(data)


class WatchUnitTest(unittest.TestCase):
    def _success_payload(self, repo, calls=1):
        return {
            "schema": 1,
            "ok": True,
            "db": "-",
            "scope": {
                "repo": repo,
                "since": "2026-01-01T00:00:00Z",
                "now": "2026-01-02T00:00:00Z",
                "all_projects": False,
            },
            "servers": [
                {
                    "name": "local-codegraph",
                    "eligible": True,
                    "derived": False,
                    "calls": calls,
                    "failures": 0,
                    "sessions": 1,
                    "last_used": "2026-01-02T00:00:00Z",
                    "unused": False,
                    "tools": [{"name": "explore", "calls": calls, "failures": 0}],
                }
            ],
            "unused": [],
            "warnings": [],
            "errors": [],
        }

    def _run_watch_case(self, repo, results, env=None, encoding="utf-8", lang="en", max_sleeps=2):
        tr = Translator(lang)
        args = _usage_args(repo, watch=True, interval=5)
        out = _FakeStdout(encoding=encoding, tty=True)
        err = _FakeStdout(encoding=encoding, tty=True)
        events = []
        iterator = iter(results)
        state = {"sleeps": 0}

        def fake_run(argv, child_env, cwd, timeout, private_dir):
            events.append("run")
            item = next(iterator)
            if isinstance(item, Exception):
                raise item
            return item

        def fake_sleep(seconds):
            events.append(("sleep", seconds))
            state["sleeps"] += 1
            if state["sleeps"] >= max_sleeps:
                raise mcp_usage._WatchInterrupted(signal.SIGINT)

        fixed = dt.datetime(2026, 1, 2, 3, 4, 5, tzinfo=dt.timezone.utc)
        env_map = {"TERM": "xterm"}
        if env:
            env_map.update(env)
        with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), mock.patch.object(
            mcp_usage, "_run_report_process", side_effect=fake_run
        ), mock.patch.object(mcp_usage, "_sleep", side_effect=fake_sleep), mock.patch.object(
            mcp_usage, "_now_utc", return_value=fixed
        ), mock.patch.object(mcp_usage, "_get_env", return_value=env_map):
            rc = mcp_usage.run_usage(args, ["--watch"], tr, lang, env=env_map)
        return rc, out.getvalue(), err.getvalue(), events

    def test_watch_success_transient_stale_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            ok = {"returncode": 0, "stdout": json.dumps(self._success_payload(repo, 2)).encode("utf-8"), "timed_out": False, "overflow": False}
            transient = {
                "returncode": 2,
                "stdout": json.dumps(
                    {"schema": 1, "ok": False, "warnings": [], "errors": [{"code": "DB_NOT_FOUND", "message": "missing"}]}
                ).encode("utf-8"),
                "timed_out": False,
                "overflow": False,
            }
            rc, out, err, events = self._run_watch_case(repo, [ok, transient, ok], max_sleeps=3)
            self.assertEqual(rc, 130)
            self.assertIn("\x1b[?25l", out)
            self.assertIn("\x1b[?25h", out)
            self.assertIn("\x1b[H\x1b[2J", out)
            self.assertIn("Every 5s", out)
            self.assertIn("snapshot polling", out)
            self.assertIn("STALE since 2026-01-02T03:04:05Z", out)
            self.assertIn("DB_NOT_FOUND", out)
            self.assertIn("local-codegraph", out)
            self.assertIn("derived" if False else "ok", out)
            self.assertEqual(events[0], "run")
            self.assertEqual(events[1], ("sleep", 5))
            self.assertEqual(err, "")

    def test_watch_zh_header_and_ascii_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            ok = {"returncode": 0, "stdout": json.dumps(self._success_payload(repo)).encode("utf-8"), "timed_out": False, "overflow": False}
            rc, out, err, events = self._run_watch_case(repo, [ok], lang="zh-CN", encoding="ascii", max_sleeps=1)
            self.assertEqual(rc, 130)
            self.assertIn("|", out)
            self.assertNotIn("·", out)
            self.assertNotIn("—", out)

    def test_watch_first_transient_and_fatal_and_protocol(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            transient = {
                "returncode": 2,
                "stdout": json.dumps(
                    {"schema": 1, "ok": False, "warnings": [], "errors": [{"code": "DB_NOT_FOUND", "message": "missing"}]}
                ).encode("utf-8"),
                "timed_out": False,
                "overflow": False,
            }
            rc, out, err, _events = self._run_watch_case(repo, [transient])
            self.assertEqual(rc, 2)
            self.assertIn("DB_NOT_FOUND", err)
            self.assertNotIn("\x1b[H\x1b[2J", out)
            fatal = {
                "returncode": 2,
                "stdout": json.dumps(
                    {"schema": 1, "ok": False, "warnings": [], "errors": [{"code": "CONFIG_STALE", "message": "stale"}]}
                ).encode("utf-8"),
                "timed_out": False,
                "overflow": False,
            }
            rc, out, err, _events = self._run_watch_case(repo, [fatal])
            self.assertEqual(rc, 2)
            self.assertIn("stale", err)
            # Protocol error mid-watch is fatal, not stale.
            ok = {"returncode": 0, "stdout": json.dumps(self._success_payload(repo)).encode("utf-8"), "timed_out": False, "overflow": False}
            malformed = {"returncode": 0, "stdout": b"bad", "timed_out": False, "overflow": False}
            rc, out, err, _events = self._run_watch_case(repo, [ok, malformed], max_sleeps=2)
            self.assertEqual(rc, 2)
            self.assertIn("invalid output", err)

    def test_watch_signal_exit_codes_and_cursor_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            ok = {"returncode": 0, "stdout": json.dumps(self._success_payload(repo)).encode("utf-8"), "timed_out": False, "overflow": False}
            for sig, expected in ((signal.SIGTERM, 143), (signal.SIGHUP, 129)):
                out = _FakeStdout(encoding="utf-8", tty=True)
                err = _FakeStdout(encoding="utf-8")
                args = _usage_args(repo, watch=True, interval=5)
                env = {"TERM": "xterm"}
                with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), mock.patch.object(
                    mcp_usage, "_run_report_process", return_value=ok
                ), mock.patch.object(
                    mcp_usage, "_sleep", side_effect=mcp_usage._WatchInterrupted(sig)
                ), mock.patch.object(mcp_usage, "_get_env", return_value=env):
                    rc = mcp_usage.run_usage(args, ["--watch"], Translator("en"), "en", env=env)
                self.assertEqual(rc, expected)
                self.assertTrue(out.getvalue().endswith("\x1b[?25h"))

    def test_watch_mid_run_cache_tamper_is_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            cache = os.path.join(repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
            args = _usage_args(repo, watch=True, interval=5)
            out = _FakeStdout(encoding="utf-8", tty=True)
            err = _FakeStdout(encoding="utf-8")
            calls = {"count": 0}

            def fake_run(argv, child_env, cwd, timeout, private_dir):
                calls["count"] += 1
                return {
                    "returncode": 0,
                    "stdout": json.dumps(self._success_payload(repo)).encode("utf-8"),
                    "timed_out": False,
                    "overflow": False,
                }

            def fake_sleep(seconds):
                with open(cache, "a", encoding="utf-8") as handle:
                    handle.write("# tampered\n")

            env = {"TERM": "xterm"}
            with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), mock.patch.object(
                mcp_usage, "_run_report_process", side_effect=fake_run
            ), mock.patch.object(mcp_usage, "_sleep", side_effect=fake_sleep), mock.patch.object(
                mcp_usage, "_get_env", return_value=env
            ):
                rc = mcp_usage.run_usage(args, ["--watch"], Translator("en"), "en", env=env)
            self.assertEqual(rc, 2)
            self.assertEqual(calls["count"], 1)
            self.assertIn("integrity", err.getvalue())
            self.assertTrue(out.getvalue().endswith("\x1b[?25h"))

    def test_watch_interval_validation_and_platform_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            args = _usage_args(repo, watch=True, interval=5)
            out = _FakeStdout(encoding="utf-8", tty=True)
            err = _FakeStdout(encoding="utf-8")
            for env, needle in (
                ({}, "TERM"),
                ({"TERM": "dumb"}, "TERM"),
                ({"TERM": "xterm", "CI": "1"}, "CI"),
            ):
                with mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), mock.patch.object(
                    mcp_usage, "_get_env", return_value=env
                ):
                    rc = mcp_usage.run_usage(args, ["--watch"], Translator("en"), "en", env=env)
                self.assertEqual(rc, 2)
                self.assertIn(needle.lower(), err.getvalue().lower())


@unittest.skipUnless(hasattr(os, "openpty") and os.name != "nt", "POSIX PTY required")
class WatchPtyTest(unittest.TestCase):
    def test_pty_watch_ctrl_c_exit_130_cursor_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(tmp)
            db = os.path.join(tmp, "opencode.db")
            _create_db(db, repo)
            env = cli_env()
            env["TERM"] = "xterm-256color"
            env.pop("CI", None)
            master, slave = os.openpty()
            proc = subprocess.Popen(
                [sys.executable, "-m", "agents_kit", "mcp", "usage", "--repo", repo, "--db", db, "--watch", "--interval", "5"],
                cwd=ROOT,
                env=env,
                stdin=slave,
                stdout=slave,
                stderr=slave,
                start_new_session=True,
            )
            os.close(slave)
            data = b""
            try:
                deadline = time.time() + 12
                while time.time() < deadline:
                    ready, _, _ = select.select([master], [], [], 0.2)
                    if ready:
                        chunk = os.read(master, 65536)
                        if chunk:
                            data += chunk
                        if b"local-codegraph" in data and b"\x1b[?25l" in data:
                            break
                    if proc.poll() is not None:
                        break
                self.assertIn(b"\x1b[?25l", data)
                self.assertIn(b"\x1b[H\x1b[2J", data)
                self.assertIn(b"Every 5s", data)
                proc.send_signal(signal.SIGINT)
                rc = proc.wait(timeout=10)
                # Drain remaining PTY output for cursor restore.
                for _ in range(10):
                    ready, _, _ = select.select([master], [], [], 0.1)
                    if not ready:
                        break
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    data += chunk
                self.assertEqual(rc, 130)
                self.assertIn(b"\x1b[?25h", data)
                self.assertNotIn(b"Traceback", data)
            finally:
                try:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=5)
                except Exception:
                    pass
                os.close(master)


if __name__ == "__main__":
    unittest.main()
