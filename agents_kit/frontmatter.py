"""Small YAML-subset frontmatter parser for .agents Markdown sources (stdlib only)."""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Tuple


def _split_key_value(text: str):
    quote = ""
    depth = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            if quote == '"' and ch == "\\" and i + 1 < len(text):
                i += 2
                continue
            if quote == "'" and ch == "'" and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth = max(0, depth - 1)
        elif ch == ":" and depth == 0:
            return text[:i], text[i + 1:]
        i += 1
    return None


def _split_flow(inner: str, separators=(",")) -> List[str]:
    parts: List[str] = []
    buf: List[str] = []
    quote = ""
    depth = 0
    i = 0
    while i < len(inner):
        ch = inner[i]
        if quote:
            if quote == '"' and ch == "\\" and i + 1 < len(inner):
                buf.append(ch)
                buf.append(inner[i + 1])
                i += 2
                continue
            if quote == "'" and ch == "'" and i + 1 < len(inner) and inner[i + 1] == "'":
                buf.append("''")
                i += 2
                continue
            buf.append(ch)
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth = max(0, depth - 1)
        if ch in separators and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail or parts:
        parts.append(tail)
    return parts


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        inner = value[1:-1]
        if value[0] == "'":
            return inner.replace("''", "'")
        escapes = {'"': '"', "\\": "\\", "/": "/", "n": "\n", "t": "\t", "r": "\r"}
        out: List[str] = []
        i = 0
        while i < len(inner):
            ch = inner[i]
            if ch == "\\" and i + 1 < len(inner) and inner[i + 1] in escapes:
                out.append(escapes[inner[i + 1]])
                i += 2
                continue
            out.append(ch)
            i += 1
        return "".join(out)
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
            pair = _split_key_value(part)
            if pair is None:
                continue
            key, raw_value = pair
            result[_unquote(key.strip())] = _parse_scalar(raw_value)
        return result
    # Only plain true/false are booleans; YAML 1.1 words such as yes/no/on/off
    # and numeric-looking strings stay strings to avoid ambiguous coercion.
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
    if text.startswith("\ufeff"):
        text = text[1:]
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() in ("---", "..."):
            end = index
            break
    if end is None:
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
        pair = _split_key_value(line) if indent == 0 else None
        if pair is not None:
            raw_key, raw = pair
            key = _unquote(raw_key.strip())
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
            elif _split_key_value(stripped) is not None:
                if not isinstance(data.get(current_key), dict):
                    data[current_key] = {}
                nested_key_raw, nested_raw = _split_key_value(stripped)
                data[current_key][_unquote(nested_key_raw.strip())] = _parse_scalar(nested_raw)
            else:
                existing = data.get(current_key)
                if isinstance(existing, str):
                    data[current_key] = (existing + " " + stripped).strip()
            i += 1
            continue
        i += 1
    return data, body


_DQ_ESCAPES = set('0abtnvfre "/\\N_LP \nxU')


def strict_frontmatter_errors(text: str) -> List[str]:
    """Return strict-YAML issues for single-line quoted frontmatter values.

    Hosts use strict YAML parsers; lenient parsing here must not hide invalid
    escapes or unterminated quoted values.
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    if not text.startswith("---"):
        return ["no frontmatter block"]
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ["no frontmatter block"]
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() in ("---", "..."):
            end = index
            break
    if end is None:
        return ["frontmatter block is not closed"]
    errors: List[str] = []
    for line in lines[1:end]:
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if not value or value[0] not in ("'", '"'):
            continue
        quote = value[0]
        body = value[1:]
        i = 0
        closed = False
        while i < len(body):
            ch = body[i]
            if quote == '"' and ch == "\\":
                if i + 1 >= len(body) or body[i + 1] not in _DQ_ESCAPES:
                    bad = body[i + 1] if i + 1 < len(body) else ""
                    errors.append(
                        "key %s: invalid escape \\%s in a double-quoted value" % (key, bad)
                    )
                i += 2
                continue
            if quote == "'" and ch == "'" and body[i + 1:i + 2] == "'":
                i += 2
                continue
            if ch == quote:
                closed = True
                break
            i += 1
        if not closed:
            errors.append(
                "key %s: unterminated %s-quoted value"
                % (key, "double" if quote == '"' else "single")
            )
    return errors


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
