#!/usr/bin/env python3
"""Validate AgentsKit commit messages (Python 3.8+ standard library only).

Usage:
  python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG
  python3 scripts/commit-lint.py --message-file msg.txt --json
  python3 scripts/commit-lint.py --stdin
  python3 scripts/commit-lint.py --range origin/main..HEAD

Exit codes:
  0 valid, 1 lint violations, 2 usage/IO/config error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_TYPES = [
    "feat",
    "fix",
    "docs",
    "refactor",
    "test",
    "chore",
    "build",
    "ci",
    "perf",
    "revert",
    "style",
]

DEFAULT_DISABLED_WORDS = [
    "wip",
    "misc",
    "misc changes",
    "various fixes",
    "various changes",
    "fix stuff",
    "update stuff",
    "change stuff",
    "update code",
    "update docs",
    "fix bug",
    "minor fixes",
    "minor changes",
    "stuff",
]

DEFAULT_PAST_TENSE = [
    "added",
    "fixed",
    "changed",
    "updated",
    "removed",
    "created",
    "implemented",
    "refactored",
    "improved",
    "documented",
    "moved",
    "renamed",
    "deleted",
    "bumped",
    "merged",
    "reverted",
    "enabled",
    "disabled",
    "introduced",
    "replaced",
    "cleaned",
    "adds",
    "fixes",
    "changes",
    "updates",
    "removes",
    "creates",
    "implements",
    "refactors",
    "improves",
    "documents",
    "moves",
    "renames",
    "deletes",
    "bumps",
    "enables",
    "disables",
    "introduces",
    "replaces",
    "cleans",
    "merges",
    "reverts",
]

DEFAULT_GERUND = [
    "adding",
    "fixing",
    "changing",
    "updating",
    "removing",
    "creating",
    "implementing",
    "refactoring",
    "improving",
    "documenting",
    "moving",
    "renaming",
    "deleting",
    "bumping",
    "merging",
    "reverting",
    "enabling",
    "disabling",
    "introducing",
    "replacing",
    "cleaning",
]

DEFAULT_FOOTER_TOKENS = [
    "BREAKING CHANGE",
    "BREAKING-CHANGE",
    "Refs",
    "Closes",
    "Fixes",
    "Reviewed-by",
    "Co-authored-by",
    "Signed-off-by",
]

DEFAULT_CONFIG: Dict[str, Any] = {
    "allowed_types": list(DEFAULT_TYPES),
    "allow_scopes": True,
    "require_scope": False,
    "scope_pattern": r"[a-z0-9][a-z0-9._/-]*",
    "max_header_length": 100,
    "max_subject_length": 72,
    "max_body_line_length": 100,
    "require_body": True,
    "require_blank_line_after_header": True,
    "forbid_trailing_period": True,
    "disabled_words": list(DEFAULT_DISABLED_WORDS),
    "past_tense_words": list(DEFAULT_PAST_TENSE),
    "gerund_words": list(DEFAULT_GERUND),
    "allowed_footer_tokens": list(DEFAULT_FOOTER_TOKENS),
}

HEADER_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*)(?:\(([^()]*)\))?: (.*)$")
HEADER_EMPTY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*)(?:\(([^()]*)\))?:$")
FOOTER_PREFIXES = ("BREAKING CHANGE", "BREAKING-CHANGE", "Refs", "Closes", "Fixes")


class UsageError(Exception):
    pass


class ConfigError(Exception):
    pass


def _repo_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_config_path(explicit: Optional[str]) -> Optional[str]:
    if explicit:
        if not os.path.isfile(explicit):
            raise ConfigError("config file not found: %s" % explicit)
        return explicit
    candidates = [
        os.path.join(os.getcwd(), ".commitlint.json"),
        os.path.join(_repo_root(), ".commitlint.json"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def load_config(explicit: Optional[str] = None) -> Tuple[Dict[str, Any], Optional[str]]:
    config = dict(DEFAULT_CONFIG)
    path = find_config_path(explicit)
    if path is None:
        return config, None
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except OSError as exc:
        raise ConfigError("cannot read config %s: %s" % (path, exc))
    except ValueError as exc:
        raise ConfigError("invalid JSON in config %s: %s" % (path, exc))
    if not isinstance(raw, dict):
        raise ConfigError("config %s must contain a JSON object" % path)
    for key, value in raw.items():
        if key not in DEFAULT_CONFIG:
            raise ConfigError("unknown config key in %s: %s" % (path, key))
        expected = type(DEFAULT_CONFIG[key])
        if expected is list:
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise ConfigError("config key %s must be a list of strings" % key)
        elif expected is bool:
            if not isinstance(value, bool):
                raise ConfigError("config key %s must be a boolean" % key)
        elif expected is int:
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ConfigError("config key %s must be a positive integer" % key)
        elif expected is str:
            if not isinstance(value, str) or not value:
                raise ConfigError("config key %s must be a non-empty string" % key)
        config[key] = value
    return config, path


def clean_message(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    for line in text.split("\n"):
        if line.lstrip().startswith("#"):
            continue
        lines.append(line.rstrip())
    return "\n".join(lines).strip("\n")


def _reading(message_file: Optional[str], use_stdin: bool) -> Tuple[str, Optional[str]]:
    if message_file and use_stdin:
        raise UsageError("use either --message-file or --stdin, not both")
    if use_stdin or not message_file:
        if not message_file and sys.stdin.isatty():
            raise UsageError("no message supplied; pass --message-file PATH or pipe via --stdin")
        try:
            data = sys.stdin.buffer.read() if hasattr(sys.stdin, "buffer") else sys.stdin.read().encode("utf-8")
        except OSError as exc:
            raise UsageError("cannot read stdin: %s" % exc)
        try:
            return data.decode("utf-8-sig"), None
        except UnicodeDecodeError as exc:
            raise UsageError("message is not valid UTF-8: %s" % exc)
    if message_file == "-":
        try:
            return sys.stdin.read(), None
        except OSError as exc:
            raise UsageError("cannot read stdin: %s" % exc)
    if not os.path.isfile(message_file):
        raise UsageError("message file not found: %s" % message_file)
    try:
        with open(message_file, "r", encoding="utf-8-sig") as handle:
            return handle.read(), os.path.abspath(message_file)
    except OSError as exc:
        raise UsageError("cannot read message file %s: %s" % (message_file, exc))
    except UnicodeDecodeError as exc:
        raise UsageError("message file is not valid UTF-8: %s" % exc)


def read_commits(rev_range: str) -> List[Tuple[str, str]]:
    """Read (sha, message) pairs for commits in a git revision range."""
    rev_range = rev_range.strip()
    if not rev_range:
        raise UsageError("--range requires a non-empty git revision range")
    if rev_range.startswith("-") or "\x00" in rev_range:
        raise UsageError("invalid revision range: %r" % rev_range)
    try:
        proc = subprocess.run(
            ["git", "--no-pager", "log", "--reverse", "-z", "--format=%H%n%B", rev_range],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        raise UsageError("cannot run git: %s" % exc)
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip() or "git log failed"
        raise UsageError("cannot read commit range %r: %s" % (rev_range, detail))
    commits: List[Tuple[str, str]] = []
    for record in proc.stdout.decode("utf-8", "replace").split("\x00"):
        record = record.strip("\n")
        if not record:
            continue
        sha, _, raw = record.partition("\n")
        if sha.strip():
            commits.append((sha.strip(), raw))
    return commits


def _violation(rule: str, message: str, line: Optional[int] = None) -> Dict[str, Any]:
    item: Dict[str, Any] = {"rule": rule, "message": message}
    if line is not None:
        item["line"] = line
    return item


def _contains_phrase(text: str, phrase: str) -> bool:
    if not phrase:
        return False
    pattern = r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(phrase.lower())
    return re.search(pattern, text.lower()) is not None


def _footer_line_re(token: str) -> re.Pattern:
    return re.compile(r"^%s: (.+)$" % re.escape(token))


def _is_allowed_footer_line(line: str, config: Dict[str, Any]) -> bool:
    for token in config.get("allowed_footer_tokens") or []:
        match = _footer_line_re(token).match(line)
        if match and match.group(1).strip():
            return True
    return False


def _looks_footer_like(line: str, config: Dict[str, Any]) -> bool:
    if _is_allowed_footer_line(line, config):
        return True
    stripped = line.strip()
    return any(
        re.match(r"^%s(?::|\s|$)" % re.escape(token), stripped)
        for token in config.get("allowed_footer_tokens") or []
    )


def _footer_block_start(lines: List[str], config: Dict[str, Any]) -> Optional[int]:
    if not lines:
        return None
    idx = len(lines) - 1
    while idx >= 0 and lines[idx] == "":
        idx -= 1
    if idx < 0:
        return None
    start = idx
    while start >= 0 and lines[start] != "" and _looks_footer_like(lines[start], config):
        start -= 1
    if start == idx:
        return None
    return start + 1


def lint_message(text: str, config: Dict[str, Any]) -> List[Dict[str, Any]]:
    errors: List[Dict[str, Any]] = []
    cleaned = clean_message(text)
    if not cleaned.strip():
        return [_violation("header-missing", "commit message is empty")]
    lines = cleaned.split("\n")
    header = lines[0]
    if header != header.strip():
        errors.append(_violation("header-whitespace", "header must not have leading or trailing whitespace", 1))
    header = header.strip()
    if len(header) > int(config["max_header_length"]):
        errors.append(
            _violation(
                "header-max-length",
                "header length %d exceeds %d characters" % (len(header), int(config["max_header_length"])),
                1,
            )
        )

    match = HEADER_RE.match(header)
    if not match:
        match = HEADER_EMPTY_RE.match(header)
    entry_type = scope = subject = None
    if not match:
        errors.append(
            _violation(
                "header-format",
                "header must match '<type>(<scope>): <subject>' or '<type>: <subject>'",
                1,
            )
        )
    else:
        entry_type, scope = match.group(1), match.group(2)
        subject = match.group(3) if match.re.groups >= 3 else ""
        allowed_types = list(config.get("allowed_types") or [])
        if entry_type not in allowed_types:
            errors.append(
                _violation(
                    "type-enum",
                    "type %r is not allowed; use one of: %s" % (entry_type, ", ".join(allowed_types)),
                    1,
                )
            )
        if scope is not None:
            if not config.get("allow_scopes", True):
                errors.append(_violation("scope-disallowed", "scope is not allowed by config", 1))
            if not scope:
                errors.append(_violation("scope-empty", "scope must not be empty when parentheses are used", 1))
            elif not re.match(r"^%s$" % config["scope_pattern"], scope):
                errors.append(
                    _violation(
                        "scope-format",
                        "scope %r must match %s" % (scope, config["scope_pattern"]),
                        1,
                    )
                )
        elif config.get("require_scope", False):
            errors.append(_violation("scope-required", "a scope is required by config", 1))

        if subject is None or not subject.strip():
            errors.append(_violation("subject-empty", "subject must not be empty", 1))
        else:
            if subject != subject.strip():
                errors.append(_violation("subject-whitespace", "subject must not have leading or trailing whitespace", 1))
            subject = subject.strip()
            if len(subject) > int(config["max_subject_length"]):
                errors.append(
                    _violation(
                        "subject-max-length",
                        "subject length %d exceeds %d characters" % (len(subject), int(config["max_subject_length"])),
                        1,
                    )
                )
            if config.get("forbid_trailing_period", True) and subject.endswith((".", "。")):
                errors.append(_violation("subject-trailing-period", "subject must not end with a period", 1))
            if not all(32 <= ord(ch) < 127 for ch in subject):
                errors.append(_violation("subject-ascii", "subject must use English ASCII characters", 1))
            if not re.search(r"[A-Za-z]", subject):
                errors.append(_violation("subject-english", "subject must contain English words", 1))
            first = subject[0]
            if first.isalpha() and not first.islower():
                errors.append(_violation("subject-lowercase", "subject must start with a lowercase word", 1))
            if "  " in subject:
                errors.append(_violation("subject-whitespace", "subject must not contain repeated spaces", 1))
            first_word = re.split(r"[^A-Za-z]+", subject.lower())[0] if subject else ""
            past = [w.lower() for w in config.get("past_tense_words") or []]
            gerund = [w.lower() for w in config.get("gerund_words") or []]
            if first_word in past:
                errors.append(
                    _violation(
                        "subject-imperative",
                        "subject must use imperative mood; %r looks like past tense" % first_word,
                        1,
                    )
                )
            elif first_word in gerund:
                errors.append(
                    _violation(
                        "subject-imperative",
                        "subject must use imperative mood; %r looks like a gerund" % first_word,
                        1,
                    )
                )
            if subject.lower() in ("update", "change", "fix", "docs", "test", "refactor", "misc", "wip"):
                errors.append(
                    _violation(
                        "subject-vague",
                        "subject %r is too vague; describe the concrete change" % subject,
                        1,
                    )
                )
            else:
                for phrase in config.get("disabled_words") or []:
                    if _contains_phrase(subject, phrase):
                        errors.append(
                            _violation(
                                "subject-vague",
                                "subject contains vague/disabled phrase %r; describe the concrete change" % phrase,
                                1,
                            )
                        )
                        break

    # Body and footer handling. Track the original line offset while trimming
    # blank lines so reported line numbers stay consistent for multi-blank bodies.
    rest = lines[1:]
    if config.get("require_blank_line_after_header", True) and rest and rest[0] != "":
        errors.append(_violation("body-leading-blank", "leave one blank line between the header and body", 2))
    rest_offset = 1
    while rest and rest[0] == "":
        rest = rest[1:]
        rest_offset += 1
    while rest and rest[-1] == "":
        rest = rest[:-1]
    body_base_line = rest_offset + 1

    footer_start = _footer_block_start(rest, config)
    footer_lines: List[str] = []
    body_lines: List[str] = rest
    footer_base_line = body_base_line
    if footer_start is not None:
        body_lines = rest[:footer_start]
        footer_lines = rest[footer_start:]
        footer_base_line = body_base_line + footer_start
        if body_lines:
            if footer_start == 0 or rest[footer_start - 1] != "":
                errors.append(
                    _violation(
                        "footer-leading-blank",
                        "leave one blank line before the footer block",
                        footer_base_line,
                    )
                )
        while body_lines and body_lines[-1] == "":
            body_lines = body_lines[:-1]
        while footer_lines and footer_lines[-1] == "":
            footer_lines = footer_lines[:-1]

    for offset, line in enumerate(footer_lines):
        line_no = footer_base_line + offset
        if len(line) > int(config["max_body_line_length"]):
            errors.append(
                _violation(
                    "body-line-max-length",
                    "line length %d exceeds %d characters" % (len(line), int(config["max_body_line_length"])),
                    line_no,
                )
            )
        if not _is_allowed_footer_line(line, config):
            errors.append(
                _violation(
                    "footer-format",
                    "footer must use '<Token>: <value>' with a recognized token and non-empty value",
                    line_no,
                )
            )

    body_text = "\n".join(body_lines).strip()
    if config.get("require_body", True) and not body_text:
        errors.append(
            _violation(
                "body-required",
                "a body explaining what changed and why is required (configure require_body=false to disable)",
            )
        )
    for offset, line in enumerate(body_lines):
        line_no = body_base_line + offset
        if len(line) > int(config["max_body_line_length"]):
            errors.append(
                _violation(
                    "body-line-max-length",
                    "line length %d exceeds %d characters" % (len(line), int(config["max_body_line_length"])),
                    line_no,
                )
            )
        # Catch malformed footer-looking lines even if they were not parsed as
        # the trailing footer block (e.g. "BREAKING CHANGE without a colon").
        stripped = line.strip()
        for prefix in FOOTER_PREFIXES:
            if re.match(r"^%s(?::|\s|$)" % re.escape(prefix), stripped):
                if not _is_allowed_footer_line(stripped, config):
                    errors.append(
                        _violation(
                            "footer-format",
                            "malformed footer line; expected '<Token>: <value>'",
                            line_no,
                        )
                    )
                break
    return errors


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="commit-lint.py",
        description="Validate commit messages against AgentsKit commit conventions.",
    )
    parser.add_argument("--message-file", dest="message_file", default=None, help="path to commit message file (use - for stdin)")
    parser.add_argument("--stdin", action="store_true", help="read commit message from stdin")
    parser.add_argument("--range", dest="rev_range", default=None, metavar="REVSPEC", help="lint every commit in a git revision range (e.g. origin/main..HEAD)")
    parser.add_argument("--config", default=None, help="path to JSON config (default: .commitlint.json if present)")
    parser.add_argument("--json", dest="as_json", action="store_true", help="output JSON result")
    args = parser.parse_args(argv)

    try:
        if args.rev_range is not None and (args.message_file or args.stdin):
            raise UsageError("use --range alone (not with --message-file or --stdin)")
        config, config_path = load_config(args.config)
        if args.rev_range is not None:
            commits = read_commits(args.rev_range)
            raw = ""
            message_path = None
        else:
            commits = []
            raw, message_path = _reading(args.message_file, args.stdin)
    except (UsageError, ConfigError) as exc:
        if args.as_json:
            sys.stdout.write(json.dumps({"ok": False, "valid": False, "errors": [{"rule": "usage", "message": str(exc)}], "error": str(exc)}, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        else:
            sys.stderr.write("commit-lint: error: %s\n" % exc)
        return 2

    if args.rev_range is not None:
        results: List[Dict[str, Any]] = []
        flat_errors: List[Dict[str, Any]] = []
        for sha, message in commits:
            errors = lint_message(message, config)
            cleaned = clean_message(message)
            subject = cleaned.split("\n", 1)[0] if cleaned else ""
            results.append({"commit": sha, "subject": subject, "ok": not errors, "errors": errors})
            for error in errors:
                merged = {"commit": sha, "commit_subject": subject}
                merged.update(error)
                flat_errors.append(merged)
        ok = not flat_errors
        if args.as_json:
            payload = {
                "ok": ok,
                "valid": ok,
                "mode": "range",
                "range": args.rev_range,
                "commits_checked": len(results),
                "commits": results,
                "errors": flat_errors,
                "violations": flat_errors,
                "warnings": [],
                "config_path": config_path,
            }
            sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        elif ok:
            sys.stdout.write("commit-lint: OK (%d commit(s) checked)\n" % len(results))
        else:
            sys.stderr.write(
                "commit-lint: %d violation(s) across %d commit(s)\n"
                % (len(flat_errors), len([r for r in results if not r["ok"]]))
            )
            for result in results:
                if result["ok"]:
                    continue
                sys.stderr.write("commit %s: %s\n" % (result["commit"][:12], result["subject"]))
                for item in result["errors"]:
                    line_info = " (line %s)" % item["line"] if "line" in item else ""
                    sys.stderr.write("  - [%s] %s%s\n" % (item["rule"], item["message"], line_info))
        return 0 if ok else 1

    errors = lint_message(raw, config)
    ok = not errors
    if args.as_json:
        payload = {
            "ok": ok,
            "valid": ok,
            "errors": errors,
            "violations": errors,
            "warnings": [],
            "message_file": message_path,
            "config_path": config_path,
        }
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    elif ok:
        sys.stdout.write("commit-lint: OK\n")
    else:
        sys.stderr.write("commit-lint: %d violation(s)\n" % len(errors))
        for item in errors:
            line_info = " (line %s)" % item["line"] if "line" in item else ""
            sys.stderr.write("  - [%s] %s%s\n" % (item["rule"], item["message"], line_info))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
