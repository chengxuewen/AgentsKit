"""Developer cache installation for local release artifacts (stdlib only)."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from typing import Any, Dict

from ..config import ConfigError
from ..i18n import Translator

ARTIFACT_RE = re.compile(r"^agents-kit-([A-Za-z0-9][A-Za-z0-9._+-]*)\.pyz$")


def cache_root() -> str:
    return os.environ.get("AGENTS_KIT_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "agents-kit")


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_sums(path: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            digest = parts[0]
            filename = parts[-1].lstrip("*")
            result[filename] = digest
    return result


def install_cache(artifact: str, tr: Translator, allow_unverified: bool = False) -> Dict[str, Any]:
    if not artifact:
        raise ConfigError(tr.t("err.cache_artifact_required"))
    src = os.path.abspath(artifact)
    if not os.path.isfile(src):
        raise ConfigError(tr.t("err.cache_artifact_not_found", path=artifact))
    filename = os.path.basename(src)
    match = ARTIFACT_RE.match(filename)
    if not match:
        raise ConfigError(tr.t("err.cache_artifact_name", name=filename))
    version = match.group(1)
    digest = _sha256(src)
    verified = False
    sums_path = os.path.join(os.path.dirname(src), "SHA256SUMS")
    if os.path.isfile(sums_path):
        sums = _load_sums(sums_path)
        expected = sums.get(filename)
        if not expected:
            raise ConfigError(tr.t("err.cache_sums_entry", name=filename))
        if expected.lower() != digest.lower():
            raise ConfigError(tr.t("err.cache_checksum_mismatch", name=filename))
        verified = True
    elif not allow_unverified:
        raise ConfigError(tr.t("err.cache_sums_missing", name=filename))
    root = cache_root()
    dest_dir = os.path.join(root, version)
    dest = os.path.join(dest_dir, filename)
    changed = True
    if os.path.isfile(dest) and _sha256(dest) == digest:
        changed = False
    if changed:
        os.makedirs(dest_dir, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".agents-kit-", suffix=".tmp", dir=dest_dir)
        try:
            with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
                shutil.copyfileobj(inp, out)
            os.chmod(tmp, 0o644)
            os.replace(tmp, dest)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    return {
        "artifact": src,
        "version": version,
        "cache": root,
        "destination": dest,
        "sha256": digest,
        "checksum_verified": verified,
        "changed": changed,
    }
