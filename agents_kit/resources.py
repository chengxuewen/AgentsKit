"""Resolve bundled kit assets across env overrides, package resources and checkout.

Resolution order (ADR-0012):
1. ``AGENTS_KIT_ASSETS`` environment override (directory containing ``packs/`` and ``templates/``)
2. Package resources embedded at build time under ``agents_kit/_assets`` (wheel / pyz / zipapp)
3. Repository checkout fallback next to the ``agents_kit`` package

In the authoring checkout, built-in rule/skill/agent/team content has a single
source under ``.agents/``; logical ``packs/{rules,skills,agents,teams}/...``
lookups are mapped strictly through ``packs/index.json`` entries. Release builds
assemble the full logical ``packs/`` tree from those sources plus metadata and
templates under ``packs/``.
"""

from __future__ import annotations

import functools
import json
import os
import posixpath
import pkgutil
import sys
import zipfile
from typing import Any, Dict, List, Optional, Tuple

PACKAGE_NAME = "agents_kit"
ASSETS_DIR = "_assets"
ASSETS_ENV = "AGENTS_KIT_ASSETS"
CHECKOUT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT_KINDS = ("rules", "skill", "agent", "team")


def _normalize(rel_path: str) -> str:
    rel = str(rel_path).replace("\\", "/").lstrip("/")
    if not rel or ".." in rel.split("/"):
        raise ValueError("invalid resource path: %r" % (rel_path,))
    return rel


def _env_path(rel: str) -> str:
    root = os.environ.get(ASSETS_ENV)
    if not root:
        return ""
    return os.path.join(root, *rel.split("/"))


def _validate_entry_path(entry_id: str, rel_path: Any) -> str:
    rel = str(rel_path or "").replace("\\", "/").strip("/")
    parts = rel.split("/") if rel else []
    if not rel or any(part in ("", ".", "..") for part in parts):
        raise ValueError("preset entry %s has invalid path" % entry_id)
    return rel


def _is_safe_source(base: str, path: str) -> bool:
    """True when path is inside base without any symlink component."""
    root_abs = os.path.abspath(base)
    candidate = os.path.abspath(path)
    try:
        if os.path.commonpath([root_abs, candidate]) != root_abs:
            return False
        root_real = os.path.realpath(root_abs)
        if os.path.commonpath([root_real, os.path.realpath(candidate)]) != root_real:
            return False
    except ValueError:
        return False
    rel = os.path.relpath(candidate, root_abs)
    if rel == os.pardir or rel.startswith(os.pardir + os.sep):
        return False
    current = root_abs
    for part in rel.split(os.sep):
        current = os.path.join(current, part)
        if os.path.islink(current):
            return False
    return True


@functools.lru_cache(maxsize=8)
def _content_bindings_cached(
    index_path: str,
    mtime_ns: int,
    size: int,
    strict: bool,
) -> Tuple[Tuple[Tuple[str, str], ...], Tuple[Tuple[str, str], ...]]:
    try:
        with open(index_path, encoding="utf-8") as handle:
            index = json.load(handle)
    except (OSError, ValueError) as exc:
        if strict:
            raise ValueError("cannot read preset index %s: %s" % (index_path, exc))
        return (), ()
    if not isinstance(index, dict) or not isinstance(index.get("entries"), list):
        if strict:
            raise ValueError("preset index must contain an entries list: %s" % index_path)
        return (), ()
    base = os.path.dirname(os.path.dirname(index_path))
    dir_roots: List[Tuple[str, str]] = []
    file_map: Dict[str, str] = {}
    for raw in index.get("entries") or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            if strict:
                raise ValueError("preset index entries require id: %s" % index_path)
            continue
        entry_id = str(raw["id"])
        kind = str(raw.get("kind") or "")
        try:
            rel = _validate_entry_path(entry_id, raw.get("path"))
        except ValueError:
            if strict:
                raise
            continue
        if kind == "rules":
            source = os.path.join(base, ".agents", *rel.split("/"))
            if not _is_safe_source(base, source):
                if strict:
                    raise ValueError("preset %s source directory is symlinked or escapes base: %s" % (entry_id, source))
                continue
            if strict and not os.path.isdir(source):
                raise ValueError("preset %s source directory missing: %s" % (entry_id, source))
            dir_roots.append(("packs/" + rel + "/", source))
        elif kind == "skill":
            if not rel.endswith("/SKILL.md"):
                if strict:
                    raise ValueError("skill pack %s path must end with /SKILL.md" % entry_id)
                continue
            root = posixpath.dirname(rel)
            source = os.path.join(base, ".agents", *root.split("/"))
            if not _is_safe_source(base, source):
                if strict:
                    raise ValueError("skill pack %s source directory is symlinked or escapes base: %s" % (entry_id, source))
                continue
            if strict and not os.path.isdir(source):
                raise ValueError("skill pack %s source directory missing: %s" % (entry_id, source))
            dir_roots.append(("packs/" + root + "/", source))
        elif kind in ("agent", "team"):
            source = os.path.join(base, ".agents", *rel.split("/"))
            if not _is_safe_source(base, source):
                if strict:
                    raise ValueError("preset %s source file is symlinked or escapes base: %s" % (entry_id, source))
                continue
            if strict and not os.path.isfile(source):
                raise ValueError("preset %s source file missing: %s" % (entry_id, source))
            file_map["packs/" + rel] = source
        elif kind in ("memory", "config"):
            source = os.path.join(base, "packs", *rel.split("/"))
            if not _is_safe_source(base, source):
                if strict:
                    raise ValueError("preset %s metadata/template is symlinked or escapes base: %s" % (entry_id, source))
                continue
            if strict and not os.path.isfile(source):
                raise ValueError("preset %s metadata/template file missing: %s" % (entry_id, source))
        elif strict:
            raise ValueError("preset %s has unknown kind %r" % (entry_id, kind))
    return tuple(dir_roots), tuple(sorted(file_map.items()))


def _content_bindings(base: str, strict: bool = False) -> Tuple[List[Tuple[str, str]], Dict[str, str]]:
    index_path = os.path.join(os.path.abspath(base), "packs", "index.json")
    try:
        st = os.stat(index_path)
    except OSError:
        if strict:
            raise ValueError("preset index missing: %s" % index_path)
        return [], {}
    try:
        dir_roots, file_items = _content_bindings_cached(
            index_path, st.st_mtime_ns, st.st_size, bool(strict)
        )
    except ValueError:
        if strict:
            raise
        return [], {}
    return list(dir_roots), dict(file_items)


def _mapped_checkout_path(rel: str) -> Optional[str]:
    dir_roots, file_map = _content_bindings(CHECKOUT_ROOT, strict=False)
    if rel in file_map:
        return file_map[rel]
    for prefix, source_dir in dir_roots:
        if rel.startswith(prefix):
            suffix = rel[len(prefix):]
            if not suffix or ".." in suffix.split("/"):
                return None
            return os.path.join(source_dir, *suffix.split("/"))
    return None


def _checkout_candidates(rel: str) -> List[str]:
    direct = os.path.join(CHECKOUT_ROOT, *rel.split("/"))
    mapped = _mapped_checkout_path(rel)
    candidates = [direct]
    if mapped:
        candidates.append(mapped)
    return candidates


def read_bytes(rel_path: str) -> bytes:
    rel = _normalize(rel_path)
    override = _env_path(rel)
    if override:
        with open(override, "rb") as handle:
            return handle.read()
    try:
        data = pkgutil.get_data(PACKAGE_NAME, ASSETS_DIR + "/" + rel)
    except (OSError, ImportError, AttributeError, ValueError):
        data = None
    if data is not None:
        return data
    last_error: Optional[OSError] = None
    for checkout in _checkout_candidates(rel):
        try:
            with open(checkout, "rb") as handle:
                return handle.read()
        except OSError as exc:
            last_error = exc
    raise last_error or OSError("resource not found: %s" % rel)


def read_bytes_immutable(rel_path: str) -> bytes:
    """Read a bundled resource without honoring AGENTS_KIT_ASSETS overrides."""
    rel = _normalize(rel_path)
    try:
        data = pkgutil.get_data(PACKAGE_NAME, ASSETS_DIR + "/" + rel)
    except (OSError, ImportError, AttributeError, ValueError):
        data = None
    if data is not None:
        return data
    last_error: Optional[OSError] = None
    for checkout in _checkout_candidates(rel):
        try:
            with open(checkout, "rb") as handle:
                return handle.read()
        except OSError as exc:
            last_error = exc
    raise last_error or OSError("resource not found: %s" % rel)


def read_text(rel_path: str, encoding: str = "utf-8") -> str:
    return read_bytes(rel_path).decode(encoding)


def read_json(rel_path: str) -> Any:
    return json.loads(read_text(rel_path))


def file_mode(rel_path: str) -> Optional[int]:
    """Return Unix permission bits for a filesystem-backed resource, else None."""
    try:
        rel = _normalize(rel_path)
    except ValueError:
        return None
    override = _env_path(rel)
    if override and os.path.isfile(override):
        return os.stat(override).st_mode & 0o777
    installed = os.path.join(os.path.dirname(os.path.abspath(__file__)), ASSETS_DIR, *rel.split("/"))
    if os.path.isfile(installed):
        return os.stat(installed).st_mode & 0o777
    for checkout in _checkout_candidates(rel):
        if os.path.isfile(checkout):
            return os.stat(checkout).st_mode & 0o777
    return None


def exists(rel_path: str) -> bool:
    try:
        rel = _normalize(rel_path)
    except ValueError:
        return False
    override = _env_path(rel)
    if override:
        return os.path.isfile(override)
    try:
        if pkgutil.get_data(PACKAGE_NAME, ASSETS_DIR + "/" + rel) is not None:
            return True
    except (OSError, ImportError, AttributeError, ValueError):
        pass
    return any(os.path.isfile(checkout) for checkout in _checkout_candidates(rel))


def _tree_entries(base: str) -> List[Tuple[str, str]]:
    found: List[Tuple[str, str]] = []
    for dirpath, dirnames, filenames in os.walk(base):
        for dirname in list(dirnames):
            full_dir = os.path.join(dirpath, dirname)
            if os.path.islink(full_dir):
                raise ValueError("asset tree contains symlink directory: %s" % full_dir)
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in ("__pycache__", ".git") and not d.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.startswith(".") or filename.endswith((".pyc", ".pyo")):
                continue
            full = os.path.join(dirpath, filename)
            if os.path.islink(full):
                raise ValueError("asset tree contains symlink file: %s" % full)
            rel = os.path.relpath(full, base).replace(os.sep, "/")
            found.append((rel, full))
    return found


def _walk_files(root: str) -> List[str]:
    if os.path.islink(root):
        raise ValueError("asset tree contains symlink directory: %s" % root)
    if not os.path.isdir(root):
        return []
    return [rel for rel, _full in _tree_entries(root)]


def _zip_asset_files(rel_dir: str) -> List[str]:
    package = sys.modules.get(PACKAGE_NAME)
    if package is None:
        try:
            __import__(PACKAGE_NAME)
            package = sys.modules.get(PACKAGE_NAME)
        except ImportError:
            return []
    loader = getattr(package, "__loader__", None)
    archive = getattr(loader, "archive", None)
    prefix = getattr(loader, "prefix", "") or ""
    if not archive or not os.path.isfile(archive):
        return []
    archive_abs = os.path.abspath(archive)
    init_file = os.path.abspath(getattr(package, "__file__", "") or "")
    if init_file.startswith(archive_abs + os.sep):
        inside = init_file[len(archive_abs) + 1:].replace(os.sep, "/")
        prefix = inside.rsplit("/", 1)[0] if "/" in inside else ""
    base = prefix.replace("\\", "/").strip("/") + "/" + ASSETS_DIR + "/" + rel_dir
    base = base.lstrip("/").replace("//", "/")
    found: List[str] = []
    try:
        with zipfile.ZipFile(archive) as zf:
            for name in zf.namelist():
                if not name.startswith(base + "/") or name.endswith("/"):
                    continue
                found.append(name[len(base) + 1:])
    except (OSError, zipfile.BadZipFile):
        return []
    return sorted(found)


def list_files(rel_dir: str) -> List[str]:
    """List files under a resource directory, returning POSIX-style relative paths."""
    rel = _normalize(rel_dir).rstrip("/")
    override_root = os.environ.get(ASSETS_ENV)
    if override_root:
        root = os.path.join(override_root, *rel.split("/"))
        return _walk_files(root)
    installed_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), ASSETS_DIR, *rel.split("/"))
    if os.path.isdir(installed_root):
        return _walk_files(installed_root)
    checkout_index = os.path.join(CHECKOUT_ROOT, "packs", "index.json")
    if not os.path.isfile(checkout_index):
        return _zip_asset_files(rel)
    prefix = rel + "/" if rel else ""
    return sorted(
        logical[len(prefix):]
        for logical, _full in iter_asset_files(CHECKOUT_ROOT)
        if logical.startswith(prefix)
    )


def iter_asset_files(root: Optional[str] = None) -> List[Tuple[str, str]]:
    """Return complete logical asset files (packs/…, templates/…) with sources.

    Thin ``packs/`` metadata/templates and ``templates/`` are collected directly;
    rules/skills/agents/teams content referenced by ``packs/index.json`` is
    assembled from the single authoring source under ``.agents/`` (including
    every auxiliary file inside a skill directory). Invalid indexes, missing
    sources, symlinks and hidden files are rejected or skipped fail-closed.
    """
    base = os.path.abspath(root or CHECKOUT_ROOT)
    files: Dict[str, str] = {}
    for top in ("packs", "templates"):
        asset_root = os.path.join(base, top)
        if not os.path.isdir(asset_root):
            continue
        for rel, full in _tree_entries(asset_root):
            files[top + "/" + rel] = full
    dir_roots, file_map = _content_bindings(base, strict=True)
    for prefix, source_dir in dir_roots:
        if not os.path.isdir(source_dir):
            raise ValueError("pack source directory missing: %s" % source_dir)
        for rel, full in _tree_entries(source_dir):
            logical = prefix + rel
            if logical in files and files[logical] != full:
                raise ValueError("duplicate logical asset: %s" % logical)
            files[logical] = full
    for logical, full in file_map.items():
        if not _is_safe_source(base, full):
            raise ValueError("pack source file is symlinked or escapes base: %s" % full)
        if not os.path.isfile(full):
            raise ValueError("pack source file missing: %s" % full)
        if logical in files and files[logical] != full:
            raise ValueError("duplicate logical asset: %s" % logical)
        files[logical] = full
    return sorted(files.items())
