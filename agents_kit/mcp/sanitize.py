"""Sanitized error/warning text for MCP config, gates and workspace surfaces."""

from __future__ import annotations

import os
import re

_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def sanitize_text(value: object, max_len: int = 300) -> str:
    text = str(value)
    text = _ANSI_RE.sub("", text)
    text = _CTRL_RE.sub(" ", text)
    text = " ".join(text.split())
    home = os.path.expanduser("~")
    if home and home != "~" and home in text:
        text = text.replace(home, "~")
    if len(text) > max_len:
        text = text[: max(0, max_len - 3)].rstrip() + "..."
    return text


def sanitize_path(path: object, max_len: int = 300) -> str:
    return sanitize_text(path, max_len=max_len)
