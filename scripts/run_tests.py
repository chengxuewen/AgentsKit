#!/usr/bin/env python3
"""Run each test module in parallel with the Python stdlib (optional faster feedback).

The full suite remains the final gate; this runner only changes scheduling by
executing each ``tests/test_*.py`` module as its own unittest subprocess.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _discover():
    tests_dir = os.path.join(ROOT, "tests")
    return sorted(
        name
        for name in os.listdir(tests_dir)
        if name.startswith("test_") and name.endswith(".py")
    )


def _run_one(filename: str):
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    for key in ("AGENTS_KIT_DEV", "AGENTS_KIT_BIN", "AGENTS_KIT_FORBID_DEV"):
        env.pop(key, None)
    start = time.time()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", filename],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    return filename, proc.returncode, proc.stdout, proc.stderr, time.time() - start


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run AgentsKit test modules in parallel.")
    parser.add_argument(
        "--jobs",
        type=int,
        default=None,
        help="parallel workers (default: min(8, cpu_count); 1 = sequential)",
    )
    args = parser.parse_args(argv)
    files = _discover()
    if not files:
        sys.stderr.write("run_tests: no test modules found\n")
        return 2
    cpu = os.cpu_count() or 1
    jobs = args.jobs if args.jobs and args.jobs > 0 else min(8, max(1, cpu))
    jobs = max(1, min(jobs, len(files)))
    start = time.time()
    failed = []
    if jobs == 1:
        results = [_run_one(name) for name in files]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(_run_one, files))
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
