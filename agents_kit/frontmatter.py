"""Small YAML-subset frontmatter parser for .agents Markdown sources (stdlib only)."""

from __future__ import annotations

import re
from typing import Any, Dict, Tuple


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].replace('\\"', '"')
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    return value


def parse_frontmatter(text: str) -> Tuple[Any, str]:
    """Return (metadata_or_None, body). Supports a simple YAML subset."""
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    try:
        end = lines.index("---", 1)
    except ValueError:
        return None, text
    meta_lines = lines[1:end]
    body = "\n".join(lines[end + 1:])
    data: Dict[str, Any] = {}
    current_key = None
    for line in meta_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line.lstrip().startswith("- ") and current_key:
            if not isinstance(data.get(current_key), list):
                data[current_key] = []
            data[current_key].append(_parse_scalar(line.lstrip()[2:].strip()))
            continue
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        key = key.strip()
        value = raw.strip()
        if value == "":
            data[key] = []
            current_key = key
        else:
            data[key] = _parse_scalar(value)
            current_key = None
    return data, body


def as_list(value: Any) -> list:
    if isinstance(value, list):
        return value
    if value is None or value == "":
        return []
    return [value]


def rel_path(path: str, root: str) -> str:
    try:
        return re.sub(r"\\", "/", __import__("os").path.relpath(path, root))
    except ValueError:
        return path.replace("\\", "/")
