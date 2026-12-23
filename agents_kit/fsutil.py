"""Small filesystem helpers shared by planning, transactions and services.

Foundation layer: keep this module free of imports from agents_kit modules
that depend on it.
"""

from __future__ import annotations

import hashlib
from typing import Optional


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes_or_none(path: str) -> Optional[bytes]:
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None
