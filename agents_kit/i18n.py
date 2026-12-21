"""Localization catalog and locale resolution for AgentsKit CLI.

Default locale: English (en). Supported secondary locale: Simplified Chinese (zh-CN).
Resolution order: --lang LOCALE > AGENTS_KIT_LANG > en.
JSON keys/identifiers remain stable English across locales.
"""

from __future__ import annotations

import os
from typing import Dict, Optional, Tuple

DEFAULT_LOCALE = "en"
SUPPORTED_LOCALES = ("en", "zh-CN")

CATALOG: Dict[str, Dict[str, str]] = {
    "en": {
        "app.description": "AgentsKit: repo-local agent governance single-source toolkit",
        "arg.repo": "target project root directory (default: cwd; absolute or relative path, must be an existing directory). --repo selects which project is operated on; it differs from --source/--target-root/--targets (P-mode source/target/config path overrides used by sync/check) and from AGENTS_KIT_DEV (which selects which AgentsKit implementation runs).",
        "arg.kit_bin": "override kit executable/path",
        "arg.lang": "UI locale: en (default) or zh-CN (also AGENTS_KIT_LANG)",
        "arg.verbose": "reserved (not implemented): verbose output",
        "cmd.init": "create .agents/ skeleton and generated configs in a project",
        "cmd.adopt": "detect legacy targets layout and migrate",
        "cmd.sync": "render Generated Layer from .agents/",
        "cmd.check": "read-only validation of Generated Layer and sources",
        "cmd.status": "read-only project and lock status",
        "cmd.upgrade": "upgrade kit-managed files to a released version",
        "cmd.doctor": "read-only environment diagnosis",
        "cmd.dev": "developer-only helpers",
        "cmd.mcp": "inspect and toggle project MCP servers (list/status/enable/disable)",
        "cmd.packs": "install built-in preset packs into project .agents/",
        "cmd.workspace": "explicit multi-workspace manifest operations (list/validate/check/sync)",
        "workspace.action.list": "list workspace members, inheritance and read-only memory summaries",
        "workspace.action.validate": "validate manifest, member paths, inheritance, cycles/depth and aggregate conflicts",
        "workspace.action.check": "read-only workspace member checks plus root generated-layer drift",
        "workspace.action.sync": "render root generated layer from aggregated workspace governance",
        "arg.workspace_node": "limit report to one workspace member id",
        "err.workspace_unknown_node": "workspace member not found: {node}",
        "err.workspace_invalid": "workspace validation failed: {detail}",
        "err.workspace_root_targets": "workspace root requires .agents/targets.json: {repo}",
        "err.workspace_sync_node": "workspace sync only renders the root generated layer; use workspace check --node: {node}",
        "msg.workspace_validate_ok": "workspace validate: ok",
        "msg.workspace_check_ok": "workspace check: ok",
        "packs.action.install": "install selected profiles or pack ids into .agents/",
        "arg.packs_selectors": "profile names or pack ids (e.g. minimal, skills/self-governance, rules/rust)",
        "arg.only": "comma separated pack kinds to install: rules,skills,agents,teams,memorys",
        "arg.force": "overwrite conflicting files (default: keep and report conflict)",
        "arg.adopt_packs": "adopt existing differing files as recorded local overrides (install missing pack files; no overwrite)",
        "err.packs_selectors_required": "packs install: at least one profile or pack id is required",
        "err.packs_unknown_selector": "packs install: unknown profile or pack id: {selector}",
        "err.packs_uninitialized": "packs install: no .agents/targets.json found under {repo}; run agents-kit init first",
        "err.packs_empty_selection": "packs install: selection is empty after filtering",
        "msg.packs_conflict": "conflict: {path} ({reason}); nothing was written",
        "msg.packs_override": "kept local override: {path}",
        "msg.packs_override_dry": "would keep local override (not recorded): {path}",
        "msg.pruned": "pruned {path}",
        "msg.would_prune": "would prune {path}",
        "err.workspace_action_required": "workspace requires one of: list, validate, check, sync",
        "err.packs_action_required": "packs requires one of: install",
        "dev.cache_help": "install a local release artifact into cache",
        "msg.packs_lock_skipped_dev": "dev mode: kit.lock was not modified (as required); pack files were installed",
        "arg.mcp_selection": "MCP servers to enable: comma list of names, 'all', or 'none' (default: catalog defaults)",
        "mcp.action.list": "list catalog servers, current selection and dependency availability",
        "mcp.action.status": "show MCP enablement, source, dependencies and generated-layer consistency",
        "mcp.action.enable": "enable a server in .agents/mcp.json (does not edit generated files)",
        "mcp.action.disable": "disable a server in .agents/mcp.json (does not edit generated files)",
        "arg.mcp_name": "MCP server name",
        "arg.languages": "language pack(s), repeatable (e.g. rust,cpp)",
        "arg.hosts": "comma separated host labels",
        "arg.with_hooks": "reserved (not implemented): install/print pre-commit hook snippet",
        "arg.adopt_check": "read-only report (default)",
        "arg.adopt_write": "write migration changes",
        "arg.dry_run": "do not write files",
        "arg.prune": "remove stale kit-generated host outputs no longer backed by .agents/ sources",
        "arg.diff": "print unified diff",
        "arg.worktrees": "reserved (not implemented): include Git worktrees",
        "arg.source": "P-mode canonical source directory override (e.g. submodule .agents); relative to --repo",
        "arg.target_root": "P-mode target root directory override; relative to --repo",
        "arg.targets": "P-mode targets config path override; relative to --repo",
        "arg.staged": "reserved (not implemented): validate staged Git index snapshot",
        "arg.nested": "read-only nested project report (detect nested .agents/.opencode)",
        "arg.json": "output JSON",
        "arg.to_version": "target kit version",
        "arg.artifact": "path to local release artifact",
        "arg.allow_unverified": "allow cache install without a sibling SHA256SUMS entry (dev only)",
        "err.cache_sums_missing": "SHA256SUMS not found next to {name}; refusing unverified cache install (use --allow-unverified for dev)",
        "status.title": "AgentsKit {version} ({source})",
        "status.repo": "repo: {repo}",
        "status.initialized": "initialized: {value}",
        "status.hosts": "hosts: {value}",
        "status.lock": "lock: {value}",
        "status.mcp": "mcp: {value}",
        "yes": "yes",
        "no": "no",
        "on": "on",
        "off": "off",
        "doctor.ok": "OK  ",
        "doctor.warn": "WARN",
        "err.forbid_dev": "AGENTS_KIT_FORBID_DEV=1 forbids AGENTS_KIT_DEV / AGENTS_KIT_BIN / --kit-bin overrides",
        "err.flag_not_implemented": "option {flag} is reserved but not implemented yet; see PROTOCOL.md and docs/04-architecture.md",
        "err.adopt_conflict": "adopt --check and --write are mutually exclusive",
        "err.not_implemented": "{command} is not implemented yet in agents-kit v0.1.0 skeleton; see PROTOCOL.md and docs/04-architecture.md",
        "err.repo_not_dir": "repo path is not a directory: {path}",
        "err.init_already": "repo is already initialized (.agents/targets.json or .agents/mcp.json exists): {repo}",
        "err.sync_uninitialized": "sync: no .agents/targets.json found under {repo}; run agents-kit init first (non-MCP rendering surfaces are not implemented yet)",
        "err.check_uninitialized": "check: no .agents/targets.json found under {repo}; run agents-kit init first",
        "err.mcp_config_missing": "missing .agents/mcp.json at {path}; run agents-kit init or create a schema 2 MCP config",
        "err.mcp_uninitialized": "repo is not initialized for MCP (.agents/targets.json and .agents/mcp.json required): {repo}",
        "err.mcp_legacy_write": "legacy MCP schema 1 cannot be edited directly; run agents-kit adopt --write to migrate to schema 2 first",
        "err.mcp_unknown": "unknown MCP server: {name}",
        "msg.wrote": "wrote {path}",
        "msg.would_write": "would write {path}",
        "msg.check_ok": "check: ok",
        "msg.init_done": "initialized {repo}; next: agents-kit sync && agents-kit check",
        "msg.next_steps": "next: agents-kit sync && agents-kit check",
        "mcp.toggle_done": "{name} {state} in .agents/mcp.json",
        "mcp.enabled_word": "enabled",
        "mcp.disabled_word": "disabled",
        "mcp.list_title": "MCP servers ({repo}):",
        "mcp.status_title": "MCP status ({repo}):",
        "mcp.no_findings": "no findings",
        "adopt.title": "Adopt report ({repo}):",
        "adopt.targets": "targets: {value}",
        "adopt.mcp": "mcp: {value}",
        "adopt.migrated": "migrated: {value}",
        "adopt.none": "nothing to migrate",
        "warn.unknown_locale": "unknown locale {locale!r}; falling back to en",
        "dev.cache_installed": "installed {name} ({version}) into {destination} (sha256 verified={verified})",
        "dev.cache_present": "already installed {name} at {destination}",
        "dev.cache_hint": "next: set AGENTS_KIT_BIN to this artifact or populate project shim/cache lookup",
        "err.cache_artifact_required": "dev install-cache: artifact path is required",
        "err.cache_artifact_not_found": "dev install-cache: artifact not found: {path}",
        "err.cache_artifact_name": "dev install-cache: artifact must be named agents-kit-<version>.pyz: {name}",
        "err.cache_sums_entry": "dev install-cache: SHA256SUMS has no entry for {name}",
        "err.cache_checksum_mismatch": "dev install-cache: SHA256SUMS mismatch for {name}",
    },
    "zh-CN": {
        "app.description": "AgentsKit：仓库内 Agent 治理单源工具包",
        "arg.repo": "目标项目根目录（默认当前目录；可为绝对或相对路径，必须是已存在目录）。--repo 选择要操作的项目；它不同于 sync/check 的 P-mode 路径覆盖 --source/--target-root/--targets（子模块源/目标根/targets 配置），也不同于 AGENTS_KIT_DEV（选择运行哪个 AgentsKit 实现）。",
        "arg.kit_bin": "指定 kit 可执行文件/路径（开发或排障）",
        "arg.lang": "界面语言：en（默认）或 zh-CN（也支持 AGENTS_KIT_LANG）",
        "arg.verbose": "保留（尚未实现）：输出更多信息",
        "cmd.init": "在项目中创建 .agents/ 骨架与生成配置",
        "cmd.adopt": "识别旧 targets 布局并迁移",
        "cmd.sync": "从 .agents/ 渲染生成层",
        "cmd.check": "只读校验生成层与源配置",
        "cmd.status": "只读项目与锁文件状态",
        "cmd.upgrade": "升级 kit 管理的文件到指定发布版本",
        "cmd.doctor": "只读环境诊断",
        "cmd.dev": "开发者辅助命令",
        "cmd.mcp": "查看和切换项目 MCP 服务器（list/status/enable/disable）",
        "cmd.packs": "把内置预设包装安装到项目 .agents/",
        "cmd.workspace": "显式多工作区 manifest 操作（list/validate/check/sync）",
        "workspace.action.list": "列出工作区成员、继承关系与只读记忆摘要",
        "workspace.action.validate": "校验 manifest、成员路径、继承、循环/深度与聚合冲突",
        "workspace.action.check": "只读工作区成员校验 + 根生成层漂移校验",
        "workspace.action.sync": "按聚合后的工作区治理渲染根生成层",
        "arg.workspace_node": "仅报告指定工作区成员 id",
        "err.workspace_unknown_node": "未找到工作区成员：{node}",
        "err.workspace_invalid": "工作区校验失败：{detail}",
        "err.workspace_root_targets": "工作区根需要 .agents/targets.json：{repo}",
        "err.workspace_sync_node": "workspace sync 只渲染根生成层；成员诊断请用 workspace check --node：{node}",
        "msg.workspace_validate_ok": "workspace validate：通过",
        "msg.workspace_check_ok": "workspace check：通过",
        "packs.action.install": "将所选 profile 或 pack id 安装到 .agents/",
        "arg.packs_selectors": "profile 名称或 pack id（如 minimal、skills/self-governance、rules/rust）",
        "arg.only": "逗号分隔的安装类别：rules,skills,agents,teams,memorys",
        "arg.force": "覆盖冲突文件（默认保留并报告冲突）",
        "arg.adopt_packs": "将已存在但内容不同的文件作为已记录本地覆盖保留（仅安装缺失 pack 文件，不覆盖）",
        "err.packs_selectors_required": "packs install：至少需要指定一个 profile 或 pack id",
        "err.packs_unknown_selector": "packs install：未知的 profile 或 pack id：{selector}",
        "err.packs_uninitialized": "packs install：未在 {repo} 找到 .agents/targets.json；请先运行 agents-kit init",
        "err.packs_empty_selection": "packs install：过滤后选择为空",
        "msg.packs_conflict": "冲突：{path}（{reason}）；未写入任何文件",
        "msg.packs_override": "保留本地覆盖：{path}",
        "msg.packs_override_dry": "将保留本地覆盖（尚未记录）：{path}",
        "msg.pruned": "已清理 {path}",
        "msg.would_prune": "将清理 {path}",
        "err.workspace_action_required": "workspace 需要以下动作之一：list、validate、check、sync",
        "err.packs_action_required": "packs 需要以下动作之一：install",
        "dev.cache_help": "把本地 release 产物安装到缓存",
        "msg.packs_lock_skipped_dev": "开发模式：按护栏未修改 kit.lock；其余包文件已安装",
        "arg.mcp_selection": "要启用的 MCP 服务器：逗号分隔名称、all 或 none（默认按 catalog default_enabled）",
        "mcp.action.list": "列出 catalog、当前选择与依赖可用性",
        "mcp.action.status": "显示 MCP 启用/来源/依赖以及生成层一致性",
        "mcp.action.enable": "在 .agents/mcp.json 中启用服务器（不直接修改生成文件）",
        "mcp.action.disable": "在 .agents/mcp.json 中禁用服务器（不直接修改生成文件）",
        "arg.mcp_name": "MCP 服务器名称",
        "arg.languages": "语言包，可重复指定（如 rust,cpp）",
        "arg.hosts": "逗号分隔的宿主标签",
        "arg.with_hooks": "保留（尚未实现）：安装/打印 pre-commit hook 片段",
        "arg.adopt_check": "只读报告（默认）",
        "arg.adopt_write": "写入迁移变更",
        "arg.dry_run": "不写入文件",
        "arg.prune": "清理不再有 .agents/ 源对应的历史 kit 生成宿主产物",
        "arg.diff": "输出统一 diff",
        "arg.worktrees": "保留（尚未实现）：包含 Git worktree",
        "arg.source": "P-mode canonical source 目录覆盖（如子模块 .agents）；相对 --repo 解析",
        "arg.target_root": "P-mode 目标根目录覆盖；相对 --repo 解析",
        "arg.targets": "P-mode targets 配置文件路径覆盖；相对 --repo 解析",
        "arg.staged": "保留（尚未实现）：校验暂存区 Git 索引快照",
        "arg.nested": "嵌套子项目只读报告（检测嵌套 .agents/.opencode）",
        "arg.json": "输出 JSON",
        "arg.to_version": "目标 kit 版本",
        "arg.artifact": "本地发布产物路径",
        "arg.allow_unverified": "允许在缺少同级 SHA256SUMS 条目时安装缓存（仅开发用）",
        "err.cache_sums_missing": "{name} 旁边未找到 SHA256SUMS；拒绝未校验缓存安装（开发可用 --allow-unverified）",
        "status.title": "AgentsKit {version}（{source}）",
        "status.repo": "仓库：{repo}",
        "status.initialized": "已初始化：{value}",
        "status.hosts": "宿主：{value}",
        "status.lock": "锁定版本：{value}",
        "status.mcp": "MCP：{value}",
        "yes": "是",
        "no": "否",
        "on": "启用",
        "off": "禁用",
        "doctor.ok": "通过",
        "doctor.warn": "警告",
        "err.forbid_dev": "AGENTS_KIT_FORBID_DEV=1 禁止 AGENTS_KIT_DEV / AGENTS_KIT_BIN / --kit-bin 开发覆盖",
        "err.flag_not_implemented": "参数 {flag} 为保留项但尚未实现；参见 PROTOCOL.zh-CN.md 与 docs/zh-CN/04-architecture.md",
        "err.adopt_conflict": "adopt --check 与 --write 不能同时使用",
        "err.not_implemented": "{command} 在 agents-kit v0.1.0 骨架中尚未实现；参见 PROTOCOL.zh-CN.md 与 docs/zh-CN/04-architecture.md",
        "err.repo_not_dir": "repo 路径不是目录：{path}",
        "err.init_already": "仓库已初始化（已存在 .agents/targets.json 或 .agents/mcp.json）：{repo}",
        "err.sync_uninitialized": "sync：未在 {repo} 找到 .agents/targets.json；请先运行 agents-kit init（非 MCP 渲染面尚未实现）",
        "err.check_uninitialized": "check：未在 {repo} 找到 .agents/targets.json；请先运行 agents-kit init",
        "err.mcp_config_missing": "缺少 .agents/mcp.json（{path}）；请先运行 agents-kit init 或创建 schema 2 MCP 配置",
        "err.mcp_uninitialized": "仓库尚未完成 MCP 初始化（需要 .agents/targets.json 与 .agents/mcp.json）：{repo}",
        "err.mcp_legacy_write": "旧版 MCP schema 1 不能直接编辑；请先运行 agents-kit adopt --write 迁移到 schema 2",
        "err.mcp_unknown": "未知 MCP 服务器：{name}",
        "msg.wrote": "已写入 {path}",
        "msg.would_write": "将写入 {path}",
        "msg.check_ok": "check：通过",
        "msg.init_done": "已初始化 {repo}；下一步：agents-kit sync && agents-kit check",
        "msg.next_steps": "下一步：agents-kit sync && agents-kit check",
        "mcp.toggle_done": "已在 .agents/mcp.json 中{state} {name}",
        "mcp.enabled_word": "启用",
        "mcp.disabled_word": "禁用",
        "mcp.list_title": "MCP 服务器（{repo}）：",
        "mcp.status_title": "MCP 状态（{repo}）：",
        "mcp.no_findings": "无问题",
        "adopt.title": "Adopt 报告（{repo}）：",
        "adopt.targets": "targets：{value}",
        "adopt.mcp": "MCP：{value}",
        "adopt.migrated": "已迁移：{value}",
        "adopt.none": "无需迁移",
        "warn.unknown_locale": "未知语言 {locale!r}，回退到 en",
        "dev.cache_installed": "已安装 {name}（{version}）到 {destination}（sha256 校验={verified}）",
        "dev.cache_present": "已存在相同产物 {name}：{destination}",
        "dev.cache_hint": "下一步：将 AGENTS_KIT_BIN 指向该产物，或使用项目 shim/cache 查找",
        "err.cache_artifact_required": "dev install-cache：需要指定 artifact 路径",
        "err.cache_artifact_not_found": "dev install-cache：找不到 artifact：{path}",
        "err.cache_artifact_name": "dev install-cache：artifact 必须命名为 agents-kit-<version>.pyz：{name}",
        "err.cache_sums_entry": "dev install-cache：SHA256SUMS 没有 {name} 的条目",
        "err.cache_checksum_mismatch": "dev install-cache：SHA256SUMS 校验失败：{name}",
    },
}


def normalize_locale(raw: Optional[str]) -> Optional[str]:
    """Map common locale spellings to supported locales; None if unknown."""
    if not raw:
        return None
    value = raw.strip().replace("_", "-")
    low = value.lower()
    if low in ("en", "en-us", "en-gb"):
        return "en"
    if low in ("zh", "zh-cn", "zh-hans", "zh-sg", "cn"):
        return "zh-CN"
    return None


def resolve_locale(cli_locale: Optional[str] = None, env: Optional[Dict[str, str]] = None) -> Tuple[str, Optional[str]]:
    """Return (locale, warning_or_None)."""
    env_map = os.environ if env is None else env
    raw = cli_locale or env_map.get("AGENTS_KIT_LANG") or DEFAULT_LOCALE
    locale = normalize_locale(raw)
    if locale is None:
        return DEFAULT_LOCALE, CATALOG[DEFAULT_LOCALE]["warn.unknown_locale"].format(locale=raw)
    return locale, None


def pre_scan_locale(argv) -> Optional[str]:
    """Find --lang before argparse builds localized help."""
    args = list(argv)
    for idx, token in enumerate(args):
        if token == "--lang" and idx + 1 < len(args):
            return args[idx + 1]
        if token.startswith("--lang="):
            return token.split("=", 1)[1]
    return None


class Translator:
    def __init__(self, locale: str):
        self.locale = locale if locale in CATALOG else DEFAULT_LOCALE

    def t(self, key: str, **kwargs) -> str:
        table = CATALOG.get(self.locale) or CATALOG[DEFAULT_LOCALE]
        template = table.get(key) or CATALOG[DEFAULT_LOCALE].get(key) or key
        return template.format(**kwargs) if kwargs else template
