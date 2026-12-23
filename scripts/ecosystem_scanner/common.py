"""Shared filesystem, catalog, license and git helpers for ecosystem scans."""

from __future__ import annotations

import datetime
import difflib
import json
import os
import re
import subprocess
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from agents_kit.frontmatter import parse_frontmatter

from .constants import (
    GIT_TIMEOUT,
    MAX_FILE_BYTES,
    MAX_FILES,
    SKIP_DIRS,
    STOPWORDS,
)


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
            ["git", "-C", path, "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=GIT_TIMEOUT,
        ).decode("utf-8", "replace").strip()
        log = subprocess.check_output(
            ["git", "-C", path, "log", "-1", "--format=%cI%n%s"],
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=GIT_TIMEOUT,
        ).decode("utf-8", "replace").splitlines()
        return {
            "revision": revision,
            "commit_date": log[0] if log else "",
            "commit_subject": log[1] if len(log) > 1 else "",
            "is_git": True,
        }
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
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
