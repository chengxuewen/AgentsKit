"""Resolve bundled kit assets across env overrides, package resources and checkout.

Resolution order (ADR-0012):
1. ``AGENTS_KIT_ASSETS`` environment override (directory containing ``packs/`` and ``templates/``)
2. Package resources embedded at build time under ``agents_kit/_assets`` (wheel / pyz / zipapp)
3. Repository checkout fallback next to the ``agents_kit`` package
"""

from __future__ import annotations

import json
import os
import pkgutil
import sys
import zipfile
from typing import Any, List, Optional

PACKAGE_NAME = "agents_kit"
ASSETS_DIR = "_assets"
ASSETS_ENV = "AGENTS_KIT_ASSETS"
CHECKOUT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
    checkout = os.path.join(CHECKOUT_ROOT, *rel.split("/"))
    with open(checkout, "rb") as handle:
        return handle.read()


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
    checkout = os.path.join(CHECKOUT_ROOT, *rel.split("/"))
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
    return os.path.isfile(os.path.join(CHECKOUT_ROOT, *rel.split("/")))


def _walk_files(root: str) -> List[str]:
    found: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ("__pycache__", ".git"))
        for filename in sorted(filenames):
            if filename.endswith((".pyc", ".pyo")):
                continue
            full = os.path.join(dirpath, filename)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            found.append(rel)
    return sorted(found)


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
        return _walk_files(root) if os.path.isdir(root) else []
    installed_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), ASSETS_DIR, *rel.split("/"))
    if os.path.isdir(installed_root):
        return _walk_files(installed_root)
    checkout_root = os.path.join(CHECKOUT_ROOT, *rel.split("/"))
    if os.path.isdir(checkout_root):
        return _walk_files(checkout_root)
    return _zip_asset_files(rel)
