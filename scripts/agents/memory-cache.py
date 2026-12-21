#!/usr/bin/env python3
"""Optional reference memory hot-cache sidecar (Python 3.8+ stdlib only).

Cold storage is the canonical Markdown under .agents/memorys/ (and explicitly
included docs). The SQLite FTS5 database is a disposable, rebuildable hot
cache. This script never writes .agents/ or any canonical source; propose only
writes non-canonical staging proposals.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple

CACHE_SCHEMA_VERSION = "1"
DEFAULT_INCLUDES = (".agents/memorys/**/*.md",)
DEFAULT_TARGET = ".agents/memorys/decisions.md"
MAX_FILE_BYTES = 512 * 1024
MAX_LINES_PER_CHUNK = 60
SEARCH_LIMIT_MAX = 50

EXCLUDED_DIR_PARTS = {".git", "__pycache__", ".cache", "node_modules", ".venv", "venv"}
SECRET_FILE_NAMES = {".agents/mcp.local.json", "mcp.local.json"}
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"(?i)(?:api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}"),
]
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


class SidecarError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _json_dump(data: Any) -> None:
    sys.stdout.write(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def _error(code: str, message: str, as_json: bool) -> int:
    if as_json:
        _json_dump({"ok": False, "code": code, "message": message})
    else:
        sys.stderr.write("agents-kit memory-cache: %s: %s\n" % (code, message))
    return 2


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _cache_root(root: str, cache_dir: Optional[str]) -> str:
    if cache_dir:
        return os.path.abspath(cache_dir)
    env = os.environ.get("AGENTS_KIT_MEMORY_CACHE")
    if env:
        return os.path.abspath(env)
    return os.path.join(os.path.abspath(root), ".cache", "agents-kit", "memory")


def _cache_path(root: str, cache_dir: Optional[str]) -> str:
    return os.path.join(_cache_root(root, cache_dir), "memory.sqlite")


def _validate_rel(root_abs: str, rel: str, code: str = "PATH_ESCAPE") -> str:
    text = str(rel).replace("\\", "/").strip()
    if not text or text.startswith("/") or os.path.isabs(text) or ".." in text.split("/"):
        raise SidecarError(code, "path must stay inside project root: %s" % rel)
    parts = [p for p in text.split("/") if p and p != "."]
    if not parts:
        raise SidecarError(code, "empty relative path")
    current = root_abs
    for part in parts:
        current = os.path.join(current, part)
        if os.path.islink(current):
            raise SidecarError("SYMLINK_REJECTED", "refusing symlink path: %s" % rel)
    full = os.path.abspath(current)
    if full != root_abs and not full.startswith(root_abs + os.sep):
        raise SidecarError(code, "path escapes project root: %s" % rel)
    return "/".join(parts)


def _is_excluded(rel: str) -> bool:
    parts = rel.split("/")
    if any(part in EXCLUDED_DIR_PARTS for part in parts):
        return True
    if rel in SECRET_FILE_NAMES or os.path.basename(rel) in ("mcp.local.json", ".env"):
        return True
    if os.path.basename(rel).startswith(".env."):
        return True
    return False


def _contains_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)


def _expand_includes(root_abs: str, includes: List[str], warnings: List[str]) -> List[str]:
    rels = set()
    for pattern in includes or list(DEFAULT_INCLUDES):
        pat = str(pattern).replace("\\", "/")
        if pat.startswith("/") or os.path.isabs(pat) or ".." in pat.split("/"):
            raise SidecarError("PATH_ESCAPE", "include pattern must stay inside project root: %s" % pattern)
        full_pattern = os.path.join(root_abs, *pat.split("/"))
        for match in glob.glob(full_pattern, recursive=True):
            if not os.path.isfile(match):
                continue
            rel = os.path.relpath(match, root_abs).replace(os.sep, "/")
            if _is_excluded(rel):
                continue
            try:
                rel = _validate_rel(root_abs, rel)
            except SidecarError as exc:
                if exc.code == "SYMLINK_REJECTED":
                    warnings.append("skipped symlink: %s" % rel)
                    continue
                raise
            rels.add(rel)
    return sorted(rels)


def _read_source(root_abs: str, rel: str, warnings: List[str]) -> Optional[Tuple[str, str]]:
    full = _validate_rel(root_abs, rel)
    full_path = os.path.join(root_abs, *full.split("/"))
    try:
        if os.stat(full_path).st_size > MAX_FILE_BYTES:
            warnings.append("skipped oversized file: %s" % rel)
            return None
        with open(full_path, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        warnings.append("skipped unreadable file %s: %s" % (rel, exc))
        return None
    if b"\x00" in data:
        warnings.append("skipped binary file: %s" % rel)
        return None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        warnings.append("skipped non-UTF-8 file: %s" % rel)
        return None
    if _contains_secret(text):
        warnings.append("skipped secret-like file: %s" % rel)
        return None
    return text, _sha256_bytes(data)


def _collect_sources(root_abs: str, includes: List[str]) -> Tuple[List[Dict[str, Any]], List[str]]:
    warnings: List[str] = []
    records: List[Dict[str, Any]] = []
    for rel in _expand_includes(root_abs, includes, warnings):
        read = _read_source(root_abs, rel, warnings)
        if read is None:
            continue
        text, digest = read
        records.append({"path": rel, "text": text, "sha256": digest})
    return records, warnings


def _source_hash(records: List[Dict[str, Any]], includes: List[str]) -> str:
    payload = {
        "includes": list(includes or list(DEFAULT_INCLUDES)),
        "sources": [[r["path"], r["sha256"]] for r in records],
    }
    return _sha256_bytes(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def _chunk_markdown(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    rel = record["path"]
    text = record["text"]
    digest = record["sha256"]
    lines = text.splitlines()
    start_idx = 0
    if lines and lines[0].strip() == "---":
        try:
            start_idx = lines.index("---", 1) + 1
        except ValueError:
            start_idx = 0
    first_h1 = ""
    for line in lines:
        match = HEADING_RE.match(line)
        if match and len(match.group(1)) == 1:
            first_h1 = match.group(2).strip()
            break
    title = first_h1 or os.path.splitext(os.path.basename(rel))[0].replace("-", " ")
    sections: List[Tuple[str, int, List[str]]] = []
    cur_heading = ""
    cur_start = start_idx + 1
    cur_lines: List[str] = []
    for idx in range(start_idx, len(lines)):
        line = lines[idx]
        match = HEADING_RE.match(line)
        if match:
            if any(part.strip() for part in cur_lines):
                sections.append((cur_heading, cur_start, cur_lines))
            cur_heading = match.group(2).strip()
            cur_start = idx + 1
            cur_lines = [line]
        else:
            cur_lines.append(line)
    if any(part.strip() for part in cur_lines):
        sections.append((cur_heading, cur_start, cur_lines))
    chunks: List[Dict[str, Any]] = []
    for heading, section_start, section_lines in sections:
        offset = 0
        while offset < len(section_lines):
            part = section_lines[offset: offset + MAX_LINES_PER_CHUNK]
            if any(line.strip() for line in part):
                start_line = section_start + offset
                end_line = start_line + len(part) - 1
                chunks.append({
                    "path": rel,
                    "title": title,
                    "heading": heading,
                    "start_line": start_line,
                    "end_line": end_line,
                    "sha256": digest,
                    "body": "\n".join(part),
                })
            offset += MAX_LINES_PER_CHUNK
    return chunks


def _probe_fts5() -> Tuple[bool, bool]:
    conn = sqlite3.connect(":memory:")
    fts5 = False
    trigram = False
    try:
        conn.execute("CREATE VIRTUAL TABLE fts_probe USING fts5(x)")
        fts5 = True
    except sqlite3.Error:
        fts5 = False
    if fts5:
        try:
            conn.execute("CREATE VIRTUAL TABLE trigram_probe USING fts5(x, tokenize='trigram')")
            trigram = True
        except sqlite3.Error:
            trigram = False
    conn.close()
    return fts5, trigram


def _require_fts5() -> Tuple[bool, bool]:
    fts5, trigram = _probe_fts5()
    if not fts5:
        raise SidecarError(
            "FTS5_UNAVAILABLE",
            "this Python's SQLite does not provide FTS5; fall back to grep/read Markdown or use an external memory engine such as ReMe",
        )
    return fts5, trigram


def _acquire_lock(cache_dir: str) -> str:
    os.makedirs(cache_dir, exist_ok=True)
    lock_path = os.path.join(cache_dir, "memory.sqlite.lock")
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        raise SidecarError("CACHE_BUSY", "cache rebuild already in progress (remove stale lock: %s)" % lock_path)
    except OSError as exc:
        raise SidecarError("CACHE_IO_ERROR", "cannot create cache lock: %s" % exc)
    try:
        os.write(fd, ("pid=%d\n" % os.getpid()).encode("ascii"))
    finally:
        os.close(fd)
    return lock_path


def _release_lock(lock_path: str) -> None:
    try:
        os.unlink(lock_path)
    except OSError:
        pass


def _connect_cache(path: str, read_only: bool = False) -> sqlite3.Connection:
    if not os.path.isfile(path):
        raise SidecarError("CACHE_MISSING", "cache not found: %s (run memory-cache.py index)" % path)
    try:
        if read_only:
            uri = "file:" + path.replace("?", "%3f") + "?mode=ro"
            return sqlite3.connect(uri, uri=True)
        return sqlite3.connect(path)
    except sqlite3.Error as exc:
        raise SidecarError("CACHE_CORRUPT", "cannot open cache: %s" % exc)


def _read_meta(conn: sqlite3.Connection) -> Dict[str, str]:
    try:
        rows = conn.execute("SELECT key, value FROM meta").fetchall()
    except sqlite3.Error as exc:
        raise SidecarError("CACHE_CORRUPT", "cache has no valid meta table: %s" % exc)
    return {str(k): str(v) for k, v in rows}


def _cache_includes(meta: Dict[str, str]) -> List[str]:
    try:
        value = json.loads(meta.get("includes") or "[]")
        if isinstance(value, list) and all(isinstance(x, str) for x in value):
            return value
    except ValueError:
        pass
    return list(DEFAULT_INCLUDES)


def _check_cache_schema(meta: Dict[str, str]) -> None:
    if meta.get("schema_version") != CACHE_SCHEMA_VERSION:
        raise SidecarError(
            "CACHE_SCHEMA_MISMATCH",
            "cache schema %r != supported %s; run memory-cache.py rebuild"
            % (meta.get("schema_version"), CACHE_SCHEMA_VERSION),
        )


def _is_stale(root_abs: str, meta: Dict[str, str], includes: List[str]) -> Tuple[bool, List[str]]:
    records, warnings = _collect_sources(root_abs, includes)
    current = _source_hash(records, includes)
    return meta.get("source_hash") != current, warnings


def _build_index(root_abs: str, includes: List[str], cache_dir: Optional[str]) -> Dict[str, Any]:
    fts5, trigram = _require_fts5()
    records, warnings = _collect_sources(root_abs, includes)
    chunks: List[Dict[str, Any]] = []
    for record in records:
        chunks.extend(_chunk_markdown(record))
    cache_root = _cache_root(root_abs, cache_dir)
    cache_path = os.path.join(cache_root, "memory.sqlite")
    lock_path = _acquire_lock(cache_root)
    tmp_path = os.path.join(cache_root, "memory.sqlite.tmp.%d" % os.getpid())
    try:
        for leftover in (tmp_path, tmp_path + "-journal"):
            if os.path.exists(leftover):
                os.unlink(leftover)
        conn = sqlite3.connect(tmp_path)
        try:
            conn.executescript(
                """
                CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE chunks (
                    id INTEGER PRIMARY KEY,
                    path TEXT NOT NULL,
                    title TEXT NOT NULL,
                    heading TEXT NOT NULL,
                    start_line INTEGER NOT NULL,
                    end_line INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    body TEXT NOT NULL
                );
                CREATE VIRTUAL TABLE chunks_fts USING fts5(
                    path, title, heading, body,
                    content='chunks', content_rowid='id',
                    tokenize='unicode61 remove_diacritics 2'
                );
                """
            )
            if trigram:
                conn.execute(
                    "CREATE VIRTUAL TABLE chunks_trigram USING fts5("
                    "path, title, heading, body, content='chunks', content_rowid='id', tokenize='trigram')"
                )
            for chunk in chunks:
                conn.execute(
                    "INSERT INTO chunks(path, title, heading, start_line, end_line, sha256, body) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        chunk["path"], chunk["title"], chunk["heading"],
                        chunk["start_line"], chunk["end_line"], chunk["sha256"], chunk["body"],
                    ),
                )
            conn.execute(
                "INSERT INTO chunks_fts(rowid, path, title, heading, body) "
                "SELECT id, path, title, heading, body FROM chunks"
            )
            if trigram:
                conn.execute(
                    "INSERT INTO chunks_trigram(rowid, path, title, heading, body) "
                    "SELECT id, path, title, heading, body FROM chunks"
                )
            meta = {
                "schema_version": CACHE_SCHEMA_VERSION,
                "source_hash": _source_hash(records, includes),
                "source_count": str(len(records)),
                "chunk_count": str(len(chunks)),
                "includes": json.dumps(list(includes or list(DEFAULT_INCLUDES)), ensure_ascii=False, sort_keys=True),
                "fts5": "1",
                "trigram": "1" if trigram else "0",
                "tokenizer": "unicode61",
            }
            for key, value in meta.items():
                conn.execute("INSERT INTO meta(key, value) VALUES (?, ?)", (key, value))
            conn.commit()
        finally:
            conn.close()
        os.replace(tmp_path, cache_path)
    finally:
        for leftover in (tmp_path, tmp_path + "-journal"):
            if os.path.exists(leftover):
                try:
                    os.unlink(leftover)
                except OSError:
                    pass
        _release_lock(lock_path)
    return {
        "ok": True,
        "backend": "sqlite-fts5",
        "cache_path": cache_path,
        "source_count": len(records),
        "chunk_count": len(chunks),
        "source_hash": _source_hash(records, includes),
        "trigram": bool(trigram),
        "rebuilt": True,
        "warnings": warnings,
    }


def _fts_tokens(query: str) -> List[str]:
    tokens = []
    for raw in query.split():
        token = raw.strip()
        if token:
            tokens.append('"' + token.replace('"', '""') + '"')
    return tokens


def _cjk_query(query: str) -> bool:
    return any(ord(ch) > 0x2E7F for ch in query)


def _excerpt(body: str, limit: int = 240) -> str:
    text = " ".join(body.split())
    if len(text) > limit:
        text = text[: limit - 3].rstrip() + "..."
    return text


def _has_trigram_table(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='chunks_trigram'"
    ).fetchone()
    return row is not None


def _search(conn: sqlite3.Connection, query: str, limit: int) -> List[Dict[str, Any]]:
    tokens = _fts_tokens(query)
    if not tokens:
        raise SidecarError("QUERY_EMPTY", "search query is empty")
    rows: List[Tuple[Any, ...]] = []
    used_trigram = False
    if _cjk_query(query) and _has_trigram_table(conn):
        try:
            match = '"' + query.strip().replace('"', '""') + '"'
            rows = conn.execute(
                "SELECT c.path, c.heading, c.start_line, c.end_line, c.sha256, c.body, "
                "bm25(chunks_trigram, 2.0, 5.0, 4.0, 1.0) AS rank "
                "FROM chunks_trigram JOIN chunks c ON c.id = chunks_trigram.rowid "
                "WHERE chunks_trigram MATCH ? ORDER BY rank ASC, c.path ASC, c.start_line ASC LIMIT ?",
                (match, limit),
            ).fetchall()
            used_trigram = True
        except sqlite3.Error:
            rows = []
    if not rows and _cjk_query(query):
        like = "%" + query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        rows = conn.execute(
            "SELECT path, heading, start_line, end_line, sha256, body, 0.0 AS rank "
            "FROM chunks WHERE body LIKE ? ESCAPE '\\' OR heading LIKE ? ESCAPE '\\' "
            "OR title LIKE ? ESCAPE '\\' OR path LIKE ? ESCAPE '\\' "
            "ORDER BY path ASC, start_line ASC LIMIT ?",
            (like, like, like, like, limit),
        ).fetchall()
    if not rows:
        match = " ".join(tokens)
        try:
            rows = conn.execute(
                "SELECT c.path, c.heading, c.start_line, c.end_line, c.sha256, c.body, "
                "bm25(chunks_fts, 2.0, 5.0, 4.0, 1.0) AS rank "
                "FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
                "WHERE chunks_fts MATCH ? ORDER BY rank ASC, c.path ASC, c.start_line ASC LIMIT ?",
                (match, limit),
            ).fetchall()
        except sqlite3.Error:
            rows = []
    if not rows and _has_trigram_table(conn) and len(query.strip()) >= 3 and not used_trigram:
        try:
            match = '"' + query.strip().replace('"', '""') + '"'
            rows = conn.execute(
                "SELECT c.path, c.heading, c.start_line, c.end_line, c.sha256, c.body, "
                "bm25(chunks_trigram, 2.0, 5.0, 4.0, 1.0) AS rank "
                "FROM chunks_trigram JOIN chunks c ON c.id = chunks_trigram.rowid "
                "WHERE chunks_trigram MATCH ? ORDER BY rank ASC, c.path ASC, c.start_line ASC LIMIT ?",
                (match, limit),
            ).fetchall()
        except sqlite3.Error:
            rows = []
    results = []
    for path, heading, start_line, end_line, digest, body, rank in rows:
        results.append({
            "path": path,
            "heading": heading,
            "start_line": int(start_line),
            "end_line": int(end_line),
            "sha256": digest,
            "score": round(float(rank), 6),
            "excerpt": _excerpt(body),
        })
    return results


def _cmd_index(root_abs: str, includes: List[str], cache_dir: Optional[str], as_json: bool) -> int:
    data = _build_index(root_abs, includes, cache_dir)
    if as_json:
        _json_dump(data)
    else:
        sys.stdout.write(
            "indexed %d source file(s), %d chunk(s) -> %s\n"
            % (data["source_count"], data["chunk_count"], data["cache_path"])
        )
        for warning in data.get("warnings") or []:
            sys.stderr.write("warning: %s\n" % warning)
    return 0


def _cmd_search(
    root_abs: str,
    cache_dir: Optional[str],
    query: str,
    limit: int,
    includes_override: Optional[List[str]],
    as_json: bool,
) -> int:
    _require_fts5()
    cache_path = _cache_path(root_abs, cache_dir)
    conn = _connect_cache(cache_path, read_only=True)
    try:
        meta = _read_meta(conn)
        _check_cache_schema(meta)
        includes = includes_override if includes_override is not None else _cache_includes(meta)
        stale, warnings = _is_stale(root_abs, meta, includes)
        limit = max(1, min(int(limit), SEARCH_LIMIT_MAX))
        results = _search(conn, query, limit)
    finally:
        conn.close()
    data = {
        "ok": True,
        "query": query,
        "backend": "sqlite-fts5",
        "cache_path": cache_path,
        "stale": bool(stale),
        "results": results,
        "warnings": warnings if stale else [],
    }
    if as_json:
        _json_dump(data)
    else:
        for item in results:
            heading = ("# " + item["heading"]) if item["heading"] else ""
            sys.stdout.write(
                "%s:%d-%d %s\n  %s\n"
                % (item["path"], item["start_line"], item["end_line"], heading, item["excerpt"])
            )
        if stale:
            sys.stderr.write("warning: hot cache is stale; run memory-cache.py rebuild\n")
    return 0


def _cmd_context(
    root_abs: str,
    rel_path: str,
    start: Optional[int],
    end: Optional[int],
    as_json: bool,
) -> int:
    rel = _validate_rel(root_abs, rel_path)
    if _is_excluded(rel):
        raise SidecarError("FILE_EXCLUDED", "file is excluded from memory indexing: %s" % rel)
    full = os.path.join(root_abs, *rel.split("/"))
    if not os.path.isfile(full):
        raise SidecarError("FILE_MISSING", "source file not found: %s" % rel)
    try:
        with open(full, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        raise SidecarError("FILE_UNREADABLE", "cannot read %s: %s" % (rel, exc))
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise SidecarError("FILE_UNREADABLE", "source is not UTF-8: %s" % rel)
    lines = text.splitlines()
    start_line = int(start) if start is not None else 1
    end_line = int(end) if end is not None else len(lines)
    if start_line < 1 or end_line < start_line or start_line > max(len(lines), 1):
        raise SidecarError("RANGE_INVALID", "invalid line range %s-%s" % (start_line, end_line))
    end_line = min(end_line, max(len(lines), 1))
    heading = ""
    for idx in range(min(start_line, len(lines))):
        match = HEADING_RE.match(lines[idx])
        if match:
            heading = match.group(2).strip()
    selected = lines[start_line - 1:end_line]
    data_out = {
        "ok": True,
        "path": rel,
        "heading": heading,
        "start_line": start_line,
        "end_line": end_line,
        "sha256": _sha256_bytes(data),
        "text": "\n".join(selected),
    }
    if as_json:
        _json_dump(data_out)
    else:
        sys.stdout.write("--- %s:%d-%d ---\n%s\n" % (rel, start_line, end_line, data_out["text"]))
    return 0


def _cmd_status(
    root_abs: str,
    cache_dir: Optional[str],
    includes_override: Optional[List[str]],
    as_json: bool,
) -> int:
    fts5, trigram = _probe_fts5()
    cache_path = _cache_path(root_abs, cache_dir)
    data: Dict[str, Any] = {
        "ok": True,
        "backend": "sqlite-fts5",
        "cache_path": cache_path,
        "cache_exists": os.path.isfile(cache_path),
        "schema_version": int(CACHE_SCHEMA_VERSION),
        "fts5": bool(fts5),
        "trigram": bool(trigram),
        "stale": True,
        "source_count": 0,
        "chunk_count": 0,
        "includes": list(includes_override if includes_override is not None else DEFAULT_INCLUDES),
    }
    if data["cache_exists"]:
        conn = _connect_cache(cache_path, read_only=True)
        try:
            meta = _read_meta(conn)
            _check_cache_schema(meta)
            includes = includes_override if includes_override is not None else _cache_includes(meta)
            stale, warnings = _is_stale(root_abs, meta, includes)
            data.update({
                "stale": bool(stale),
                "source_count": int(meta.get("source_count") or 0),
                "chunk_count": int(meta.get("chunk_count") or 0),
                "includes": includes,
                "indexed_source_hash": meta.get("source_hash"),
                "meta_trigram": meta.get("trigram") == "1",
                "warnings": warnings if stale else [],
            })
        finally:
            conn.close()
    else:
        records, warnings = _collect_sources(root_abs, data["includes"])
        data.update({"source_count": len(records), "warnings": warnings})
    if as_json:
        _json_dump(data)
    else:
        sys.stdout.write(
            "cache=%s exists=%s stale=%s sources=%d chunks=%d fts5=%s trigram=%s\n"
            % (
                data["cache_path"], data["cache_exists"], data["stale"],
                data["source_count"], data["chunk_count"], data["fts5"], data["trigram"],
            )
        )
        if not data["fts5"]:
            sys.stderr.write("warning: FTS5 unavailable; fall back to grep/read Markdown or use an external memory engine\n")
    return 0


def _cmd_propose(
    root_abs: str,
    cache_dir: Optional[str],
    staging_dir: Optional[str],
    kind: str,
    target: str,
    title: str,
    body: str,
    evidence: List[str],
    as_json: bool,
) -> int:
    if not title.strip() or not body.strip():
        raise SidecarError("PROPOSE_EMPTY", "proposal requires non-empty --title and --body/--body-file")
    target_rel = _validate_rel(root_abs, target or DEFAULT_TARGET)
    if not target_rel.startswith(".agents/memorys/") or not target_rel.endswith(".md"):
        raise SidecarError("PROPOSE_TARGET_INVALID", "--target must be a Markdown file under .agents/memorys/")
    proposal = {
        "schema": 1,
        "kind": kind,
        "target": target_rel,
        "title": title.strip(),
        "body": body,
        "evidence": list(evidence),
        "status": "draft",
    }
    canonical = json.dumps(proposal, ensure_ascii=False, sort_keys=True).encode("utf-8")
    proposal_id = "mem-" + _sha256_bytes(canonical)[:12]
    proposal["id"] = proposal_id
    stage_root = os.path.abspath(staging_dir) if staging_dir else os.path.join(_cache_root(root_abs, cache_dir), "staging")
    os.makedirs(stage_root, exist_ok=True)
    out_path = os.path.join(stage_root, proposal_id + ".json")
    text = json.dumps(proposal, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    written = False
    if os.path.isfile(out_path):
        try:
            with open(out_path, encoding="utf-8") as handle:
                existing = handle.read()
        except OSError:
            existing = None
        if existing != text:
            raise SidecarError("STAGING_CONFLICT", "staging file already exists with different content: %s" % out_path)
    else:
        fd, tmp = None, None
        import tempfile
        fd, tmp = tempfile.mkstemp(prefix=".agents-kit-memory-", suffix=".tmp", dir=stage_root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
            os.chmod(tmp, 0o644)
            os.replace(tmp, out_path)
            written = True
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
    data = {
        "ok": True,
        "proposal_id": proposal_id,
        "path": out_path,
        "staging_dir": stage_root,
        "status": "draft",
        "target": target_rel,
        "kind": kind,
        "written": written,
    }
    if as_json:
        _json_dump(data)
    else:
        sys.stdout.write("%s %s -> %s\n" % ("wrote proposal" if written else "proposal exists:", proposal_id, out_path))
    return 0


def _add_common(parser: argparse.ArgumentParser, suppress: bool) -> None:
    default = argparse.SUPPRESS if suppress else None
    parser.add_argument("--root", default=default, help="project root directory (default: cwd)")
    parser.add_argument("--cache-dir", dest="cache_dir", default=default, help="hot cache directory (or AGENTS_KIT_MEMORY_CACHE)")
    parser.add_argument("--include", action="append", default=argparse.SUPPRESS if suppress else None,
                        help="relative file/glob to index (repeatable; default: .agents/memorys/**/*.md)")
    parser.add_argument("--json", dest="as_json", action="store_true", default=argparse.SUPPRESS if suppress else False,
                        help="output JSON")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="memory-cache.py",
        description="Optional disposable SQLite FTS5 hot-cache sidecar for AgentsKit cold Markdown memory.",
    )
    _add_common(parser, False)
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    def action(name: str, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text, description=help_text)
        _add_common(p, True)
        return p

    action("index", "build or refresh the hot cache from cold Markdown sources")
    action("rebuild", "rebuild the hot cache from cold Markdown sources")
    p_search = action("search", "search the hot cache (read-only)")
    p_search.add_argument("--query", required=True, help="search query")
    p_search.add_argument("--limit", type=int, default=8, help="maximum results (1-50)")

    p_context = action("context", "read a cited line range from a cold Markdown source")
    p_context.add_argument("--path", required=True, help="project-relative source path")
    p_context.add_argument("--start", type=int, default=None, help="1-based start line")
    p_context.add_argument("--end", type=int, default=None, help="1-based inclusive end line")

    action("status", "show cache existence, schema and stale status (read-only)")

    p_propose = action("propose", "write a non-canonical staging proposal (never writes .agents/)")
    p_propose.add_argument("--kind", default="fact", help="memory kind (fact/decision/pitfall/update)")
    p_propose.add_argument("--target", default=DEFAULT_TARGET, help="target .agents/memorys/*.md file")
    p_propose.add_argument("--title", required=True, help="proposal title")
    p_propose.add_argument("--body", default=None, help="proposal body text")
    p_propose.add_argument("--body-file", default=None, help="read proposal body from file")
    p_propose.add_argument("--evidence", action="append", default=None, help="source/evidence reference (repeatable)")
    p_propose.add_argument("--staging-dir", dest="staging_dir", default=None, help="staging directory (default: <cache>/staging)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = getattr(args, "command", None)
    if not command:
        parser.print_help()
        return 2
    as_json = bool(getattr(args, "as_json", False))
    root = os.path.abspath(getattr(args, "root", None) or os.getcwd())
    if not os.path.isdir(root):
        return _error("ROOT_NOT_FOUND", "root directory does not exist: %s" % root, as_json)
    cache_dir = getattr(args, "cache_dir", None)
    includes = getattr(args, "include", None)
    try:
        if command in ("index", "rebuild"):
            return _cmd_index(root, list(includes or DEFAULT_INCLUDES), cache_dir, as_json)
        if command == "search":
            return _cmd_search(root, cache_dir, args.query, args.limit, includes, as_json)
        if command == "context":
            return _cmd_context(root, args.path, args.start, args.end, as_json)
        if command == "status":
            return _cmd_status(root, cache_dir, includes, as_json)
        if command == "propose":
            body = args.body
            if args.body_file:
                try:
                    with open(args.body_file, encoding="utf-8") as handle:
                        body = handle.read()
                except OSError as exc:
                    raise SidecarError("BODY_FILE_UNREADABLE", "cannot read --body-file: %s" % exc)
            return _cmd_propose(
                root, cache_dir, args.staging_dir, args.kind, args.target,
                args.title, body or "", list(args.evidence or []), as_json,
            )
    except SidecarError as exc:
        return _error(exc.code, exc.message, as_json)
    except sqlite3.Error as exc:
        return _error("SQLITE_ERROR", str(exc), as_json)
    except OSError as exc:
        return _error("IO_ERROR", str(exc), as_json)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
