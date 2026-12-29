#!/usr/bin/env python3
"""Check relative links, anchors, EN/zh-CN mirror parity and Markdown style (stdlib only)."""

from __future__ import annotations

import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__", "dist", "build", ".venv", "venv", ".pixi", ".serena", ".cache"}
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^```.*?^```[^\n]*$", re.S | re.M)
ROOT_MIRRORS = {
    "README.md": "README.zh-CN.md",
    "README.zh-CN.md": "README.md",
    "MANUAL.md": "MANUAL.zh-CN.md",
    "MANUAL.zh-CN.md": "MANUAL.md",
    "PROTOCOL.md": "PROTOCOL.zh-CN.md",
    "PROTOCOL.zh-CN.md": "PROTOCOL.md",
    "AGENTS.md": "AGENTS.zh-CN.md",
    "AGENTS.zh-CN.md": "AGENTS.md",
    "CONSTRAINTS.md": "CONSTRAINTS.zh-CN.md",
    "CONSTRAINTS.zh-CN.md": "CONSTRAINTS.md",
    "CONTRIBUTING.md": "CONTRIBUTING.zh-CN.md",
    "CONTRIBUTING.zh-CN.md": "CONTRIBUTING.md",
}


def _mirror_rel(rel: str):
    if rel in ROOT_MIRRORS:
        return ROOT_MIRRORS[rel]
    if rel.startswith("docs/zh-CN/"):
        return "docs/" + rel[len("docs/zh-CN/"):]
    if rel.startswith("docs/"):
        return "docs/zh-CN/" + rel[len("docs/"):]
    return None


def _doc_stats(text: str):
    stripped = FENCE_RE.sub("", text)
    headings = len(re.findall(r"^#{1,4}\s+", stripped, re.M))
    fences = len(re.findall(r"^```", text, re.M))
    tables = len(re.findall(r"^\|.*\|$", stripped, re.M))
    return (headings, fences, tables)


def _slug(heading: str) -> str:
    text = heading.strip().lower()
    text = re.sub(r"[^\w\u4e00-\u9fff\- ]", "", text)
    return text.replace(" ", "-")


def _anchors_for(text: str):
    stripped = FENCE_RE.sub("", text)
    return {_slug(m.group(1)) for m in re.finditer(r"^#{1,6}\s+(.*)$", stripped, re.M)}


STALE_CLAIMS = (
    (re.compile(r"planned[^\n]*--worktrees", re.I), "STALE_WORKTREES"),
    (re.compile(r"计划中的[^\n]*--worktrees", re.I), "STALE_WORKTREES"),
    (re.compile(r"Pack `upgrade`/3-way merge remains roadmap work"), "STALE_UPGRADE"),
    (re.compile(r"`upgrade`/3-way merge remains pending"), "STALE_UPGRADE"),
    (re.compile(r"packs/`? continues as the single authoring source"), "STALE_SINGLE_SOURCE"),
    (re.compile(r"Only a released `init/adopt/upgrade/packs install` may write"), "STALE_LOCK_WRITER"),
    (
        re.compile(r"`?init`?/`?sync`?[^\n]{0,120}(?:offline[/ ](?:and )?read-only|离线只读)"),
        "STALE_INIT_SYNC_READONLY",
    ),
    (re.compile(r"unimplemented placeholder command"), "STALE_PLACEHOLDER"),
    (re.compile(r"remain placeholders"), "STALE_PLACEHOLDER"),
    (re.compile(r"Unimplemented CLI flags"), "STALE_ADR0013"),
    (re.compile(r"First pilot repo"), "STALE_PILOT"),
    (re.compile(r"Independent pack versions / pack upgrade"), "STALE_PACK_UPGRADE"),
    (re.compile(r"pack 独立版本/pack 升级"), "STALE_PACK_UPGRADE"),
)
HISTORICAL_STALE_SKIP = {"CHANGELOG.md", "CHANGELOG.zh-CN.md"}


def _style_checks(rel: str, text: str):
    issues = []
    in_code = False
    fence_line = 0
    table_active = False
    table_gap = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.rstrip() != line:
            issues.append(("TRAILING_WS", rel, lineno))
        stripped = line.strip()
        if stripped.startswith("```"):
            if not in_code:
                in_code = True
                fence_line = lineno
                if re.match(r"^```\s*$", stripped):
                    issues.append(("BARE_FENCE", rel, lineno))
            else:
                in_code = False
            table_active = False
            table_gap = False
            continue
        if in_code:
            continue
        is_table = line.startswith("|") and line.endswith("|")
        if not stripped:
            if table_active:
                table_gap = True
                table_active = False
            continue
        if is_table:
            if table_gap:
                issues.append(("TABLE_SPLIT", rel, lineno))
                table_gap = False
            table_active = True
            for span in re.findall(r"`[^`]*`", line):
                if re.search(r"(?<!\\)\|", span):
                    issues.append(("TABLE_PIPE", rel, lineno))
                    break
        else:
            table_active = False
            table_gap = False
        if rel not in HISTORICAL_STALE_SKIP:
            for pattern, code in STALE_CLAIMS:
                if pattern.search(line):
                    issues.append((code, rel, lineno))
                    break
    if in_code:
        issues.append(("UNBALANCED_FENCE", rel, fence_line))
    return issues


def main() -> int:
    bad = []
    anchor_bad = []
    parity_bad = []
    style_bad = []
    checked = 0
    checked_mirrors = 0
    files = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.endswith(".md"):
                files.append(os.path.join(dirpath, name))
    texts = {}
    for path in files:
        with open(path, encoding="utf-8") as handle:
            texts[path] = handle.read()
    rel_by_path = {path: os.path.relpath(path, ROOT).replace(os.sep, "/") for path in files}
    anchors_by_rel = {rel_by_path[path]: _anchors_for(text) for path, text in texts.items()}
    for path in files:
        text = texts[path]
        rel = rel_by_path[path]
        style_bad.extend(_style_checks(rel, text))
        no_code = re.sub(r"```.*?```", "", text, flags=re.S)
        for match in LINK_RE.finditer(no_code):
            raw = match.group(1).strip()
            if raw.startswith("<") and raw.endswith(">"):
                raw = raw[1:-1]
            if raw.startswith(("http://", "https://", "mailto:")):
                continue
            if "#" in raw:
                target, anchor = raw.split("#", 1)
                target = target.strip()
            else:
                target, anchor = raw, ""
            if not target and not anchor:
                continue
            if target:
                checked += 1
                dest = os.path.normpath(os.path.join(os.path.dirname(path), target))
                if not os.path.exists(dest):
                    bad.append((rel, raw))
                    continue
            else:
                dest = path
            if anchor and os.path.isfile(dest) and dest.endswith(".md"):
                dest_rel = os.path.relpath(dest, ROOT).replace(os.sep, "/")
                wanted = urllib.parse.unquote(anchor).strip().lower()
                if dest_rel in anchors_by_rel and wanted not in anchors_by_rel[dest_rel]:
                    anchor_bad.append((rel, raw))
    rels = sorted(rel_by_path.values())
    seen_pairs = set()
    for rel in rels:
        mirror = _mirror_rel(rel)
        if not mirror:
            continue
        key = tuple(sorted((rel, mirror)))
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        en_rel, zh_rel = key
        en_path = os.path.join(ROOT, *en_rel.split("/"))
        zh_path = os.path.join(ROOT, *zh_rel.split("/"))
        if not os.path.isfile(en_path) or not os.path.isfile(zh_path):
            parity_bad.append(("MISSING_MIRROR", en_rel, zh_rel))
            continue
        checked_mirrors += 1
        if _doc_stats(texts[en_path]) != _doc_stats(texts[zh_path]):
            parity_bad.append(("STRUCTURE_DIFF", en_rel, zh_rel))
    print("checked_links=%d files=%d checked_mirrors=%d" % (checked, len(files), checked_mirrors))
    if bad:
        for path, target in bad:
            sys.stderr.write("BROKEN %s -> %s\n" % (path, target))
    if anchor_bad:
        for path, target in anchor_bad:
            sys.stderr.write("BROKEN_ANCHOR %s -> %s\n" % (path, target))
    if parity_bad:
        for code, en_rel, zh_rel in parity_bad:
            sys.stderr.write("%s %s <-> %s\n" % (code, en_rel, zh_rel))
    if style_bad:
        for code, rel, lineno in style_bad:
            sys.stderr.write("STYLE %s %s:%d\n" % (code, rel, lineno))
    if bad or anchor_bad or parity_bad or style_bad:
        return 1
    print("RELATIVE_LINKS_OK")
    print("DOC_PARITY_OK")
    print("DOC_STYLE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
