"""Small YAML-subset frontmatter parser for .agents Markdown sources (stdlib only)."""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Tuple


def _split_flow(inner: str, separators=(",")) -> List[str]:
    parts: List[str] = []
    buf: List[str] = []
    quote = ""
    depth = 0
    for ch in inner:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            continue
        if ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth = max(0, depth - 1)
        if ch in separators and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail or parts:
        parts.append(tail)
    return parts


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        inner = value[1:-1]
        if value[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return value


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return _unquote(value)
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in _split_flow(inner)]
    if value.startswith("{") and value.endswith("}"):
        inner = value[1:-1].strip()
        if not inner:
            return {}
        result: Dict[str, Any] = {}
        for part in _split_flow(inner):
            if ":" not in part:
                continue
            key, raw_value = part.split(":", 1)
            result[_unquote(key.strip())] = _parse_scalar(raw_value)
        return result
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    return _unquote(value)


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def parse_frontmatter(text: str) -> Tuple[Any, str]:
    """Return (metadata_or_None, body). Supports a useful YAML subset.

    Supports scalars, inline/block lists, inline/block maps, quoted strings,
    and literal/folded block scalars (``|``/``>`` with optional chomping).
    """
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
    current_key = None  # type: Any
    current_indent = 0
    i = 0
    while i < len(meta_lines):
        line = meta_lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        indent = _indent_of(line)
        if indent == 0 and ":" in line:
            key, raw = line.split(":", 1)
            key = key.strip()
            value = raw.strip()
            current_key = None
            if value in (">", ">-", ">+", "|", "|-", "|+"):
                folded = value.startswith(">")
                j = i + 1
                block: List[str] = []
                base = None
                while j < len(meta_lines):
                    nxt = meta_lines[j]
                    if nxt.strip() == "":
                        block.append("")
                        j += 1
                        continue
                    if _indent_of(nxt) == 0:
                        break
                    if base is None:
                        base = _indent_of(nxt)
                    block.append(nxt[min(base, _indent_of(nxt)):])
                    j += 1
                while block and block[-1] == "":
                    block.pop()
                if folded:
                    data[key] = " ".join(part.strip() for part in block if part.strip())
                else:
                    data[key] = "\n".join(block)
                i = j
                continue
            if value == "":
                data[key] = []
                current_key = key
                current_indent = indent
            else:
                data[key] = _parse_scalar(value)
            i += 1
            continue
        if current_key is not None and indent > current_indent:
            if stripped.startswith("- "):
                if not isinstance(data.get(current_key), list):
                    data[current_key] = []
                data[current_key].append(_parse_scalar(stripped[2:].strip()))
            elif ":" in stripped:
                if not isinstance(data.get(current_key), dict):
                    data[current_key] = {}
                nested_key, nested_raw = stripped.split(":", 1)
                data[current_key][_unquote(nested_key.strip())] = _parse_scalar(nested_raw)
            else:
                existing = data.get(current_key)
                if isinstance(existing, str):
                    data[current_key] = (existing + " " + stripped).strip()
            i += 1
            continue
        i += 1
    return data, body


def as_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if value is None or value == "":
        return []
    return [value]


def rel_path(path: str, root: str) -> str:
    try:
        return re.sub(r"\\", "/", os.path.relpath(path, root))
    except ValueError:
        return path.replace("\\", "/")
