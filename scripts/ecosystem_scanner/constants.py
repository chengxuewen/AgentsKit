"""Constants and risk patterns shared by the ecosystem scanner modules."""

from __future__ import annotations

import os
import re

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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
