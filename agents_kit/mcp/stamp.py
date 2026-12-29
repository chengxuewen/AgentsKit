"""Deterministic MCP sync freshness stamp and usage-report cache materialization."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .. import resources
from ..config import ConfigError
from ..guard import GuardError, check_write_target, has_symlink_component
from .launcher import effective_launcher
from .sanitize import sanitize_path, sanitize_text

STAMP_REL = ".cache/agents-kit/mcp-sync.json"
REPORT_CACHE_REL = ".cache/agents-kit/tools/mcp-usage-report.py"
REPORT_TEMPLATE = "templates/mcp-usage-report.py.tmpl"


def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _within(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(root)]) == os.path.realpath(root)
    except ValueError:
        return False


def _rel(path: str, root: str) -> Optional[str]:
    try:
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace(os.sep, "/")
    except ValueError:
        return None
    if rel in ("", ".") or rel.startswith("../") or rel == ".." or os.path.isabs(rel):
        return None
    return rel


def _root_for_path(
    path: str,
    pathctx: Any,
    targets_file: Optional[str],
    *,
    prefer_source: bool = False,
) -> Optional[Tuple[str, str]]:
    candidates: List[Tuple[str, str]] = []
    if prefer_source and getattr(pathctx, "source_explicit", False):
        candidates.append(("source_dir", pathctx.source_dir))
    candidates.extend(
        [
            ("target_root", pathctx.target_root),
            ("repo", pathctx.repo_abs),
        ]
    )
    if not prefer_source and getattr(pathctx, "source_explicit", False):
        candidates.append(("source_dir", pathctx.source_dir))
    if targets_file:
        candidates.append(("targets_dir", os.path.dirname(os.path.abspath(targets_file))))
    for root_kind, root in candidates:
        if not root:
            continue
        if _within(path, root):
            rel = _rel(path, root)
            if rel:
                return root_kind, rel
    return None


ABSENT_SHA256 = "ABSENT"


def _add_source(
    entries: Dict[Tuple[str, str], str],
    path: Optional[str],
    pathctx: Any,
    targets_file: Optional[str],
    *,
    prefer_source: bool = False,
    allow_absent: bool = False,
) -> None:
    if not path:
        return
    found = _root_for_path(path, pathctx, targets_file, prefer_source=prefer_source)
    if found is None:
        return
    root_kind, rel = found
    if not os.path.isfile(path):
        if allow_absent:
            entries[(root_kind, rel)] = ABSENT_SHA256
        return
    try:
        digest = _sha256_file(path)
    except OSError:
        return
    entries[(root_kind, rel)] = digest


def build_sync_stamp(
    pathctx: Any,
    targets_cfg: Any,
    targets_file: Optional[str],
    resolved: List[Dict[str, Any]],
    launcher: str,
    mcp_json_text: str,
    extra_sources: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    entries: Dict[Tuple[str, str], str] = {}
    _add_source(entries, pathctx.primary_config_path, pathctx, targets_file, prefer_source=True)
    _add_source(entries, pathctx.parent_config_path, pathctx, targets_file)
    if targets_file:
        _add_source(entries, targets_file, pathctx, targets_file)
    repo = pathctx.repo_abs
    for rel in (".agents/workspace.json", ".agents/targets.json", ".agents/mcp.json"):
        _add_source(entries, os.path.join(repo, *rel.split("/")), pathctx, targets_file)
    # P-mode source root defaults to repo/.agents; include repo targets/config when present.
    if getattr(pathctx, "source_explicit", False):
        _add_source(entries, os.path.join(pathctx.source_dir, "targets.json"), pathctx, targets_file, prefer_source=True)
    # Eligibility inputs (record absent markers so later appearance invalidates freshness).
    _add_source(entries, os.path.join(repo, "pixi.toml"), pathctx, targets_file, allow_absent=True)
    _add_source(entries, os.path.join(pathctx.target_root, "pixi.toml"), pathctx, targets_file, allow_absent=True)
    launcher_rel = effective_launcher(launcher).replace("\\", "/")
    launcher_abs = (
        launcher_rel if os.path.isabs(launcher_rel) else os.path.join(pathctx.target_root, *launcher_rel.split("/"))
    )
    _add_source(entries, launcher_abs, pathctx, targets_file, allow_absent=True)
    for entry in resolved or []:
        provider = entry.get("provider")
        if provider:
            provider_path = provider if os.path.isabs(str(provider)) else os.path.join(pathctx.target_root, str(provider))
            _add_source(entries, provider_path, pathctx, targets_file, allow_absent=True)
    for extra in extra_sources or []:
        _add_source(entries, extra, pathctx, targets_file)
    sources = [
        {"root": root_kind, "path": rel, "sha256": digest}
        for (root_kind, rel), digest in sorted(entries.items(), key=lambda item: (item[0][0], item[0][1]))
    ]
    eligibility = {}
    for entry in resolved or []:
        name = str(entry.get("name") or "")
        if not name or not entry.get("enabled"):
            continue
        eligibility[name] = {
            "eligible": bool(entry.get("eligible")),
            "reason": entry.get("eligibility_reason"),
        }
    return {
        "schema": 1,
        "output_sha256": _sha256_bytes(mcp_json_text.encode("utf-8")),
        "eligibility": dict(sorted(eligibility.items())),
        "sources": sources,
    }


def stamp_text(data: Dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _safe_cache_path(target_root: str, rel: str) -> str:
    if has_symlink_component(target_root, rel):
        raise ConfigError("refusing to write MCP cache through symlink: %s" % sanitize_text(rel))
    return os.path.join(target_root, *rel.split("/"))


def _write_if_changed(path: str, content: bytes, mode: int = 0o644) -> bool:
    try:
        if os.path.isfile(path):
            with open(path, "rb") as handle:
                same = handle.read() == content
            if same:
                try:
                    if (os.stat(path).st_mode & 0o777) != mode:
                        os.chmod(path, mode)
                except OSError:
                    pass
                return False
        parent = os.path.dirname(path) or "."
        os.makedirs(parent, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".agents-kit-cache-", suffix=".tmp", dir=parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chmod(tmp, mode)
            except OSError:
                pass
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        try:
            os.chmod(path, mode)
        except OSError:
            pass
        return True
    except OSError as exc:
        raise ConfigError("cannot write MCP cache file %s: %s" % (sanitize_path(path), sanitize_text(exc)))


def _write_cache_rel(
    target_root: str,
    rel: str,
    content: bytes,
    mode: int,
    forbidden_paths: Optional[Iterable[str]],
    transaction: Any = None,
) -> bool:
    path = _safe_cache_path(target_root, rel)
    check_write_target(target_root, rel, list(forbidden_paths or []))
    if transaction is None:
        return _write_if_changed(path, content, mode)
    try:
        if os.path.isfile(path) and not os.path.islink(path):
            with open(path, "rb") as handle:
                same = handle.read() == content
            if same:
                try:
                    if (os.stat(path).st_mode & 0o777) != mode:
                        transaction.write_bytes(rel, content, mode=mode)
                except OSError:
                    pass
                return False
        transaction.write_bytes(rel, content, mode=mode)
        return True
    except OSError as exc:
        raise ConfigError("cannot write MCP cache file %s: %s" % (sanitize_path(path), sanitize_text(exc)))


def write_sync_stamp(
    target_root: str,
    data: Dict[str, Any],
    forbidden_paths: Optional[Iterable[str]] = None,
    transaction: Any = None,
) -> bool:
    return _write_cache_rel(
        target_root,
        STAMP_REL,
        stamp_text(data).encode("utf-8"),
        0o644,
        forbidden_paths,
        transaction,
    )


def check_usage_report_template() -> None:
    try:
        content = resources.read_bytes(REPORT_TEMPLATE)
    except OSError as exc:
        raise ConfigError("cannot read MCP usage report template %s: %s" % (REPORT_TEMPLATE, sanitize_text(exc)))
    if not content:
        raise ConfigError("MCP usage report template %s is empty" % REPORT_TEMPLATE)


def materialize_usage_report(
    target_root: str,
    enabled_count: int,
    forbidden_paths: Optional[Iterable[str]] = None,
    transaction: Any = None,
) -> Tuple[bool, bool]:
    """Materialize or remove the cached usage report; returns (written, removed)."""
    rel = REPORT_CACHE_REL
    path = _safe_cache_path(target_root, rel)
    check_write_target(target_root, rel, list(forbidden_paths or []))
    if enabled_count <= 0:
        if os.path.isfile(path) and not os.path.islink(path):
            try:
                if transaction is not None:
                    transaction.delete(rel)
                else:
                    os.unlink(path)
                return False, True
            except OSError as exc:
                raise ConfigError("cannot remove cached MCP usage report %s: %s" % (sanitize_path(path), sanitize_text(exc)))
        return False, False
    try:
        content = resources.read_bytes(REPORT_TEMPLATE)
    except OSError as exc:
        raise ConfigError("cannot read MCP usage report template %s: %s" % (REPORT_TEMPLATE, sanitize_text(exc)))
    if not content:
        raise ConfigError("MCP usage report template %s is empty" % REPORT_TEMPLATE)
    written = _write_cache_rel(target_root, rel, content, 0o644, forbidden_paths, transaction)
    return written, False
