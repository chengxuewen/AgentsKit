#!/usr/bin/env python3
"""Build a deterministic single-file zipapp release artifact (stdlib only).

Usage:
  python3 scripts/build_release.py --version 0.1.0 [--out dist]
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit import resources  # noqa: E402

MAIN_TEMPLATE = """import sys
from agents_kit.cli import main

if __name__ == "__main__":
    sys.exit(main())
"""


def _iter_files(base, suffix_filter=None):
    files = []
    base_abs = os.path.abspath(base)
    base_real = os.path.realpath(base_abs)
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and not d.startswith("."))
        for name in sorted(filenames):
            if name.startswith(".") or name.endswith((".pyc", ".pyo")):
                continue
            if suffix_filter and not name.endswith(suffix_filter):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, base)
            if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.islink(full):
                raise SystemExit("refusing to package symlink or escaping file: %s" % full)
            try:
                if os.path.commonpath([base_real, os.path.realpath(full)]) != base_real:
                    raise SystemExit("refusing to package file outside package root: %s" % full)
            except ValueError:
                raise SystemExit("refusing to package file outside package root: %s" % full)
            files.append((full, rel.replace(os.sep, "/")))
    return files


VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")


def build(version: str, out_dir: str) -> str:
    if not version:
        raise SystemExit("--version is required")
    if not VERSION_RE.match(version):
        raise SystemExit("invalid --version: %r" % version)
    os.makedirs(out_dir, exist_ok=True)
    artifact = os.path.join(out_dir, "agents-kit-%s.pyz" % version)
    artifact_name = os.path.basename(artifact)
    src_pkg = os.path.join(ROOT, "agents_kit")
    if not os.path.isdir(src_pkg):
        raise SystemExit("missing source package: %s" % src_pkg)

    # Normalize zip metadata for stable output.
    fixed_time = (2026, 1, 1, 0, 0, 0)

    def _add(zf, arcname, data, mode=0o644):
        info = zipfile.ZipInfo(arcname, date_time=fixed_time)
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = (mode & 0o777) << 16
        zf.writestr(info, data)

    fd, tmp_artifact = tempfile.mkstemp(prefix=".agents-kit-release-", suffix=".pyz.tmp", dir=out_dir)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp_artifact, "w") as zf:
            _add(zf, "__main__.py", MAIN_TEMPLATE)
            for full, rel in _iter_files(src_pkg):
                if rel == "_assets" or rel.startswith("_assets/"):
                    continue
                with open(full, "rb") as handle:
                    _add(zf, "agents_kit/" + rel, handle.read())
            for top in ("packs", "templates"):
                if not os.path.isdir(os.path.join(ROOT, top)):
                    raise SystemExit("missing asset directory: %s" % os.path.join(ROOT, top))
            for rel, full in resources.iter_asset_files(ROOT):
                mode = os.stat(full).st_mode & 0o777
                with open(full, "rb") as handle:
                    _add(zf, "agents_kit/_assets/" + rel, handle.read(), mode=mode)
        os.replace(tmp_artifact, artifact)
    except BaseException:
        try:
            os.unlink(tmp_artifact)
        except OSError:
            pass
        raise

    with open(artifact, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    sums = os.path.join(out_dir, "SHA256SUMS")
    lines = []
    if os.path.isfile(sums):
        with open(sums, encoding="utf-8") as handle:
            for line in handle.read().splitlines():
                parts = line.split()
                if line and not (len(parts) >= 2 and parts[-1].lstrip("*") == artifact_name):
                    lines.append(line)
    lines.append("%s  %s" % (digest, artifact_name))
    with open(sums, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(sorted(lines)) + "\n")
    # Keep output deterministic across platforms.
    print("built %s" % artifact)
    print("sha256 %s" % digest)
    return artifact


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="")
    parser.add_argument("--out", default=os.path.join(ROOT, "dist"))
    args = parser.parse_args(argv)
    build(args.version, os.path.abspath(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
