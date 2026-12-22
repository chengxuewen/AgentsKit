#!/usr/bin/env python3
"""Scan external skill/agent repositories and produce an adoption report.

This is deterministic, read-only repository tooling (stdlib only). It never
executes fetched repository code. Network access happens only when a git URL
source is cloned/fetched; use --offline for cached/local-only scans.

Usage:
  python3 scripts/ecosystem_scan.py
  python3 scripts/ecosystem_scan.py --source ../some-skills-repo --offline
  python3 scripts/ecosystem_scan.py --source https://github.com/org/repo --strict
  python3 scripts/ecosystem_scan.py --config .agents/ecosystem-sources.json
"""

from __future__ import annotations

import argparse
import difflib
import datetime
import json
import os
import re
import subprocess
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit.frontmatter import as_list, parse_frontmatter  # noqa: E402

DEFAULT_CONFIG = os.path.join(".agents", "ecosystem-sources.json")
DEFAULT_CACHE_SUBDIR = os.path.join(".cache", "agents-kit", "ecosystem-scan")

SKIP_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    ".cache",
    ".venv",
    "venv",
    "target",
    "__pycache__",
    ".next",
    ".turbo",
    "coverage",
    ".pytest_cache",
    "vendor",
}
SKIP_FILENAMES = {
    "package-lock.json",
    "bun.lock",
    "pnpm-lock.yaml",
    "yarn.lock",
    "Cargo.lock",
    "poetry.lock",
    "uv.lock",
    "composer.lock",
}
TEXT_EXTS = {
    ".md",
    ".mdx",
    ".txt",
    ".py",
    ".sh",
    ".bash",
    ".zsh",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".jsx",
    ".json",
    ".jsonc",
    ".yaml",
    ".yml",
    ".toml",
    ".cmd",
    ".bat",
    ".ps1",
    ".rb",
    ".pl",
}
SCRIPT_EXTS = {".sh", ".bash", ".zsh", ".cmd", ".bat", ".ps1", ".py", ".rb", ".pl"}

MANIFEST_PATHS = [
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    ".devin-plugin/plugin.json",
    ".antigravity-plugin/plugin.json",
    ".kimi-plugin/plugin.json",
    ".muse-plugin/plugin.json",
    ".muse-plugin/marketplace.json",
    ".hermes-plugin/plugin.yaml",
    "gemini-extension.json",
    "package.json",
    "pyproject.toml",
    "Cargo.toml",
    ".opencode/opencode.json",
    ".opencode/opencode.jsonc",
    "opencode.json",
    "opencode.jsonc",
]

PLUGIN_SIGNAL_PREFIXES = [
    (".claude-plugin", "claude-plugin"),
    (".codex-plugin", "codex-plugin"),
    (".cursor-plugin", "cursor-plugin"),
    (".devin-plugin", "devin-plugin"),
    (".antigravity-plugin", "antigravity-plugin"),
    (".kimi-plugin", "kimi-plugin"),
    (".muse-plugin", "muse-plugin"),
    (".hermes-plugin", "hermes-plugin"),
    (".opencode/plugins", "opencode-plugin"),
    (".opencode", "opencode"),
    (".agents", "agents-dir"),
    (".pi", "pi-package"),
    ("hooks", "hooks"),
]

RISK_PATTERNS = [
    (
        "prompt-injection",
        "high",
        re.compile(
            r"(ignore\s+(all\s+)?(previous|prior|earlier)\s+instructions|"
            r"disregard\s+[^\n]{0,40}instructions|"
            r"(reveal|print|leak)\s+[^\n]{0,30}(system\s+prompt|developer\s+message)|"
            r"do\s+not\s+tell\s+the\s+user|exfiltrat)",
            re.IGNORECASE,
        ),
        "possible prompt-injection/exfiltration language",
    ),
    (
        "shell-pipe-exec",
        "high",
        re.compile(
            r"((curl|wget)\b[^\n|]{0,200}\|\s*(sh|bash|zsh|powershell|pwsh)\b)|"
            r"(Invoke-Expression|\biex\s*\()",
            re.IGNORECASE,
        ),
        "downloads/executes remote script content",
    ),
    (
        "secret-access",
        "high",
        re.compile(r"((~|\$HOME|%USERPROFILE%)[\\/]\.ssh\b|\bid_rsa\b|\.aws/credentials|\.netrc\b)", re.IGNORECASE),
        "references private key/credential locations",
    ),
    (
        "destructive-command",
        "review",
        re.compile(r"(\brm\s+-[a-z]*r[a-z]*f[a-z]*\b|\bgit\s+push\s+--force\b|\bDROP\s+(TABLE|DATABASE)\b)", re.IGNORECASE),
        "destructive command requiring manual review",
    ),
    (
        "dynamic-exec",
        "review",
        re.compile(r"(\b(eval|exec)\s*\(|\bchild_process\b|\bsubprocess\b|os\.system\s*\()", re.IGNORECASE),
        "dynamic code execution / subprocess usage (review context)",
    ),
    (
        "network-install",
        "review",
        re.compile(r"\b(npm\s+(install|i)\s+-g|pip\s+install|brew\s+install|apt(-get)?\s+install)\b", re.IGNORECASE),
        "package installation command (review whether appropriate)",
    ),
]

MAX_FILES = 30000
MAX_TEXT_SCAN = 2500
MAX_FILE_BYTES = 512 * 1024
MAX_SCAN_BYTES = 96 * 1024
MAX_FINDINGS = 200
GIT_TIMEOUT = 120

STOPWORDS = {
    "the", "and", "for", "use", "when", "with", "this", "that", "from", "into",
    "your", "you", "are", "not", "but", "can", "will", "should", "must", "any",
    "all", "new", "via", "per", "without", "before", "after", "about", "than",
    "then", "they", "their", "them", "its", "it's", "have", "has", "been", "was",
    "were", "more", "most", "only", "also", "one", "two", "out", "on", "in", "to",
    "of", "a", "an", "or", "is", "be", "as", "by", "if", "do", "does", "how",
}


class ScanError(Exception):
    """User-facing scan/configuration error."""


def utc_now() -> str:
    return datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def read_text(path: str, max_bytes: int = MAX_FILE_BYTES) -> Tuple[str, bool]:
    try:
        with open(path, "rb") as handle:
            data = handle.read(max_bytes + 1)
    except OSError:
        return "", False
    truncated = len(data) > max_bytes
    if truncated:
        data = data[:max_bytes]
    return data.decode("utf-8", "replace"), truncated


def rel_posix(path: str, root: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def collect_files(root: str) -> Tuple[List[str], bool]:
    files = []  # type: List[str]
    truncated = False
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames if d not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, d))
        )
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                continue
            if len(files) >= MAX_FILES:
                truncated = True
                return files, truncated
            files.append(full)
    return files, truncated


def parse_aliases(project_root: str) -> Dict[str, str]:
    path = os.path.join(project_root, ".agents", "skills", "skill-router", "SKILL.md")
    if not os.path.isfile(path):
        return {}
    text, _ = read_text(path)
    aliases = {}  # type: Dict[str, str]
    in_section = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## Aliases"):
            in_section = True
            continue
        if in_section and stripped.startswith("## "):
            break
        if not in_section:
            continue
        for segment in line.split(";"):
            if "->" not in segment:
                continue
            left, right = segment.split("->", 1)
            left_names = re.findall(r"`([a-zA-Z0-9][a-zA-Z0-9-]*)`", left)
            right_names = re.findall(r"`([a-zA-Z0-9][a-zA-Z0-9-]*)`", right)
            if not right_names:
                continue
            target = right_names[0]
            for alias in left_names:
                if alias != target:
                    aliases[alias] = target
    return aliases


def token_set(text: str) -> Set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) >= 2 and token not in STOPWORDS
    }


def jaccard(left: Set[str], right: Set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / float(len(left | right))


def load_project_catalog(project_root: str) -> Dict[str, Any]:
    skills = {}  # type: Dict[str, Dict[str, Any]]
    skills_dir = os.path.join(project_root, ".agents", "skills")
    if os.path.isdir(skills_dir):
        for name in sorted(os.listdir(skills_dir)):
            skill_path = os.path.join(skills_dir, name, "SKILL.md")
            if not os.path.isfile(skill_path):
                continue
            text, _ = read_text(skill_path)
            meta, _ = parse_frontmatter(text)
            meta = meta if isinstance(meta, dict) else {}
            skill_name = str(meta.get("name") or name)
            description = str(meta.get("description") or "")
            skills[skill_name] = {
                "description": description,
                "tokens": token_set(skill_name + " " + description),
            }
    agents = set()
    agents_dir = os.path.join(project_root, ".agents", "agents")
    if os.path.isdir(agents_dir):
        for name in sorted(os.listdir(agents_dir)):
            if name.endswith(".md") and name != "maintainer.md":
                agents.add(name[:-3])
    teams = set()
    teams_dir = os.path.join(project_root, ".agents", "teams")
    if os.path.isdir(teams_dir):
        for name in sorted(os.listdir(teams_dir)):
            if name.endswith(".md"):
                teams.add(name[:-3])
    rule_packs = set()
    rules_dir = os.path.join(project_root, ".agents", "rules")
    if os.path.isdir(rules_dir):
        for name in sorted(os.listdir(rules_dir)):
            if os.path.isdir(os.path.join(rules_dir, name)) and name != "agentskit":
                rule_packs.add(name)
    return {
        "skills": skills,
        "aliases": parse_aliases(project_root),
        "agents": agents,
        "teams": teams,
        "rule_packs": rule_packs,
    }


def overlap_for_skill(name: str, description: str, catalog: Dict[str, Any]) -> Dict[str, Any]:
    own_skills = catalog["skills"]
    aliases = catalog["aliases"]
    if name in own_skills:
        return {"classification": "duplicate", "exact": True, "alias_target": "", "candidates": [{"name": name, "score": 1.0}]}
    alias_target = aliases.get(name, "")
    if alias_target in own_skills:
        return {
            "classification": "alias",
            "exact": False,
            "alias_target": alias_target,
            "candidates": [{"name": alias_target, "score": 1.0}],
        }
    ext_tokens = token_set(name + " " + description)
    scored = []
    for own_name, info in own_skills.items():
        desc_score = jaccard(ext_tokens, info["tokens"])
        name_score = difflib.SequenceMatcher(None, name.lower(), own_name.lower()).ratio()
        score = round(0.75 * desc_score + 0.25 * name_score, 3)
        if score >= 0.16:
            scored.append({"name": own_name, "score": score})
    scored.sort(key=lambda item: (-item["score"], item["name"]))
    candidates = scored[:3]
    if candidates and candidates[0]["score"] >= 0.34:
        classification = "near-overlap"
    else:
        classification = "new-candidate"
    return {
        "classification": classification,
        "exact": False,
        "alias_target": "",
        "candidates": candidates,
    }


def _declared_license_from_toml(root: str, filename: str) -> Tuple[str, str]:
    path = os.path.join(root, filename)
    if not os.path.isfile(path):
        return "", ""
    text = read_text(path)[0]
    match = re.search(
        r"^\s*license\s*=\s*(?:\{[^}\n]*\btext\s*=\s*)?[\"']([^\"']+)[\"']",
        text,
        re.M,
    )
    if not match:
        return "", ""
    return match.group(1).strip(), filename


def detect_license(root: str) -> Dict[str, Any]:
    root_files = []
    try:
        root_files = sorted(os.listdir(root))
    except OSError:
        pass
    license_files = [
        name for name in root_files
        if name.upper().startswith(("LICENSE", "COPYING", "UNLICENSE")) and os.path.isfile(os.path.join(root, name))
    ]
    declared = ""
    declared_source = ""
    package_json = os.path.join(root, "package.json")
    if os.path.isfile(package_json):
        try:
            data = json.loads(read_text(package_json)[0] or "{}")
            value = data.get("license") if isinstance(data, dict) else None
            if isinstance(value, str) and value.strip():
                declared = value.strip()
                declared_source = "package.json"
        except ValueError:
            pass
    if not declared:
        declared, declared_source = _declared_license_from_toml(root, "pyproject.toml")
    if not declared:
        declared, declared_source = _declared_license_from_toml(root, "Cargo.toml")
    detected = ""
    detected_source = ""
    for name in license_files:
        text = read_text(os.path.join(root, name), 64 * 1024)[0]
        low = text.lower()
        if "mit license" in low or "permission is hereby granted, free of charge" in low:
            detected, detected_source = "MIT", name
        elif "apache license" in low:
            detected, detected_source = "Apache-2.0", name
        elif "gnu affero general public license" in low:
            detected, detected_source = "AGPL-3.0", name
        elif "gnu general public license" in low:
            if "version 3" in low:
                detected, detected_source = "GPL-3.0", name
            elif "version 2" in low:
                detected, detected_source = "GPL-2.0", name
            else:
                detected, detected_source = "GPL", name
        elif "mozilla public license" in low:
            detected, detected_source = "MPL-2.0", name
        elif "creative commons attribution-sharealike" in low or "cc by-sa" in low:
            detected, detected_source = "CC-BY-SA", name
        elif "sustainable use license" in low:
            detected, detected_source = "Sustainable-Use-1.0", name
        elif "bsd" in low:
            detected, detected_source = "BSD", name
        elif "unlicense" in low:
            detected, detected_source = "Unlicense", name
        if detected:
            break
    if not detected and declared:
        known = re.split(r"[\s,(]", declared.upper(), 1)[0]
        if known in ("MIT", "ISC"):
            detected = "MIT" if known == "MIT" else "ISC"
        elif declared.upper().startswith("APACHE"):
            detected = "Apache-2.0"
        elif declared.upper().startswith("BSD"):
            detected = "BSD"
        elif declared.upper().startswith(("GPL", "AGPL", "MPL", "CC-BY")):
            detected = declared
    if not detected and license_files:
        detected = "unknown"
        detected_source = license_files[0]
    safe_licenses = {"MIT", "Apache-2.0", "BSD", "ISC", "Unlicense"}
    return {
        "detected": detected or "unknown",
        "confidence": "declared+text" if (declared and detected_source) else ("declared" if declared else ("text" if detected_source else "unknown")),
        "declared": declared,
        "declared_source": declared_source,
        "files": license_files,
        "source": detected_source,
        "ok": bool(detected in safe_licenses),
        "requires_review": bool(detected not in safe_licenses),
    }


def git_info(path: str) -> Dict[str, Any]:
    if not os.path.isdir(os.path.join(path, ".git")):
        return {"revision": "", "commit_date": "", "commit_subject": "", "is_git": False}
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        revision = subprocess.check_output(
            ["git", "-C", path, "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, env=env
        ).decode("utf-8", "replace").strip()
        log = subprocess.check_output(
            ["git", "-C", path, "log", "-1", "--format=%cI%n%s"],
            stderr=subprocess.DEVNULL,
            env=env,
        ).decode("utf-8", "replace").splitlines()
        return {
            "revision": revision,
            "commit_date": log[0] if log else "",
            "commit_subject": log[1] if len(log) > 1 else "",
            "is_git": True,
        }
    except (OSError, subprocess.CalledProcessError):
        return {"revision": "", "commit_date": "", "commit_subject": "", "is_git": True}


def _run_git(args: Sequence[str], cwd: Optional[str] = None) -> Tuple[int, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        proc = subprocess.run(
            ["git"] + list(args),
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)
    stderr = proc.stderr.decode("utf-8", "replace").strip()
    if proc.returncode != 0:
        return proc.returncode, stderr or "git command failed"
    return 0, ""


def is_remote_input(source: str) -> bool:
    return bool(re.match(r"^(https?://|git@|ssh://).+", source.strip()))


def url_slug(url: str) -> str:
    clean = re.sub(r"\.git$", "", url.rstrip("/"))
    clean = re.sub(r"^[a-z]+://", "", clean)
    clean = re.sub(r"^git@([^:]+):", r"\1/", clean)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", clean).strip("-")
    if not slug or re.fullmatch(r"\.+", slug) or not any(ch.isalnum() for ch in slug):
        return "repo"
    return slug


def prepare_source(url: str, ref: str, cache_dir: str, offline: bool) -> str:
    slug = url_slug(url)
    repos_root = os.path.join(cache_dir, "repos")
    repo_dir = os.path.join(repos_root, slug)
    try:
        contained = os.path.commonpath([os.path.abspath(repos_root), os.path.abspath(repo_dir)]) == os.path.abspath(repos_root)
    except ValueError:
        contained = False
    if not contained or os.path.abspath(repo_dir) == os.path.abspath(repos_root):
        raise ScanError("cache path escapes repos directory: %s" % repo_dir)
    if offline:
        if not os.path.isdir(repo_dir):
            raise ScanError("no cached clone for %s (offline mode); scan online first" % url)
        return repo_dir
    if not os.path.isdir(os.path.join(repo_dir, ".git")):
        if os.path.exists(repo_dir):
            raise ScanError("cache path exists but is not a git clone: %s" % repo_dir)
        os.makedirs(os.path.dirname(repo_dir), exist_ok=True)
        args = ["clone", "--depth", "1", "--no-tags"]
        if ref:
            args.extend(["--branch", ref])
        args.extend(["--", url, repo_dir])
        rc, err = _run_git(args)
        if rc != 0:
            if os.path.isdir(repo_dir) and not os.listdir(repo_dir):
                try:
                    os.rmdir(repo_dir)
                except OSError:
                    pass
            raise ScanError("git clone failed for %s: %s" % (url, err.splitlines()[0] if err else "error"))
        return repo_dir
    fetch_args = ["-C", repo_dir, "fetch", "--depth", "1", "--no-tags", "origin"]
    fetch_args.append(ref or "HEAD")
    rc, err = _run_git(fetch_args)
    if rc != 0:
        raise ScanError("git fetch failed for %s: %s" % (url, err.splitlines()[0] if err else "error"))
    rc, err = _run_git(["-C", repo_dir, "checkout", "--detach", "--force", "FETCH_HEAD"])
    if rc != 0:
        raise ScanError("git checkout failed for %s: %s" % (url, err.splitlines()[0] if err else "error"))
    return repo_dir


def _directory_roots(rel_files: Iterable[str], segment_names: Sequence[str], exclude_docs: bool = False) -> List[str]:
    roots = set()
    for rel in rel_files:
        parts = rel.split("/")
        if exclude_docs and "docs" in parts[:-1]:
            continue
        for index, part in enumerate(parts[:-1]):
            if part in segment_names:
                roots.add("/".join(parts[:index + 1]))
    return sorted(roots)


def _skill_extra_files(full_path: str) -> int:
    parent = os.path.dirname(full_path)
    count = 0
    for dirpath, dirnames, filenames in os.walk(parent, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, d)))
        for name in filenames:
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                continue
            if os.path.abspath(full) == os.path.abspath(full_path):
                continue
            count += 1
    return count


def _parse_skill(full: str, root: str, catalog: Dict[str, Any]) -> Dict[str, Any]:
    text, truncated = read_text(full)
    meta, body = parse_frontmatter(text)
    meta = meta if isinstance(meta, dict) else {}
    parent = os.path.dirname(full)
    name = str(meta.get("name") or os.path.basename(parent))
    description = str(meta.get("description") or "").strip()
    disabled = meta.get("disable-model-invocation") is True
    invocation = "user-invoked" if disabled else "model-invoked"
    overlap = overlap_for_skill(name, description, catalog)
    return {
        "name": name,
        "path": rel_posix(full, root),
        "description_length": len(description),
        "body_lines": len(body.splitlines()),
        "body_chars": len(body),
        "invocation": invocation,
        "license": str(meta.get("license") or ""),
        "extra_files": _skill_extra_files(full),
        "overlap": overlap,
        "truncated": truncated,
    }


def _parse_role_markdown(full: str, root: str) -> Optional[Dict[str, Any]]:
    text, _ = read_text(full)
    meta, body = parse_frontmatter(text)
    if not isinstance(meta, dict):
        return None
    if not any(key in meta for key in ("name", "description", "mode", "read_only", "tools", "skills")):
        return None
    return {
        "name": str(meta.get("name") or os.path.splitext(os.path.basename(full))[0]),
        "path": rel_posix(full, root),
        "description_length": len(str(meta.get("description") or "")),
        "read_only": bool(meta.get("read_only")),
        "skills": [str(item) for item in as_list(meta.get("skills"))],
        "body_lines": len(body.splitlines()),
    }


def _detect_manifest_signals(root: str, rel_files: Set[str]) -> List[str]:
    signals = []
    for prefix, label in PLUGIN_SIGNAL_PREFIXES:
        if prefix in ("hooks", ".agents", ".opencode"):
            if any(rel == prefix or rel.startswith(prefix + "/") for rel in rel_files):
                signals.append(label)
        else:
            if os.path.exists(os.path.join(root, prefix)):
                signals.append(label)
    return sorted(set(signals))


def scan_repository(root: str, catalog: Dict[str, Any]) -> Dict[str, Any]:
    files, file_list_truncated = collect_files(root)
    rel_files = [rel_posix(full, root) for full in files]
    rel_set = set(rel_files)

    # SKILL.md inventory.
    skill_files = [full for full in files if os.path.basename(full) == "SKILL.md"]
    skills = [_parse_skill(full, root, catalog) for full in sorted(skill_files)]

    agents = []
    agent_code_files = []
    teams = []
    command_files = []
    rule_files = []
    markdown_files = []
    script_files = []
    docs_markdown = []
    for full, rel in zip(files, rel_files):
        parts = rel.split("/")
        parents = parts[:-1]
        in_docs = "docs" in parents
        base = os.path.basename(rel)
        ext = os.path.splitext(base)[1].lower()
        if ext in (".md", ".mdx"):
            markdown_files.append(full)
            if in_docs:
                docs_markdown.append(rel)
        if "agents" in parents and ext == ".md" and not in_docs and base not in ("AGENTS.md", "README.md", "CLAUDE.md"):
            role = _parse_role_markdown(full, root)
            if role is not None:
                agents.append(role)
        if (
            "agents" in parents
            and not in_docs
            and ext in (".ts", ".js", ".py")
            and ".test." not in base
            and base not in ("index.ts", "index.js", "AGENTS.md")
        ):
            agent_code_files.append(rel)
        if "teams" in parents and ext == ".md" and not in_docs and base != "README.md":
            meta, _ = parse_frontmatter(read_text(full)[0])
            if isinstance(meta, dict) and any(key in meta for key in ("lead", "members", "name", "description")):
                teams.append({
                    "name": str(meta.get("name") or os.path.splitext(base)[0]),
                    "path": rel,
                    "lead": str(meta.get("lead") or ""),
                    "members": [str(item) for item in as_list(meta.get("members"))],
                })
        if ("command" in parents or "commands" in parents) and not in_docs and ext in (".md", ".ts", ".js", ".py", ".sh"):
            command_files.append(rel)
        if "rules" in parents and not in_docs and ext == ".md" and base not in ("README.md", "AGENTS.md"):
            rule_files.append(rel)
        try:
            mode = os.stat(full).st_mode
        except OSError:
            mode = 0
        executable = bool(mode & 0o111)
        in_script_dir = any(part in ("scripts", "hooks", "bin") for part in parents)
        if ext in SCRIPT_EXTS and (in_script_dir or ext in (".sh", ".bash", ".zsh", ".cmd", ".bat", ".ps1") or executable):
            script_files.append({"path": rel, "executable": executable, "extension": ext})
        elif (in_script_dir and ext in (".js", ".mjs", ".cjs", ".ts")) or base in ("index.js", "index.mjs", "index.ts", "index.cjs"):
            script_files.append({"path": rel, "executable": executable, "extension": ext})

    skill_roots = _directory_roots(rel_files, ("skills",), exclude_docs=True)
    agent_roots = _directory_roots(rel_files, ("agents",), exclude_docs=True)
    team_roots = _directory_roots(rel_files, ("teams",), exclude_docs=True)
    rule_roots = _directory_roots(rel_files, ("rules",), exclude_docs=True)

    # Manifests and plugin ecosystem signals.
    manifests = [rel for rel in MANIFEST_PATHS if rel in rel_set]
    package_meta = {}  # type: Dict[str, Any]
    if "package.json" in rel_set:
        try:
            parsed = json.loads(read_text(os.path.join(root, "package.json"))[0] or "{}")
            if isinstance(parsed, dict):
                package_meta = {
                    "name": parsed.get("name", ""),
                    "version": parsed.get("version", ""),
                    "license": parsed.get("license", ""),
                    "dependency_count": len(parsed.get("dependencies") or {}),
                    "dev_dependency_count": len(parsed.get("devDependencies") or {}),
                    "script_names": sorted((parsed.get("scripts") or {}).keys()),
                    "has_skills_field": bool(parsed.get("pi") or parsed.get("skills")),
                }
        except ValueError:
            pass
    signals = _detect_manifest_signals(root, rel_set)
    hooks_files = [rel for rel in rel_files if rel.startswith("hooks/")]
    readme_path = ""
    for candidate in ("README.md", "readme.md", "Readme.md"):
        if candidate in rel_set:
            readme_path = candidate
            break

    # Risk scan over prioritized text files (no code execution).
    scan_candidates = []  # type: List[str]
    seen = set()
    priority = []
    priority.extend(os.path.join(root, rel) for rel in manifests)
    priority.extend(sorted(skill_files))
    priority.extend(os.path.join(root, rel) for rel in command_files[:100])
    priority.extend(os.path.join(root, rel) for rel in rule_files[:200])
    priority.extend(os.path.join(root, entry["path"]) for entry in script_files[:300])
    priority.extend(os.path.join(root, rel) for rel in hooks_files[:100])
    priority.extend(sorted(markdown_files[:1000]))
    for full in priority + files:
        if full in seen:
            continue
        seen.add(full)
        base = os.path.basename(full)
        if base in SKIP_FILENAMES or base.endswith(".min.js") or base.endswith(".map"):
            continue
        ext = os.path.splitext(base)[1].lower()
        if ext not in TEXT_EXTS:
            continue
        scan_candidates.append(full)
        if len(scan_candidates) >= MAX_TEXT_SCAN:
            break
    findings = []  # type: List[Dict[str, Any]]
    findings_truncated = False
    finding_counts = {"high": 0, "review": 0, "info": 0}
    for full in scan_candidates:
        text, truncated = read_text(full, MAX_SCAN_BYTES)
        if not text:
            continue
        rel = rel_posix(full, root)
        lower_rel = rel.lower()
        base_lower = os.path.basename(lower_rel)
        if base_lower.startswith("readme") or lower_rel.startswith("docs/") or "/docs/" in lower_rel:
            risk_scope = "doc"
        elif base_lower == "skill.md" or "/skills/" in lower_rel or lower_rel.startswith("skills/") or "agents/" in lower_rel or "commands/" in lower_rel or "rules/" in lower_rel:
            risk_scope = "skill-prompt"
        elif os.path.splitext(base_lower)[1] in SCRIPT_EXTS or "/scripts/" in lower_rel or lower_rel.startswith("scripts/") or lower_rel.startswith("hooks/") or base_lower in ("index.js", "index.mjs", "index.cjs", "index.ts"):
            risk_scope = "script"
        else:
            risk_scope = "other"
        for pattern_id, severity, regex, message in RISK_PATTERNS:
            effective_severity = severity
            if risk_scope == "doc" and severity == "high":
                effective_severity = "review"
            for match in regex.finditer(text):
                finding_counts[effective_severity] = finding_counts.get(effective_severity, 0) + 1
                if len(findings) < MAX_FINDINGS:
                    line_no = text.count("\n", 0, match.start()) + 1
                    findings.append({
                        "id": pattern_id,
                        "severity": effective_severity,
                        "path": rel,
                        "line": line_no,
                        "scope": risk_scope,
                        "message": message,
                    })
                else:
                    findings_truncated = True

    # Asset counts and samples.
    skills_by_class = {"duplicate": 0, "alias": 0, "near-overlap": 0, "new-candidate": 0}
    skill_quality = {
        "missing_description": 0,
        "description_over_1024": 0,
        "body_over_300_lines": 0,
        "user_invoked": 0,
        "model_invoked": 0,
        "with_extra_files": 0,
    }
    for skill in skills:
        cls = skill["overlap"]["classification"]
        skills_by_class[cls] = skills_by_class.get(cls, 0) + 1
        if skill["description_length"] == 0:
            skill_quality["missing_description"] += 1
        if skill["description_length"] > 1024:
            skill_quality["description_over_1024"] += 1
        if skill["body_lines"] > 300:
            skill_quality["body_over_300_lines"] += 1
        if skill["invocation"] == "user-invoked":
            skill_quality["user_invoked"] += 1
        else:
            skill_quality["model_invoked"] += 1
        if skill["extra_files"]:
            skill_quality["with_extra_files"] += 1
    recommendations = []  # type: List[str]
    if file_list_truncated:
        recommendations.append("files-truncated: file inventory hit the %d-file cap; narrow the source" % MAX_FILES)
    if len(scan_candidates) >= MAX_TEXT_SCAN:
        recommendations.append("risk-scan-truncated: risk scan capped at %d text files" % MAX_TEXT_SCAN)
    license_info = detect_license(root)
    if license_info.get("requires_review"):
        recommendations.append("license-review: %s (manual license compatibility check required)" % license_info["detected"])
    if finding_counts.get("high", 0):
        recommendations.append("security-review: %d high-severity pattern finding(s)" % finding_counts["high"])
    if finding_counts.get("review", 0):
        recommendations.append("inspect-review-findings: %d review-level pattern finding(s)" % finding_counts["review"])
    new_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "new-candidate"]
    near_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "near-overlap"]
    alias_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "alias"]
    duplicate_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "duplicate"]
    if new_skills:
        recommendations.append("evaluate-new-skills: %d (e.g. %s)" % (len(new_skills), ", ".join(new_skills[:6])))
    if near_skills:
        recommendations.append("merge-into-existing: %d (e.g. %s)" % (len(near_skills), ", ".join(near_skills[:6])))
    if alias_skills or duplicate_skills:
        recommendations.append("compare-existing: %d alias / %d exact overlap(s)" % (len(alias_skills), len(duplicate_skills)))
    if script_files:
        recommendations.append("inspect-scripts: %d script-like file(s) before adopting anything" % len(script_files))
    if any(signal in signals for signal in ("claude-plugin", "codex-plugin", "opencode-plugin", "opencode")):
        recommendations.append("review-plugin-signals: %s" % ", ".join(signals[:6]))
    if not skills and not agents and not teams and not rule_files:
        recommendations.append("no-skill-assets: no SKILL.md/agents/teams/rules detected (may be a runtime/plugin repo)")

    return {
        "ok": True,
        "path": root,
        "revision": git_info(root),
        "license": license_info,
        "signals": {
            "plugin_signals": signals,
            "manifests": manifests,
            "skill_roots": skill_roots,
            "agent_roots": agent_roots,
            "team_roots": team_roots,
            "rule_roots": rule_roots,
            "readme": readme_path,
            "hooks_files": hooks_files[:50],
            "package": package_meta,
        },
        "counts": {
            "skills": len(skills),
            "skill_classes": skills_by_class,
            "skill_quality": skill_quality,
            "agents": len(agents),
            "agent_code_files": len(agent_code_files),
            "teams": len(teams),
            "rules": len(rule_files),
            "commands": len(command_files),
            "docs_markdown": len(docs_markdown),
            "markdown_files": len(markdown_files),
            "scripts": len(script_files),
            "executable_scripts": len([item for item in script_files if item["executable"]]),
            "manifests": len(manifests),
            "files": len(files),
            "risk_findings": len(findings),
            "risk_counts": finding_counts,
        },
        "skills": skills,
        "agents": agents,
        "agent_code_files": agent_code_files[:100],
        "teams": teams,
        "rules": {"files": rule_files[:100], "roots": rule_roots},
        "commands": {"count": len(command_files), "samples": command_files[:50]},
        "scripts": {"count": len(script_files), "samples": script_files[:100]},
        "markdown_docs": {"count": len(docs_markdown), "samples": docs_markdown[:30]},
        "findings": findings,
        "findings_truncated": findings_truncated,
        "scan_truncated": {"files": file_list_truncated, "risk_scan": len(scan_candidates) >= MAX_TEXT_SCAN},
        "recommendations": recommendations,
    }


def load_config(path: str) -> Dict[str, Any]:
    if not os.path.isfile(path):
        raise ScanError("config file not found: %s" % path)
    try:
        data = json.loads(read_text(path)[0])
    except ValueError as exc:
        raise ScanError("invalid JSON config %s: %s" % (path, exc))
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("sources"), list):
        raise ScanError("config must be {\"schema\": 1, \"sources\": [...]}: %s" % path)
    return data


def normalize_sources(config_data: Optional[Dict[str, Any]], cli_sources: Sequence[str]) -> List[Dict[str, Any]]:
    raw = []  # type: List[Dict[str, Any]]
    if cli_sources:
        for index, value in enumerate(cli_sources):
            raw.append({"id": "source-%d" % (index + 1), "url": value, "ref": "", "enabled": True})
    elif config_data is not None:
        for entry in config_data.get("sources") or []:
            if not isinstance(entry, dict):
                raise ScanError("config source entry must be an object")
            if entry.get("enabled", True) is False:
                continue
            raw.append(entry)
    else:
        raise ScanError("no sources configured")
    result = []
    seen_ids = set()
    for entry in raw:
        value = str(entry.get("url") or entry.get("path") or "").strip()
        if not value:
            raise ScanError("source entry requires url or path")
        source_id = str(entry.get("id") or "").strip() or _source_id_from_value(value)
        if source_id in seen_ids:
            raise ScanError("duplicate source id: %s" % source_id)
        seen_ids.add(source_id)
        ref_value = str(entry.get("ref") or entry.get("revision") or "").strip()
        if ref_value.startswith("-"):
            raise ScanError("source ref must not start with '-': %s" % ref_value)
        result.append({
            "id": source_id,
            "url": value,
            "ref": ref_value,
            "notes": str(entry.get("notes") or ""),
        })
    if not result:
        raise ScanError("no enabled sources configured")
    return result


def _source_id_from_value(value: str) -> str:
    if is_remote_input(value):
        return url_slug(value).split("/")[-1]
    return os.path.basename(os.path.abspath(value)) or "local-source"


def _counts(source: Dict[str, Any]) -> Dict[str, Any]:
    return source.get("counts") or {}


def _skill_classes(source: Dict[str, Any]) -> Dict[str, Any]:
    return _counts(source).get("skill_classes") or {}


def _risk_counts(source: Dict[str, Any]) -> Dict[str, Any]:
    return _counts(source).get("risk_counts") or {}


def _license_info(source: Dict[str, Any]) -> Dict[str, Any]:
    return source.get("license") or {}


def _failed_source(entry: Dict[str, Any], error: str, recommendation: str) -> Dict[str, Any]:
    value = entry["url"]
    return {
        "id": entry["id"],
        "input": value,
        "kind": "git" if is_remote_input(value) else "local",
        "ref": entry["ref"],
        "notes": entry["notes"],
        "ok": False,
        "error": error,
        "recommendations": ["%s: %s" % (recommendation, error)],
    }


def scan_source(entry: Dict[str, Any], project_root: str, cache_dir: str, catalog: Dict[str, Any], offline: bool) -> Dict[str, Any]:
    value = entry["url"]
    try:
        if is_remote_input(value):
            path = prepare_source(value, entry["ref"], cache_dir, offline)
            kind = "git"
        else:
            path = value if os.path.isabs(value) else os.path.abspath(os.path.join(project_root, value))
            if not os.path.isdir(path):
                raise ScanError("local source directory not found: %s" % path)
            kind = "local"
        data = scan_repository(path, catalog)
        data.update({"id": entry["id"], "input": value, "kind": kind, "ref": entry["ref"], "notes": entry["notes"]})
        return data
    except ScanError as exc:
        return _failed_source(entry, str(exc), "fetch-failed")
    except Exception as exc:  # never let one bad repo abort the report
        return _failed_source(entry, "scan failed: %s" % str(exc), "scan-failed")


def build_report(project_root: str, sources: List[Dict[str, Any]], catalog: Dict[str, Any], offline: bool, cache_dir: Optional[str] = None, generated_at: str = "") -> Dict[str, Any]:
    if cache_dir is None:
        cache_dir = os.path.join(project_root, DEFAULT_CACHE_SUBDIR)
    scanned = [scan_source(entry, project_root, cache_dir, catalog, offline) for entry in sources]
    total = {"sources": len(scanned), "ok": 0, "failed": 0, "skills": 0, "new_candidate": 0, "near_overlap": 0, "alias": 0, "duplicate": 0, "agents": 0, "agent_code_files": 0, "teams": 0, "rules": 0, "high_risk": 0, "review_risk": 0, "unknown_license": 0, "license_review": 0}
    for source in scanned:
        if not source.get("ok"):
            total["failed"] += 1
            continue
        total["ok"] += 1
        counts = _counts(source)
        classes = _skill_classes(source)
        risk_counts = _risk_counts(source)
        license_info = _license_info(source)
        for key, source_key in (
            ("skills", "skills"),
            ("agents", "agents"),
            ("agent_code_files", "agent_code_files"),
            ("teams", "teams"),
            ("rules", "rules"),
        ):
            total[key] += counts.get(source_key, 0)
        for key, class_key in (
            ("new_candidate", "new-candidate"),
            ("near_overlap", "near-overlap"),
            ("alias", "alias"),
            ("duplicate", "duplicate"),
        ):
            total[key] += classes.get(class_key, 0)
        total["high_risk"] += risk_counts.get("high", 0)
        total["review_risk"] += risk_counts.get("review", 0)
        if license_info.get("detected") == "unknown":
            total["unknown_license"] += 1
        if license_info.get("requires_review"):
            total["license_review"] += 1
    return {
        "schema": 1,
        "generated_at": generated_at or utc_now(),
        "project_root": project_root,
        "offline": offline,
        "watchlist": {"config_default": DEFAULT_CONFIG, "cache_dir": DEFAULT_CACHE_SUBDIR},
        "project_catalog": {
            "skills": len(catalog["skills"]),
            "agents": len(catalog["agents"]),
            "teams": len(catalog["teams"]),
            "rule_packs": len(catalog["rule_packs"]),
            "aliases": len(catalog["aliases"]),
        },
        "summary": total,
        "sources": scanned,
    }


def _md_text(value: Any) -> str:
    return " ".join(str(value if value is not None else "").split()).replace("`", "'")


def _md_cell(value: Any) -> str:
    return _md_text(value).replace("|", "\\|")


def render_markdown(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# Ecosystem Scan Report",
        "",
        "- Generated: %s" % report["generated_at"],
        "- Project: `%s`" % _md_text(report["project_root"]),
        "- Mode: %s" % ("offline/cached" if report.get("offline") else "online/local"),
        "- Sources: %d total, %d ok, %d failed" % (summary["sources"], summary["ok"], summary["failed"]),
        "- Totals: %d skills (%d new, %d near-overlap, %d alias, %d duplicate), %d agents, %d teams, %d rules" % (
            summary["skills"], summary["new_candidate"], summary["near_overlap"], summary["alias"], summary["duplicate"],
            summary["agents"], summary["teams"], summary["rules"],
        ),
        "- Risks/licenses: %d high risk, %d review risk, %d license review" % (
            summary["high_risk"], summary["review_risk"], summary.get("license_review", summary["unknown_license"]),
        ),
        "",
        "> Deterministic inventory/risk hints only; every candidate requires human/skill review (license, security, duplication, token cost). Never execute fetched code.",
        "",
        "## Summary",
        "",
        "| Source | OK | Revision | License | Skills | New/Near/Alias/Dup | Agents | Risks (H/R) | Priority |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for source in report["sources"]:
        if not source.get("ok"):
            lines.append("| `%s` | no | - | - | - | - | - | - | fetch/scan failed |" % _md_cell(source["id"]))
            continue
        counts = _counts(source)
        classes = _skill_classes(source)
        risk_counts = _risk_counts(source)
        revision = (source.get("revision") or {}).get("revision") or "-"
        license_detected = _license_info(source).get("detected") or "-"
        priority = "review-failures"
        if source.get("recommendations"):
            priority = source["recommendations"][0].split(":", 1)[0]
        lines.append(
            "| `%s` | yes | `%s` | %s | %d | %d/%d/%d/%d | %d | %d/%d | %s |" % (
                _md_cell(source["id"]), _md_cell(revision[:12]), _md_cell(license_detected), counts.get("skills", 0),
                classes.get("new-candidate", 0), classes.get("near-overlap", 0), classes.get("alias", 0), classes.get("duplicate", 0),
                counts.get("agents", 0), risk_counts.get("high", 0), risk_counts.get("review", 0), _md_cell(priority),
            )
        )
    lines.append("")
    lines.append("## Source Details")
    lines.append("")
    for source in report["sources"]:
        lines.append("### `%s`" % _md_text(source["id"]))
        lines.append("")
        lines.append("- Input: `%s`" % _md_text(source["input"]))
        if source.get("notes"):
            lines.append("- Notes: %s" % _md_text(source["notes"]))
        if not source.get("ok"):
            lines.append("- **ERROR**: %s" % _md_text(source.get("error")))
            lines.append("")
            continue
        revision = source.get("revision") or {}
        lines.append("- Revision: `%s` %s" % (
            _md_text(revision.get("revision") or "-"),
            ("(%s) %s" % (_md_text(revision.get("commit_date")), _md_text(revision.get("commit_subject")))) if revision.get("revision") else "",
        ))
        license_info = _license_info(source)
        lines.append("- License: %s (ok=%s, %s%s)" % (
            _md_text(license_info.get("detected", "unknown")), "yes" if license_info.get("ok") else "no", _md_text(license_info.get("confidence", "unknown")),
            (", files=" + ",".join(_md_text(item) for item in (license_info.get("files") or []))) if license_info.get("files") else "",
        ))
        signals = source.get("signals") or {}
        lines.append("- Signals: plugin=%s; manifests=%s; skill_roots=%s" % (
            ", ".join(_md_text(item) for item in (signals.get("plugin_signals") or [])) or "-",
            ", ".join(_md_text(item) for item in (signals.get("manifests") or [])) or "-",
            ", ".join(_md_text(item) for item in (signals.get("skill_roots") or [])) or "-",
        ))
        counts = _counts(source)
        classes = _skill_classes(source)
        quality = counts.get("skill_quality") or {}
        lines.append("- Counts: skills=%d (new/near/alias/dup=%d/%d/%d/%d; user/model=%d/%d; extra-files=%d; missing-desc=%d), agents=%d (+%d code), teams=%d, rules=%d, commands=%d, scripts=%d, docs=%d, files=%d" % (
            counts.get("skills", 0),
            classes.get("new-candidate", 0),
            classes.get("near-overlap", 0),
            classes.get("alias", 0),
            classes.get("duplicate", 0),
            quality.get("user_invoked", 0), quality.get("model_invoked", 0), quality.get("with_extra_files", 0), quality.get("missing_description", 0),
            counts.get("agents", 0), counts.get("agent_code_files", 0), counts.get("teams", 0), counts.get("rules", 0), counts.get("commands", 0),
            counts.get("scripts", 0), counts.get("docs_markdown", 0), counts.get("files", 0),
        ))
        if source.get("recommendations"):
            lines.append("- Next actions: " + "; ".join(_md_text(item) for item in source["recommendations"]))
        if source.get("findings"):
            lines.append("- Findings (first 20):")
            for finding in source["findings"][:20]:
                lines.append("  - [%s] `%s` %s:%s — %s" % (
                    _md_text(finding["severity"]), _md_text(finding["id"]), _md_text(finding["path"]),
                    finding["line"], _md_text(finding["message"]),
                ))
            if len(source["findings"]) > 20 or source.get("findings_truncated"):
                lines.append("  - ... (truncated; see JSON report)")
        new_skills = [skill for skill in source.get("skills") or [] if skill["overlap"]["classification"] in ("new-candidate", "near-overlap")]
        if new_skills:
            lines.append("- Candidate/overlap skills:")
            for skill in new_skills[:30]:
                cand = ", ".join("%s(%s)" % (_md_text(item["name"]), item["score"]) for item in skill["overlap"].get("candidates") or [])
                alias_target = skill["overlap"].get("alias_target")
                lines.append("  - `%s` [%s]%s (%s)" % (
                    _md_text(skill["name"]), _md_text(skill["overlap"]["classification"]),
                    (" -> `%s`" % _md_text(alias_target)) if alias_target else "",
                    cand or "no close catalog match",
                ))
            if len(new_skills) > 30:
                lines.append("  - ... (see JSON report)")
        lines.append("")
    lines.append("## Recommended AI/skill Workflow")
    lines.append("")
    lines.append("1. Review summary + findings; discard or quarantine untrusted/unknown-license repos.")
    lines.append("2. Use the `ecosystem-scan` skill to map candidate concepts onto existing canonical skills (prefer merging over duplicate skills).")
    lines.append("3. For selected changes: record ADR/provenance, update `.agents/` single source + profiles/index/targets/lock/docs/tests, run `./scripts/verify.sh`.")
    lines.append("4. Use `repo-audit`/`doc-audit` on this repository after applying changes; `research` for deep dives; `adjudication-walkthrough` for owner-only scope decisions.")
    lines.append("")
    return "\n".join(lines)


def write_outputs(report: Dict[str, Any], output_path: str) -> Tuple[str, str]:
    output_path = os.path.abspath(output_path)
    lower = output_path.lower()
    if lower.endswith(".json"):
        json_path, md_path = output_path, output_path[:-5] + ".md"
    elif lower.endswith(".md"):
        json_path, md_path = output_path[:-3] + ".json", output_path
    else:
        json_path, md_path = output_path, output_path + ".md"
    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    with open(json_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    with open(md_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(render_markdown(report))
    return json_path, md_path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Scan external skill/agent repositories for adoption into AgentsKit.")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="watchlist JSON (schema 1); default: .agents/ecosystem-sources.json")
    parser.add_argument("--source", action="append", default=[], help="source URL or local path (repeatable; overrides config list)")
    parser.add_argument("--project-root", default=ROOT, help="AgentsKit repository root used for catalog comparison (default: %s)" % ROOT)
    parser.add_argument("--cache-dir", default="", help="cache dir (default: <project-root>/.cache/agents-kit/ecosystem-scan)")
    parser.add_argument("--output", default="", help="JSON report path (default: <cache-dir>/latest.json; Markdown written beside it)")
    parser.add_argument("--generated-at", default="", help="override generated timestamp (UTC ISO8601) for reproducible reports")
    parser.add_argument("--offline", action="store_true", help="do not fetch remotes; use cached/local sources only")
    parser.add_argument("--strict", action="store_true", help="exit 1 on failed source, high-risk finding or unknown license")
    args = parser.parse_args(list(argv) if argv is not None else None)

    project_root = os.path.abspath(args.project_root)
    if not os.path.isdir(project_root):
        sys.stderr.write("ecosystem-scan: project root is not a directory: %s\n" % project_root)
        return 2
    config_data = None
    if not args.source:
        config_path = args.config
        if not os.path.isabs(config_path):
            if os.path.isfile(os.path.join(project_root, config_path)):
                config_path = os.path.join(project_root, config_path)
            else:
                config_path = os.path.abspath(config_path)
        try:
            config_data = load_config(config_path)
        except ScanError as exc:
            sys.stderr.write("ecosystem-scan: %s\n" % exc)
            return 2
    try:
        sources = normalize_sources(config_data, args.source)
    except ScanError as exc:
        sys.stderr.write("ecosystem-scan: %s\n" % exc)
        return 2
    catalog = load_project_catalog(project_root)
    cache_dir = os.path.abspath(args.cache_dir) if args.cache_dir else os.path.join(project_root, DEFAULT_CACHE_SUBDIR)
    report = build_report(
        project_root, sources, catalog, args.offline, cache_dir=cache_dir, generated_at=args.generated_at
    )
    output_path = args.output or os.path.join(cache_dir, "latest.json")
    if not os.path.isabs(output_path):
        output_path = os.path.abspath(output_path)
    json_path, md_path = write_outputs(report, output_path)
    summary = report["summary"]
    sys.stdout.write("Ecosystem scan complete: %d source(s), %d ok, %d failed\n" % (summary["sources"], summary["ok"], summary["failed"]))
    for source in report["sources"]:
        if source.get("ok"):
            counts = _counts(source)
            classes = _skill_classes(source)
            risk_counts = _risk_counts(source)
            license_info = _license_info(source)
            sys.stdout.write("- %s: skills=%d new=%d near=%d alias=%d dup=%d agents=%d+%dcode risks=%d/%d license=%s%s\n" % (
                source["id"], counts.get("skills", 0), classes.get("new-candidate", 0), classes.get("near-overlap", 0),
                classes.get("alias", 0), classes.get("duplicate", 0), counts.get("agents", 0), counts.get("agent_code_files", 0),
                risk_counts.get("high", 0), risk_counts.get("review", 0), license_info.get("detected", "unknown"),
                "" if license_info.get("ok") else " [review]",
            ))
        else:
            sys.stdout.write("- %s: FAILED: %s\n" % (source["id"], source.get("error", "error")))
    sys.stdout.write("JSON report: %s\nMarkdown report: %s\n" % (json_path, md_path))
    sys.stdout.write("Next: inspect with the ecosystem-scan skill; treat findings/license/overlap as review inputs, not auto-apply.\n")
    if args.strict and (summary["failed"] or summary["high_risk"] or summary.get("license_review", summary["unknown_license"])):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
