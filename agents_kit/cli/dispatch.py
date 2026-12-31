"""CLI dispatch loop and JSON/fatal envelope handling."""

from __future__ import annotations

import contextlib
import io
import os
import sys
from typing import List, Optional

from ..config import ConfigError
from ..guard import GuardError
from ..i18n import Translator, pre_scan_locale, resolve_locale
from ..runner import DevOverrideRefused, dev_banner, tool_info
from ..services.adopt import run_adopt
from ..services.check import run_check
from ..services.doctor import collect_doctor
from ..services.init import run_init
from ..services.mcp import collect_mcp_list, collect_mcp_status, set_mcp_enabled
from ..mcp.lifecycle import collect_pin_status, pin_registry_path, run_index, run_setup
from ..services.mcp_usage import emit_usage_failure, run_usage
from ..services.cache import install_cache
from ..pack_catalog import collect_pack_info, collect_packs_list
from ..services.packs import run_packs_install
from ..services.workspace import (
    apply_workspace_upgrade,
    plan_workspace_upgrade,
    workspace_adopt,
    workspace_check,
    workspace_init,
    workspace_list,
    workspace_lock,
    workspace_promote_memory,
    workspace_sync,
    workspace_validate,
    write_workspace_upgrade_rejects,
)
from ..services.status import collect_status
from ..services.upgrade import apply_upgrade, plan_upgrade, write_upgrade_rejects
from ..services.sync import run_sync
from ..transaction import recover_transaction

from .emit import (
    configure_stdio,
    _print_json,
    _write_diff,
    _human_server_line,
    _human_findings,
    _emit_sync_result,
    _emit_workspace_sync_result,
    _emit_workspace_lock,
    _emit_workspace_upgrade_plan,
    _emit_workspace_upgrade_apply,
    _emit_workspace_upgrade_rejects,
    _emit_recover_result,
    _emit_upgrade_plan,
    _emit_upgrade_apply,
    _emit_upgrade_rejects,
)
from .parser import build_parser


def _is_mcp_usage_argv(raw_argv: List[str]) -> bool:
    positionals: List[str] = []
    index = 0
    while index < len(raw_argv):
        token = raw_argv[index]
        if token in ("-h", "--help", "-v", "--verbose", "-V", "--version"):
            index += 1
            continue
        if token in ("--repo", "--kit-bin", "--lang"):
            index += 2
            continue
        if token.startswith("--") and "=" in token:
            index += 1
            continue
        if token.startswith("-"):
            index += 1
            continue
        positionals.append(token)
        index += 1
    return len(positionals) >= 2 and positionals[0] == "mcp" and positionals[1] == "usage"


def _main_mcp_usage(raw_argv: List[str]) -> int:
    configure_stdio()
    help_requested = any(token in ("-h", "--help") for token in raw_argv)
    raw_lang = pre_scan_locale(raw_argv) or os.environ.get("AGENTS_KIT_LANG") or "en"
    base_locale = raw_lang if raw_lang in ("en", "zh-CN") else "en"
    tr = Translator(base_locale)
    parser = build_parser(tr)
    if help_requested:
        try:
            parser.parse_args(["mcp", "usage", "-h"])
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 0
            return code
        return 0
    stderr_buffer = io.StringIO()
    try:
        with contextlib.redirect_stderr(stderr_buffer):
            args = parser.parse_args(raw_argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        if code == 0:
            return 0
        as_json = any(token == "--json" for token in raw_argv)
        return emit_usage_failure("USAGE_INVALID", tr, as_json, message_key="mcp.usage.invalid_args")
    effective_lang = getattr(args, "lang", None) or os.environ.get("AGENTS_KIT_LANG") or "en"
    as_json = bool(getattr(args, "as_json", False)) or any(token == "--json" for token in raw_argv)
    if effective_lang not in ("en", "zh-CN"):
        return emit_usage_failure(
            "USAGE_INVALID",
            tr,
            as_json,
            message_key="mcp.usage.err.invalid_lang",
            params={"value": effective_lang},
        )
    tr = Translator(effective_lang)
    try:
        return run_usage(args, raw_argv, tr, effective_lang)
    except KeyboardInterrupt:
        return 130


def main(argv: Optional[List[str]] = None) -> int:
    configure_stdio()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if _is_mcp_usage_argv(raw_argv):
        return _main_mcp_usage(raw_argv)
    pre_locale, pre_warning = resolve_locale(pre_scan_locale(raw_argv))
    tr = Translator(pre_locale)
    if pre_warning:
        sys.stderr.write("agents-kit: %s\n" % pre_warning)

    parser = build_parser(tr)
    args = parser.parse_args(raw_argv)

    # Resolve final locale (handles --lang after subcommand / absence).
    locale, warning = resolve_locale(getattr(args, "lang", None))
    if warning and warning != pre_warning:
        sys.stderr.write("agents-kit: %s\n" % warning)
    tr = Translator(locale)

    repo_input = getattr(args, "repo", None) or os.getcwd()
    repo = os.path.abspath(repo_input)
    if not os.path.isdir(repo):
        sys.stderr.write("agents-kit: %s\n" % tr.t("err.repo_not_dir", path=repo_input))
        return 2

    try:
        info = tool_info(getattr(args, "kit_bin", None))
    except DevOverrideRefused:
        sys.stderr.write("agents-kit: %s\n" % tr.t("err.forbid_dev"))
        return 2
    banner = dev_banner(info)
    if banner:
        sys.stderr.write(banner + "\n")

    command = args.command
    if getattr(args, "verbose", False):
        sys.stderr.write(
            "agents-kit: %s\n"
            % tr.t("verbose.tool", version=info.version, source=info.source, path=info.path or "-")
        )
        sys.stderr.write(
            "agents-kit: %s\n" % tr.t("verbose.repo", repo=repo, command=command or "-")
        )
    if command is None:
        parser.print_help()
        return 0

    try:
        if command == "status":
            return _cmd_status(args, repo, info, tr)
        if command == "doctor":
            return _cmd_doctor(args, repo, tr)
        if command == "init":
            return _cmd_init(args, repo, tr)
        if command == "adopt":
            return _cmd_adopt(args, repo, tr)
        if command == "sync":
            return _cmd_sync(args, repo, tr)
        if command == "workspace":
            return _cmd_workspace(args, repo, info, tr)
        if command == "packs":
            return _cmd_packs(args, repo, info, tr)
        if command == "check":
            return _cmd_check(args, repo, tr)
        if command == "mcp":
            return _cmd_mcp(args, repo, tr)
        if command == "dev":
            return _cmd_dev(args, tr)
        if command == "recover":
            return _cmd_recover(args, repo, tr)
        if command == "upgrade":
            return _cmd_upgrade(args, repo, info, tr)
    except (ConfigError, GuardError, OSError) as exc:
        sys.stderr.write("agents-kit: %s\n" % exc)
        if "--json" in raw_argv:
            _print_json(
                {
                    "ok": False,
                    "error": str(exc),
                    "errors": 1,
                    "warnings": 0,
                    "error_messages": [str(exc)],
                    "findings": [],
                }
            )
        return 2

    parser.print_help()
    return 2


def _cmd_status(args, repo, info, tr) -> int:
    data = collect_status(repo, info)
    if args.as_json:
        _print_json(data)
    else:
        hosts = []
        if data.get("config"):
            hosts = [
                "%s:%s" % (h["label"], tr.t("on") if h["enabled"] else tr.t("off"))
                for h in data["config"]["hosts"]
            ]
        mcp = data.get("mcp") or {}
        if mcp.get("error"):
            mcp_value = mcp["error"]
        elif not mcp.get("config_present"):
            mcp_value = tr.t("status.not_configured")
        else:
            enabled_names = list(mcp.get("enabled") or [])
            mcp_value = "%d/%d (%s)" % (
                len(enabled_names),
                int(mcp.get("total") or 0),
                ", ".join(enabled_names) or "-",
            )
            if mcp.get("legacy_schema"):
                mcp_value += " [legacy schema 1]"
        memory = data.get("memory") or {}
        memory_value = memory.get("backend", "-")
        if memory.get("mcp_enabled"):
            memory_value += " (mcp=%s available=%s)" % (
                memory.get("mcp_server"),
                tr.t("yes") if memory.get("available") else tr.t("no"),
            )
        sys.stdout.write(
            "%s\n%s\n%s\n%s\n%s\n%s\n%s\n"
            % (
                tr.t("status.title", version=info.version, source=info.source),
                tr.t("status.repo", repo=repo),
                tr.t("status.initialized", value=tr.t("yes") if data["initialized"] else tr.t("no")),
                tr.t("status.hosts", value=", ".join(hosts) or "-"),
                tr.t("status.mcp", value=mcp_value),
                tr.t("status.memory", value=memory_value),
                tr.t("status.lock", value=(data.get("lock") or {}).get("kit_version", "-")),
            )
        )
        errors = data.get("error_messages") or []
        if errors:
            sys.stdout.write(tr.t("status.errors", value="; ".join(str(e) for e in errors)) + "\n")
    return 0


def _cmd_doctor(args, repo, tr) -> int:
    data = collect_doctor(repo)
    if args.as_json:
        _print_json(data)
    else:
        for check in data["checks"]:
            label = tr.t("doctor.ok") if check["ok"] else tr.t("doctor.warn")
            sys.stdout.write("%s %-18s %s\n" % (label, check["name"], check["detail"]))
    return 0


def _cmd_init(args, repo, tr) -> int:
    data = run_init(
        repo,
        tr,
        languages=args.languages,
        hosts=args.hosts,
        mcp=args.mcp,
        memory=getattr(args, "memory", None),
        with_hooks=bool(getattr(args, "with_hooks", False)),
        with_root_docs=bool(getattr(args, "with_root_docs", False)),
    )
    for path in data.get("written") or []:
        sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
    if data.get("hook_path"):
        sys.stdout.write(tr.t("msg.init_hook", path=data["hook_path"]) + "\n")
    if data.get("memory_backend"):
        sys.stdout.write(tr.t("msg.memory_backend", backend=data["memory_backend"]) + "\n")
        if data.get("memory_install_hint"):
            sys.stdout.write(
                tr.t("msg.memory_install_hint", hint=data["memory_install_hint"]) + "\n"
            )
    sys.stdout.write(tr.t("msg.init_done", repo=data.get("repo", repo)) + "\n")
    return 0


def _cmd_adopt(args, repo, tr) -> int:
    if args.check and args.write:
        sys.stderr.write("agents-kit: %s\n" % tr.t("err.adopt_conflict"))
        return 2
    data = run_adopt(
        repo,
        check=bool(args.check),
        write=bool(args.write),
        from_opencode=bool(getattr(args, "from_opencode", False)),
        from_mcp=bool(getattr(args, "from_mcp", False)),
    )
    sys.stdout.write(tr.t("adopt.title", repo=repo) + "\n")
    targets_info = data.get("targets") or {}
    mcp_info = data.get("mcp") or {}
    targets_value = targets_info.get("path") or "-"
    if targets_info.get("legacy"):
        targets_value += " [legacy schema %s]" % targets_info.get("schema")
    sys.stdout.write(tr.t("adopt.targets", value=targets_value) + "\n")
    mcp_value = mcp_info.get("path") or "-"
    if mcp_info.get("legacy_schema"):
        mcp_value += " [legacy schema 1; migratable to schema 2]"
    elif mcp_info.get("present"):
        mcp_value += " [schema %s]" % mcp_info.get("schema")
    sys.stdout.write(tr.t("adopt.mcp", value=mcp_value) + "\n")
    for info in (targets_info, mcp_info):
        if info.get("error"):
            sys.stdout.write(tr.t("adopt.error", value=info["error"]) + "\n")
    if data.get("imported"):
        sys.stdout.write(tr.t("adopt.imported", value=", ".join(data["imported"])) + "\n")
    if data.get("import_skipped"):
        sys.stdout.write(tr.t("adopt.import_skipped", value=", ".join(data["import_skipped"])) + "\n")
    if args.write:
        written = data.get("written") or []
        if written:
            sys.stdout.write(tr.t("adopt.migrated", value=", ".join(written)) + "\n")
        else:
            sys.stdout.write(tr.t("adopt.none") + "\n")
    return 0


def _cmd_sync(args, repo, tr) -> int:
    data = run_sync(
        repo,
        tr,
        dry_run=bool(args.dry_run),
        show_diff=bool(args.diff),
        source=args.source,
        target_root=args.target_root,
        targets=args.targets,
        prune=bool(args.prune),
        worktrees=bool(getattr(args, "worktrees", False)),
        force=bool(getattr(args, "force", False)),
        launchers=bool(getattr(args, "launchers", False)),
    )
    if data.get("worktrees") is not None:
        for item in data["worktrees"]:
            sys.stdout.write(
                tr.t("worktree.header", path=item.get("worktree") or item.get("repo", "")) + "\n"
            )
            _emit_sync_result(item, tr, show_diff=bool(args.diff), prune=bool(args.prune))
    else:
        _emit_sync_result(data, tr, show_diff=bool(args.diff), prune=bool(args.prune))
    return 0


def _run_upgrade_modes(
    args,
    repo,
    info,
    tr,
    plan_fn,
    rejects_fn,
    apply_fn,
    emit_plan,
    emit_rejects,
    emit_apply,
) -> int:
    dry_run = bool(getattr(args, "dry_run", False))
    write_rejects = bool(getattr(args, "write_rejects", False))
    if dry_run and write_rejects:
        raise ConfigError(tr.t("err.upgrade_write_rejects_dry_run"))
    to_version = getattr(args, "to_version", None)
    dev_mode = info.source == "dev"
    if dry_run:
        data = plan_fn(repo, tr, to_version=to_version, dev_mode=dev_mode)
        if args.as_json:
            _print_json(data)
        else:
            emit_plan(data, tr)
        return 0 if data.get("ok") else 1
    if write_rejects:
        data = rejects_fn(repo, tr, to_version=to_version, dev_mode=dev_mode)
        if args.as_json:
            _print_json(data)
        else:
            emit_rejects(data, tr)
        return 0
    data = apply_fn(repo, tr, to_version=to_version, dev_mode=dev_mode)
    if args.as_json:
        _print_json(data)
    else:
        emit_apply(data, tr)
    return 0 if data.get("applied") else 1


def _cmd_workspace(args, repo, info, tr) -> int:
    action = getattr(args, "workspace_command", None)
    if action is None:
        sys.stderr.write("agents-kit: %s\n" % tr.t("err.workspace_action_required"))
        return 2
    if action == "init":
        data = workspace_init(
            repo,
            tr,
            root_id=getattr(args, "workspace_id", None),
            dry_run=bool(getattr(args, "dry_run", False)),
        )
        if args.as_json:
            _print_json(data)
        else:
            for path in data.get("written") or []:
                key = "msg.would_write" if data.get("dry_run") else "msg.wrote"
                sys.stdout.write(tr.t(key, path=path) + "\n")
            sys.stdout.write(
                tr.t(
                    "workspace.init_done",
                    root=data.get("root_id", "-"),
                    members=len(data.get("members") or []),
                )
                + "\n"
            )
        return 0
    if action == "adopt":
        data = workspace_adopt(
            repo,
            tr,
            check=bool(getattr(args, "check", False)),
            write=bool(getattr(args, "write", False)),
            root_id=getattr(args, "workspace_id", None),
            inherit=getattr(args, "inherit", None),
        )
        if args.as_json:
            _print_json(data)
        else:
            sys.stdout.write(tr.t("workspace.adopt_title", repo=data["repo"]) + "\n")
            if data.get("manifest_present"):
                sys.stdout.write(
                    tr.t(
                        "workspace.adopt_existing",
                        value=tr.t("yes") if data.get("valid", True) else tr.t("no"),
                    )
                    + "\n"
                )
            else:
                sys.stdout.write(
                    tr.t(
                        "workspace.adopt_discovered",
                        count=len(data.get("members") or []),
                    )
                    + "\n"
                )
                for member in data.get("members") or []:
                    inherit_value = ",".join(member.get("inherit") or []) or "-"
                    sys.stdout.write(
                        tr.t(
                            "workspace.adopt_member",
                            id=member.get("id"),
                            path=member.get("path"),
                            parent=member.get("parent") or "-",
                            inherit=inherit_value,
                        )
                        + "\n"
                    )
            for item in data.get("skipped") or []:
                sys.stderr.write(
                    "agents-kit: warning: %s\n"
                    % tr.t(
                        "workspace.adopt_skipped",
                        path=item.get("path", ""),
                        reason=item.get("reason", ""),
                    )
                )
            for path in data.get("written") or []:
                sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
            for path in data.get("would_write") or []:
                sys.stdout.write(tr.t("msg.would_write", path=path) + "\n")
            if not data.get("written") and not data.get("would_write"):
                sys.stdout.write(tr.t("workspace.adopt_no_changes") + "\n")
            for line in _human_findings(data.get("findings") or [], tr):
                sys.stdout.write(line + "\n")
        return 0 if data.get("valid", True) else 1
    if action == "promote-memory":
        data = workspace_promote_memory(
            repo,
            tr,
            source_member=getattr(args, "source_member", None),
            target_member=getattr(args, "target_member", None),
            files=getattr(args, "files", None),
            mode=getattr(args, "mode", "merge"),
            force=bool(getattr(args, "force", False)),
            write=bool(getattr(args, "write", False)),
            show_diff=bool(getattr(args, "diff", False)),
        )
        if args.as_json:
            _print_json(data)
        else:
            if args.diff:
                _write_diff(data.get("diff"))
            sys.stdout.write(
                tr.t(
                    "workspace.promote_title",
                    source=data.get("from", "-"),
                    target=data.get("to", "-"),
                    mode=data.get("mode", "merge"),
                )
                + "\n"
            )
            for item in data.get("files") or []:
                line = tr.t(
                    "workspace.promote_file",
                    action=item.get("action", "-"),
                    path=item.get("target_path", "-"),
                )
                if item.get("reason"):
                    line += " - %s" % item["reason"]
                sys.stdout.write(line + "\n")
            if data.get("conflicts"):
                sys.stdout.write(
                    tr.t("workspace.promote_conflicts", count=len(data["conflicts"])) + "\n"
                )
            for path in data.get("written") or []:
                sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
            for path in data.get("would_write") or []:
                sys.stdout.write(tr.t("msg.would_write", path=path) + "\n")
            if data.get("ok") and not data.get("written") and not data.get("would_write"):
                sys.stdout.write(tr.t("workspace.promote_no_changes") + "\n")
            if data.get("ok") and data.get("applied"):
                sys.stdout.write(tr.t("workspace.promote_next_done", node=data.get("to", "-")) + "\n")
            elif data.get("ok") and data.get("would_write"):
                sys.stdout.write(tr.t("workspace.promote_next_write", node=data.get("to", "-")) + "\n")
        return 0 if data.get("ok") else 1
    if action == "lock":
        data = workspace_lock(
            repo,
            tr,
            write=bool(getattr(args, "write", False)),
        )
        if args.as_json:
            _print_json(data)
        else:
            _emit_workspace_lock(data, tr)
        return 0
    if action == "upgrade":
        return _run_upgrade_modes(
            args,
            repo,
            info,
            tr,
            plan_workspace_upgrade,
            write_workspace_upgrade_rejects,
            apply_workspace_upgrade,
            _emit_workspace_upgrade_plan,
            _emit_workspace_upgrade_rejects,
            _emit_workspace_upgrade_apply,
        )
    if action == "list":
        data = workspace_list(repo, tr, node_id=args.node)
        if args.as_json:
            _print_json(data)
        else:
            for member in data.get("members") or []:
                inherit = ",".join(member.get("inherit") or []) or "-"
                ancestors = ",".join(member.get("ancestors") or []) or "-"
                sys.stdout.write(
                    "%s path=%s parent=%s depth=%s inherit=%s ancestors=%s targets=%s\n"
                    % (
                        member.get("id"),
                        member.get("path"),
                        member.get("parent") or "-",
                        member.get("depth"),
                        inherit,
                        ancestors,
                        tr.t("yes") if member.get("has_targets") else tr.t("no"),
                    )
                )
            for line in _human_findings(data.get("findings") or [], tr):
                sys.stdout.write(line + "\n")
        return 0 if data.get("valid") else 1
    if action == "validate":
        data = workspace_validate(repo, tr)
        if args.as_json:
            _print_json(data)
        else:
            findings = data.get("findings") or []
            if not findings:
                sys.stdout.write(tr.t("msg.workspace_validate_ok") + "\n")
            else:
                for line in _human_findings(findings, tr):
                    sys.stdout.write(line + "\n")
        return 0 if data.get("valid") else 1
    if action == "check":
        data = workspace_check(repo, tr, node_id=args.node)
        if args.as_json:
            _print_json(data)
        else:
            findings = data.get("findings") or []
            if not findings:
                sys.stdout.write(tr.t("msg.workspace_check_ok") + "\n")
            else:
                for line in _human_findings(findings, tr):
                    sys.stdout.write(line + "\n")
        return 0 if data.get("ok") else 1
    if action == "sync":
        data = workspace_sync(
            repo,
            tr,
            dry_run=bool(args.dry_run),
            show_diff=bool(args.diff),
            node_id=args.node,
            prune=bool(args.prune),
            force=bool(getattr(args, "force", False)),
        )
        if args.as_json:
            _print_json(data)
        else:
            _emit_workspace_sync_result(
                data, tr, show_diff=bool(args.diff), prune=bool(args.prune)
            )
        return 0


def _cmd_packs(args, repo, info, tr) -> int:
    action = getattr(args, "packs_command", None)
    if action is None:
        sys.stderr.write("agents-kit: %s\n" % tr.t("err.packs_action_required"))
        return 2
    if action == "list":
        data = collect_packs_list(tr, kind=args.kind)
        if args.as_json:
            _print_json(data)
        else:
            sys.stdout.write(tr.t("packs.list_title") + "\n")
            sys.stdout.write(tr.t("packs.list_profiles", count=len(data["profiles"])) + "\n")
            for profile in data["profiles"]:
                sys.stdout.write(
                    "  %-18s %3d  %s\n"
                    % (profile["name"], profile["pack_count"], profile["description"])
                )
            sys.stdout.write(tr.t("packs.list_entries", count=data["total"]) + "\n")
            for entry in data["entries"]:
                summary = entry.get("summary") or ""
                line = "  %-38s %-7s %s" % (entry.get("id", ""), entry.get("kind", ""), summary)
                if entry.get("requires"):
                    line += " [requires: %s]" % ", ".join(entry["requires"])
                sys.stdout.write(line + "\n")
        return 0
    if action == "info":
        data = collect_pack_info(args.selector, tr)
        if args.as_json:
            _print_json(data)
        else:
            if data.get("type") == "profile":
                sys.stdout.write(tr.t("packs.info_profile", name=data["name"]) + "\n")
                sys.stdout.write(tr.t("packs.info_description", value=data.get("description", "")) + "\n")
                sys.stdout.write(tr.t("packs.info_packs", count=len(data.get("packs") or [])) + "\n")
                for pack_id in data.get("packs") or []:
                    sys.stdout.write("  " + pack_id + "\n")
            else:
                sys.stdout.write(tr.t("packs.info_pack", name=data.get("id", "")) + "\n")
                sys.stdout.write(tr.t("packs.info_kind", value=data.get("kind", "")) + "\n")
                if data.get("category"):
                    sys.stdout.write(tr.t("packs.info_category", value=data["category"]) + "\n")
                if data.get("tier"):
                    sys.stdout.write(tr.t("packs.info_tier", value=data["tier"]) + "\n")
                if data.get("summary"):
                    sys.stdout.write(tr.t("packs.info_summary", value=data["summary"]) + "\n")
                if data.get("tags"):
                    sys.stdout.write(tr.t("packs.info_tags", value=", ".join(data["tags"])) + "\n")
                if data.get("requires"):
                    sys.stdout.write(tr.t("packs.info_requires", value=", ".join(data["requires"])) + "\n")
                if data.get("required_by"):
                    sys.stdout.write(tr.t("packs.info_required_by", value=", ".join(data["required_by"])) + "\n")
                if data.get("profiles"):
                    sys.stdout.write(tr.t("packs.info_profiles", value=", ".join(data["profiles"])) + "\n")
                sys.stdout.write(
                    tr.t("packs.info_installable", value=tr.t("yes") if data.get("installable") else tr.t("no")) + "\n"
                )
                if data.get("files"):
                    sys.stdout.write(tr.t("packs.info_files", count=len(data["files"])) + "\n")
                    for item in data["files"]:
                        sys.stdout.write(
                            tr.t(
                                "packs.info_file_line",
                                destination=item.get("destination", ""),
                                source=item.get("source", ""),
                            )
                            + "\n"
                        )
        return 0
    if action == "install":
        data = run_packs_install(
            repo,
            tr,
            selectors=list(args.selectors or []),
            only=args.only,
            dry_run=bool(args.dry_run),
            show_diff=bool(args.diff),
            force=bool(args.force),
            adopt=bool(getattr(args, "adopt", False)),
            declared=bool(getattr(args, "declared", False)),
            allow_lock=(info.source != "dev"),
        )
        if args.diff:
            _write_diff(data.get("diff"))
        for conflict in data.get("conflicts") or []:
            sys.stdout.write(
                tr.t("msg.packs_conflict", path=conflict.get("path", ""), reason=conflict.get("reason", "")) + "\n"
            )
        for path in data.get("overrides") or []:
            key = "msg.packs_override_dry" if data.get("dry_run") else "msg.packs_override"
            sys.stdout.write(tr.t(key, path=path) + "\n")
        for path in data.get("written") or []:
            if data.get("dry_run"):
                sys.stdout.write(tr.t("msg.would_write", path=path) + "\n")
            else:
                sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
        if data.get("lock_skipped_dev"):
            sys.stderr.write("agents-kit: %s\n" % tr.t("msg.packs_lock_skipped_dev"))
        return 1 if data.get("conflicts") else 0


def _cmd_check(args, repo, tr) -> int:
    data = run_check(
        repo,
        tr,
        source=args.source,
        target_root=args.target_root,
        targets=args.targets,
        nested=bool(args.nested),
        staged=bool(getattr(args, "staged", False)),
        worktrees=bool(getattr(args, "worktrees", False)),
    )
    if args.as_json:
        _print_json(data)
    elif data.get("worktrees") is not None:
        for item in data["worktrees"]:
            sys.stdout.write(
                tr.t("worktree.header", path=item.get("worktree") or item.get("repo", "")) + "\n"
            )
            findings = item.get("findings") or []
            if not findings:
                sys.stdout.write(tr.t("msg.check_ok") + "\n")
            else:
                for line in _human_findings(findings, tr):
                    sys.stdout.write(line + "\n")
    else:
        findings = data.get("findings") or []
        if not findings:
            sys.stdout.write(tr.t("msg.check_ok") + "\n")
        else:
            for line in _human_findings(findings, tr):
                sys.stdout.write(line + "\n")
    return 0 if data.get("ok") else 1


def _cmd_mcp(args, repo, tr) -> int:
    action = getattr(args, "mcp_command", None)
    if action is None:
        sys.stderr.write("agents-kit: %s\n" % tr.t("err.mcp_action_required"))
        return 2
    if action == "list":
        data = collect_mcp_list(
            repo,
            source=getattr(args, "source", None),
            target_root=getattr(args, "target_root", None),
            targets=getattr(args, "targets", None),
        )
        if args.as_json:
            _print_json(data)
        else:
            sys.stdout.write(tr.t("mcp.list_title", repo=data["repo"]) + "\n")
            for entry in data.get("servers") or []:
                sys.stdout.write(_human_server_line(entry, tr) + "\n")
        return 0
    if action == "status":
        data = collect_mcp_status(
            repo,
            source=getattr(args, "source", None),
            target_root=getattr(args, "target_root", None),
            targets=getattr(args, "targets", None),
        )
        explicit_pins = getattr(args, "pins", None)
        default_pins = os.path.join(repo, "scripts", "agents", "mcp-servers.json")
        pins_status = None
        if explicit_pins or os.path.isfile(default_pins):
            pins_status = collect_pin_status(repo, explicit_pins)
            data["pins"] = pins_status
        if args.as_json:
            _print_json(data)
        else:
            sys.stdout.write(tr.t("mcp.status_title", repo=data["repo"]) + "\n")
            for entry in data.get("servers") or []:
                sys.stdout.write(_human_server_line(entry, tr) + "\n")
            generated = data.get("generated") or {}
            for key in ("mcp_json", "opencode"):
                info_gen = generated.get(key) or {}
                sys.stdout.write(
                    tr.t(
                        "mcp.generated_line",
                        path=info_gen.get("path", key),
                        exists=tr.t("yes") if info_gen.get("exists") else tr.t("no"),
                        consistent=tr.t("yes") if info_gen.get("consistent") else tr.t("no"),
                    )
                    + "\n"
                )
            if pins_status:
                sys.stdout.write(
                    tr.t(
                        "mcp.pins_registry",
                        path=pins_status.get("registry", ""),
                        count=len(pins_status.get("servers") or []),
                    )
                    + "\n"
                )
                toolchain = pins_status.get("toolchain") or {}
                sys.stdout.write(
                    tr.t(
                        "mcp.pins_toolchain",
                        npm=toolchain.get("npm") or "absent",
                        pixi=toolchain.get("pixi") or "absent",
                    )
                    + "\n"
                )
                for item in pins_status.get("servers") or []:
                    sys.stdout.write(
                        tr.t(
                            "mcp.pins_server",
                            name=item.get("name", "-"),
                            detail=item.get("detail", ""),
                        )
                        + "\n"
                    )
                canonical = pins_status.get("canonical")
                if canonical and canonical.get("enabled") is not None:
                    sys.stdout.write(
                        tr.t(
                            "mcp.pins_canonical",
                            count=len(canonical.get("enabled") or []),
                            servers=", ".join(canonical.get("enabled") or []),
                        )
                        + "\n"
                    )
                elif canonical and canonical.get("error"):
                    sys.stdout.write(tr.t("mcp.pins_canonical_error", error=canonical.get("error")) + "\n")
            for line in _human_findings(data.get("findings") or [], tr):
                sys.stdout.write(line + "\n")
        return 0
    if action == "pins":
        path = pin_registry_path(repo, getattr(args, "pins", None))
        try:
            with open(path, encoding="utf-8") as handle:
                raw = handle.read()
        except OSError:
            sys.stderr.write(tr.t("mcp.pins_missing", path=path) + "\n")
            return 1
        sys.stdout.write(raw)
        return 0
    if action in ("setup", "sync"):
        data = run_setup(
            repo,
            pins_path=getattr(args, "pins", None),
            force=bool(getattr(args, "force", False)),
        )
        sys.stdout.write(tr.t("mcp.setup_title", pins=data["pins"], mode=data["mode"]) + "\n")
        for item in data.get("servers") or []:
            sys.stdout.write(
                tr.t(
                    "mcp.setup_server",
                    name=item.get("name", "-"),
                    status=item.get("status", "-"),
                    detail=item.get("detail", ""),
                )
                + "\n"
            )
        sys.stdout.write(
            tr.t(
                "mcp.setup_done",
                ready=data.get("ready", 0),
                total=data.get("total", 0),
                changed=data.get("changed", 0),
                present=data.get("present", 0),
                failed=data.get("failed", 0),
                unavailable=data.get("unavailable", 0),
            )
            + "\n"
        )
        return int(data.get("rc", 0))
    if action == "index":
        data = run_index(repo, pins_path=getattr(args, "pins", None))
        if data.get("status") == "ok":
            sys.stdout.write(tr.t("mcp.index_done", server=data.get("server", "-")) + "\n")
        elif data.get("status") == "unavailable":
            sys.stderr.write(tr.t("mcp.index_skip", detail=data.get("detail", "")) + "\n")
        else:
            sys.stderr.write(tr.t("mcp.index_failed", detail=data.get("detail", "")) + "\n")
        return int(data.get("rc", 1))
    if action in ("enable", "disable"):
        enabled = action == "enable"
        data = set_mcp_enabled(repo, args.name, enabled, tr)
        state_key = "mcp.enabled_word" if data.get("enabled") else "mcp.disabled_word"
        sys.stdout.write(
            tr.t("mcp.toggle_done", name=data.get("name"), state=tr.t(state_key)) + "\n"
        )
        sys.stdout.write(tr.t("msg.next_steps") + "\n")
        return 0


def _cmd_dev(args, tr) -> int:
    if getattr(args, "dev_command", None) == "install-cache":
        data = install_cache(args.artifact, tr, allow_unverified=bool(args.allow_unverified))
        name = os.path.basename(data["destination"])
        verified = tr.t("yes") if data.get("checksum_verified") else tr.t("no")
        if data.get("changed"):
            sys.stdout.write(
                tr.t(
                    "dev.cache_installed",
                    name=name,
                    version=data["version"],
                    destination=data["destination"],
                    verified=verified,
                )
                + "\n"
            )
        else:
            sys.stdout.write(tr.t("dev.cache_present", name=name, destination=data["destination"]) + "\n")
        sys.stdout.write(tr.t("dev.cache_hint") + "\n")
        return 0
    sys.stderr.write("agents-kit: %s\n" % tr.t("err.dev_action_required"))
    return 2


def _cmd_recover(args, repo, tr) -> int:
    data = recover_transaction(repo, write=bool(getattr(args, "write", False)))
    if args.as_json:
        _print_json(data)
    else:
        _emit_recover_result(data, tr)
    return 0


def _cmd_upgrade(args, repo, info, tr) -> int:
    return _run_upgrade_modes(
        args,
        repo,
        info,
        tr,
        plan_upgrade,
        write_upgrade_rejects,
        apply_upgrade,
        _emit_upgrade_plan,
        _emit_upgrade_rejects,
        _emit_upgrade_apply,
    )
