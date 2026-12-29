#!/usr/bin/env python3
"""Run each test module in parallel with the Python stdlib (optional faster feedback).

The full suite remains the final gate; this runner only changes scheduling by
executing each ``tests/test_*.py`` module as its own unittest subprocess.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRUB_KEYS = (
    "AGENTS_KIT_DEV",
    "AGENTS_KIT_BIN",
    "AGENTS_KIT_FORBID_DEV",
    "AGENTS_KIT_MCP_E2E",
    "AGENTS_KIT_MCP_HOST_E2E",
    "AGENTS_KIT_MCP_HOST_CONFIG",
    "AGENTS_KIT_MCP_OFFLINE",
    "OPENCODE_DB",
    "SERENA_HOME",
    "APPDATA",
    "LOCALAPPDATA",
)
SCRUB_PREFIXES = ("AGENTS_KIT_MCP_REPORT_", "AGENTS_KIT_MCP_HOST_E2E_", "XDG_", "CODEGRAPH_")
DEFAULT_MODULE_TIMEOUT = 300.0


def _scrub_env(env):
    for key in list(env.keys()):
        if key in SCRUB_KEYS or any(key.startswith(prefix) for prefix in SCRUB_PREFIXES):
            env.pop(key, None)
    return env


def _discover():
    tests_dir = os.path.join(ROOT, "tests")
    return sorted(
        name
        for name in os.listdir(tests_dir)
        if name.startswith("test_") and name.endswith(".py")
    )


def _run_one(filename: str, timeout: float = DEFAULT_MODULE_TIMEOUT):
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    _scrub_env(env)
    start = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", filename],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        code = proc.returncode
        stdout = proc.stdout
        stderr = proc.stderr
    except subprocess.TimeoutExpired as exc:
        code = 124
        stdout = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = (exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or ""))
        stderr += "\nmodule timed out after %.1fs\n" % timeout
    match = re.search(r"Ran (\d+) tests?", (stdout or "") + "\n" + (stderr or ""))
    ran = int(match.group(1)) if match else -1
    if ran <= 0:
        if code == 0:
            code = 1
        stderr += "\nmodule ran zero tests\n"
    return filename, code, stdout, stderr, time.time() - start


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run AgentsKit test modules in parallel.")
    parser.add_argument(
        "--jobs",
        type=int,
        default=None,
        help="parallel workers (default: min(8, cpu_count); 1 = sequential)",
    )
    parser.add_argument(
        "--module-timeout",
        "--timeout",
        dest="module_timeout",
        type=float,
        default=DEFAULT_MODULE_TIMEOUT,
        help="per-module timeout in seconds (default: 300)",
    )
    args = parser.parse_args(argv)
    files = _discover()
    if not files:
        sys.stderr.write("run_tests: no test modules found\n")
        return 2
    cpu = os.cpu_count() or 1
    jobs = args.jobs if args.jobs and args.jobs > 0 else min(8, max(1, cpu))
    jobs = max(1, min(jobs, len(files)))
    timeout = float(args.module_timeout) if args.module_timeout and args.module_timeout > 0 else DEFAULT_MODULE_TIMEOUT
    start = time.time()
    failed = []
    if jobs == 1:
        results = [_run_one(name, timeout) for name in files]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(lambda name: _run_one(name, timeout), files))
    for filename, code, stdout, stderr, elapsed in results:
        status = "OK" if code == 0 else "FAIL"
        if code != 0:
            failed.append(filename)
            sys.stderr.write("=== %s (%s, %.1fs) ===\n" % (filename, status, elapsed))
            sys.stderr.write(stdout)
            if stderr:
                sys.stderr.write(stderr)
        else:
            summary = ""
            for line in stdout.splitlines():
                if line.startswith("Ran "):
                    summary = " - " + line.strip()
            print("ok   %-44s %.1fs%s" % (filename, elapsed, summary))
    total = time.time() - start
    if failed:
        sys.stderr.write("\nFAILED modules (%d): %s\n" % (len(failed), ", ".join(failed)))
        return 1
    print("All %d test modules passed in %.1fs (jobs=%d)." % (len(files), total, jobs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
