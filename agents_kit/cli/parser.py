"""Commands and argparse construction for the AgentsKit CLI."""

from __future__ import annotations

import argparse
from typing import Optional

from .. import TOOL_NAME, __version__
from ..i18n import Translator


def _add_common(parser: argparse.ArgumentParser, suppress: bool, tr: Translator, compact: bool = False) -> None:
    default = argparse.SUPPRESS if suppress else None
    repo_help = tr.t("arg.repo_compact") if compact else tr.t("arg.repo")
    parser.add_argument("--repo", default=default, help=repo_help)
    parser.add_argument("--kit-bin", dest="kit_bin", default=default, help=tr.t("arg.kit_bin"))
    parser.add_argument("--lang", dest="lang", default=argparse.SUPPRESS if suppress else None, help=tr.t("arg.lang"))
    parser.add_argument(
        "-v", "--verbose", action="store_true", default=argparse.SUPPRESS if suppress else False,
        help=tr.t("arg.verbose"),
    )


def _add_pmode(parser: argparse.ArgumentParser, tr: Translator) -> None:
    parser.add_argument("--source", default=None, help=tr.t("arg.source"))
    parser.add_argument("--target-root", dest="target_root", default=None, help=tr.t("arg.target_root"))
    parser.add_argument("--targets", default=None, help=tr.t("arg.targets"))


class _Formatter(argparse.RawDescriptionHelpFormatter):
    """Stable help layout: explicit epilog lines, ~100-column option wrapping."""

    def __init__(self, prog: str) -> None:
        super().__init__(prog, width=100)


def _localize_groups(parser: argparse.ArgumentParser, tr: Translator) -> None:
    if parser._optionals is not None:
        parser._optionals.title = tr.t("help.options")
    if parser._positionals is not None and parser._positionals._group_actions:
        parser._positionals.title = tr.t("help.arguments")
    # Put commands/arguments before global options, matching common CLI help layouts.
    non_options = [
        group for group in parser._action_groups
        if group is not parser._optionals and group._group_actions
    ]
    if non_options:
        parser._action_groups = non_options + [parser._optionals]
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for child in action.choices.values():
                _localize_groups(child, tr)


def build_parser(tr: Translator) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description=tr.t("app.description"),
        epilog=tr.t("app.epilog"),
        formatter_class=_Formatter,
        add_help=False,
    )
    parser.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
    parser.add_argument("-V", "--version", action="version", version="%s %s" % (TOOL_NAME, __version__), help=tr.t("arg.version"))
    _add_common(parser, suppress=False, tr=tr)

    sub = parser.add_subparsers(dest="command", metavar="<command>", title=tr.t("help.commands"))

    def add(name: str, help_key: str, epilog_key: Optional[str] = None):
        kwargs = {
            "help": tr.t(help_key),
            "description": tr.t(help_key),
            "formatter_class": _Formatter,
            "add_help": False,
        }
        if epilog_key:
            kwargs["epilog"] = tr.t(epilog_key)
        p = sub.add_parser(name, **kwargs)
        p.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
        _add_common(p, suppress=True, tr=tr, compact=True)
        return p

    p_init = add("init", "cmd.init", "epilog.init")
    p_init.add_argument("--languages", action="append", default=[], help=tr.t("arg.languages"))
    p_init.add_argument("--hosts", default="opencode,project", help=tr.t("arg.hosts"))
    p_init.add_argument("--with-hooks", action="store_true", help=tr.t("arg.with_hooks"))
    p_init.add_argument("--with-root-docs", dest="with_root_docs", action="store_true", help=tr.t("arg.with_root_docs"))
    p_init.add_argument("--mcp", nargs="?", const="", default=None, help=tr.t("arg.mcp_selection"))
    p_init.add_argument(
        "--memory", nargs="?", const="basic-memory", default=None, help=tr.t("arg.memory")
    )

    p_adopt = add("adopt", "cmd.adopt")
    p_adopt.add_argument("--check", action="store_true", help=tr.t("arg.adopt_check"))
    p_adopt.add_argument("--write", action="store_true", help=tr.t("arg.adopt_write"))
    p_adopt.add_argument("--from-opencode", dest="from_opencode", action="store_true", help=tr.t("arg.adopt_from_opencode"))
    p_adopt.add_argument("--from-mcp", dest="from_mcp", action="store_true", help=tr.t("arg.adopt_from_mcp"))

    p_sync = add("sync", "cmd.sync", "epilog.sync")
    p_sync.add_argument("--dry-run", action="store_true", help=tr.t("arg.dry_run"))
    p_sync.add_argument("--prune", action="store_true", help=tr.t("arg.prune"))
    p_sync.add_argument("--diff", action="store_true", help=tr.t("arg.diff"))
    p_sync.add_argument("--worktrees", action="store_true", help=tr.t("arg.worktrees"))
    p_sync.add_argument("--force", action="store_true", help=tr.t("arg.sync_force"))
    p_sync.add_argument("--launchers", action="store_true", help=tr.t("arg.sync_launchers"))
    _add_pmode(p_sync, tr)

    p_check = add("check", "cmd.check", "epilog.check")
    p_check.add_argument("--staged", action="store_true", help=tr.t("arg.staged"))
    p_check.add_argument("--worktrees", action="store_true", help=tr.t("arg.worktrees"))
    p_check.add_argument("--nested", action="store_true", help=tr.t("arg.nested"))
    p_check.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    _add_pmode(p_check, tr)

    p_status = add("status", "cmd.status")
    p_status.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))

    p_mcp = add("mcp", "cmd.mcp", "epilog.mcp")
    mcp_sub = p_mcp.add_subparsers(
        dest="mcp_command", metavar="<action>", title=tr.t("help.actions")
    )

    def add_mcp_action(name: str, help_key: str):
        action = mcp_sub.add_parser(
            name,
            help=tr.t(help_key),
            description=tr.t(help_key),
            formatter_class=_Formatter,
            add_help=False,
        )
        action.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
        _add_common(action, suppress=True, tr=tr, compact=True)
        return action

    p_mcp_list = add_mcp_action("list", "mcp.action.list")
    p_mcp_list.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    _add_pmode(p_mcp_list, tr)
    p_mcp_status = add_mcp_action("status", "mcp.action.status")
    p_mcp_status.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_mcp_status.add_argument("--pins", default=None, help=tr.t("arg.mcp_pins"))
    _add_pmode(p_mcp_status, tr)
    p_mcp_usage = add_mcp_action("usage", "mcp.action.usage")
    p_mcp_usage.add_argument("--since", default="7d", help=tr.t("arg.usage_since"))
    p_mcp_usage.add_argument("--now", default=None, help=tr.t("arg.usage_now"))
    p_mcp_usage.add_argument("--server", action="append", default=[], help=tr.t("arg.usage_server"))
    p_mcp_usage.add_argument("--all-projects", dest="all_projects", action="store_true", help=tr.t("arg.usage_all_projects"))
    p_mcp_usage.add_argument("--db", default=None, help=tr.t("arg.usage_db"))
    p_mcp_usage.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_mcp_usage.add_argument("--watch", action="store_true", help=tr.t("arg.usage_watch"))
    p_mcp_usage.add_argument("--interval", type=int, default=None, help=tr.t("arg.usage_interval"))
    _add_pmode(p_mcp_usage, tr)
    p_mcp_pins = add_mcp_action("pins", "mcp.action.pins")
    p_mcp_pins.add_argument("--pins", default=None, help=tr.t("arg.mcp_pins"))
    p_mcp_setup = add_mcp_action("setup", "mcp.action.setup")
    p_mcp_setup.add_argument("--force", action="store_true", help=tr.t("arg.mcp_setup_force"))
    p_mcp_setup.add_argument("--pins", default=None, help=tr.t("arg.mcp_pins"))
    p_mcp_sync = add_mcp_action("sync", "mcp.action.sync")
    p_mcp_sync.add_argument("--force", action="store_true", help=tr.t("arg.mcp_setup_force"))
    p_mcp_sync.add_argument("--pins", default=None, help=tr.t("arg.mcp_pins"))
    p_mcp_index = add_mcp_action("index", "mcp.action.index")
    p_mcp_index.add_argument("--pins", default=None, help=tr.t("arg.mcp_pins"))
    p_mcp_enable = add_mcp_action("enable", "mcp.action.enable")
    p_mcp_enable.add_argument("name", help=tr.t("arg.mcp_name"))
    p_mcp_disable = add_mcp_action("disable", "mcp.action.disable")
    p_mcp_disable.add_argument("name", help=tr.t("arg.mcp_name"))

    p_packs = add("packs", "cmd.packs")
    packs_sub = p_packs.add_subparsers(
        dest="packs_command", metavar="<action>", title=tr.t("help.actions")
    )
    p_packs_list = packs_sub.add_parser(
        "list",
        help=tr.t("packs.action.list"),
        description=tr.t("packs.action.list"),
        epilog=tr.t("epilog.packs_list"),
        formatter_class=_Formatter,
        add_help=False,
    )
    p_packs_list.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
    _add_common(p_packs_list, suppress=True, tr=tr, compact=True)
    p_packs_list.add_argument("--kind", default=None, help=tr.t("arg.packs_kind"))
    p_packs_list.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_packs_info = packs_sub.add_parser(
        "info",
        help=tr.t("packs.action.info"),
        description=tr.t("packs.action.info"),
        epilog=tr.t("epilog.packs_info"),
        formatter_class=_Formatter,
        add_help=False,
    )
    p_packs_info.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
    _add_common(p_packs_info, suppress=True, tr=tr, compact=True)
    p_packs_info.add_argument("selector", help=tr.t("arg.packs_selector"))
    p_packs_info.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_packs_install = packs_sub.add_parser(
        "install",
        help=tr.t("packs.action.install"),
        description=tr.t("packs.action.install"),
        epilog=tr.t("epilog.packs_install"),
        formatter_class=_Formatter,
        add_help=False,
    )
    p_packs_install.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
    _add_common(p_packs_install, suppress=True, tr=tr, compact=True)
    p_packs_install.add_argument("selectors", nargs="*", help=tr.t("arg.packs_selectors"))
    p_packs_install.add_argument("--only", default=None, help=tr.t("arg.only"))
    p_packs_install.add_argument("--dry-run", action="store_true", help=tr.t("arg.dry_run"))
    p_packs_install.add_argument("--diff", action="store_true", help=tr.t("arg.diff"))
    p_packs_install.add_argument("--force", action="store_true", help=tr.t("arg.force"))
    p_packs_install.add_argument("--adopt", action="store_true", help=tr.t("arg.adopt_packs"))
    p_packs_install.add_argument("--declared", action="store_true", help=tr.t("arg.packs_declared"))

    p_workspace = add("workspace", "cmd.workspace", "epilog.workspace")
    ws_sub = p_workspace.add_subparsers(
        dest="workspace_command", metavar="<action>", title=tr.t("help.actions")
    )

    def add_ws_action(name: str, help_key: str, epilog_key: str = None):
        kwargs = {
            "help": tr.t(help_key),
            "description": tr.t(help_key),
            "formatter_class": _Formatter,
            "add_help": False,
        }
        if epilog_key:
            kwargs["epilog"] = tr.t(epilog_key)
        action = ws_sub.add_parser(name, **kwargs)
        action.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
        _add_common(action, suppress=True, tr=tr, compact=True)
        return action

    p_ws_init = add_ws_action("init", "workspace.action.init")
    p_ws_init.add_argument("--id", dest="workspace_id", default=None, help=tr.t("arg.workspace_id"))
    p_ws_init.add_argument("--dry-run", action="store_true", help=tr.t("arg.dry_run"))
    p_ws_init.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_adopt = add_ws_action("adopt", "workspace.action.adopt")
    p_ws_adopt.add_argument("--check", action="store_true", help=tr.t("arg.adopt_check"))
    p_ws_adopt.add_argument("--write", action="store_true", help=tr.t("arg.adopt_write"))
    p_ws_adopt.add_argument("--id", dest="workspace_id", default=None, help=tr.t("arg.workspace_id"))
    p_ws_adopt.add_argument("--inherit", default=None, help=tr.t("arg.workspace_inherit"))
    p_ws_adopt.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_promote = add_ws_action("promote-memory", "workspace.action.promote_memory")
    p_ws_promote.add_argument("--from", dest="source_member", default=None, help=tr.t("arg.workspace_from"))
    p_ws_promote.add_argument("--to", dest="target_member", default=None, help=tr.t("arg.workspace_to"))
    p_ws_promote.add_argument("--files", default=None, help=tr.t("arg.workspace_memory_files"))
    p_ws_promote.add_argument("--mode", default="merge", help=tr.t("arg.workspace_memory_mode"))
    p_ws_promote.add_argument("--force", action="store_true", help=tr.t("arg.workspace_force"))
    p_ws_promote.add_argument("--write", action="store_true", help=tr.t("arg.workspace_write"))
    p_ws_promote.add_argument("--diff", action="store_true", help=tr.t("arg.diff"))
    p_ws_promote.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_lock = add_ws_action("lock", "workspace.action.lock")
    p_ws_lock.add_argument("--write", action="store_true", help=tr.t("arg.workspace_write"))
    p_ws_lock.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_upgrade = add_ws_action("upgrade", "workspace.action.upgrade", "epilog.workspace_upgrade")
    p_ws_upgrade.add_argument("--to", dest="to_version", default=None, help=tr.t("arg.to_version"))
    p_ws_upgrade.add_argument("--dry-run", action="store_true", help=tr.t("arg.dry_run"))
    p_ws_upgrade.add_argument("--write-rejects", dest="write_rejects", action="store_true", help=tr.t("arg.write_rejects"))
    p_ws_upgrade.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_list = add_ws_action("list", "workspace.action.list")
    p_ws_list.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_list.add_argument("--node", default=None, help=tr.t("arg.workspace_node"))
    p_ws_validate = add_ws_action("validate", "workspace.action.validate")
    p_ws_validate.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_check = add_ws_action("check", "workspace.action.check")
    p_ws_check.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_check.add_argument("--node", default=None, help=tr.t("arg.workspace_node"))
    p_ws_sync = add_ws_action("sync", "workspace.action.sync")
    p_ws_sync.add_argument("--dry-run", action="store_true", help=tr.t("arg.dry_run"))
    p_ws_sync.add_argument("--prune", action="store_true", help=tr.t("arg.prune"))
    p_ws_sync.add_argument("--diff", action="store_true", help=tr.t("arg.diff"))
    p_ws_sync.add_argument("--force", action="store_true", help=tr.t("arg.sync_force"))
    p_ws_sync.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))
    p_ws_sync.add_argument("--node", default=None, help=tr.t("arg.workspace_node"))

    p_recover = add("recover", "cmd.recover", "epilog.recover")
    p_recover.add_argument("--write", action="store_true", help=tr.t("arg.recover_write"))
    p_recover.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))

    p_upgrade = add("upgrade", "cmd.upgrade", "epilog.upgrade")
    p_upgrade.add_argument("--to", dest="to_version", default=None, help=tr.t("arg.to_version"))
    p_upgrade.add_argument("--dry-run", action="store_true", help=tr.t("arg.dry_run"))
    p_upgrade.add_argument("--write-rejects", dest="write_rejects", action="store_true", help=tr.t("arg.write_rejects"))
    p_upgrade.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))

    p_doctor = add("doctor", "cmd.doctor")
    p_doctor.add_argument("--json", dest="as_json", action="store_true", help=tr.t("arg.json"))

    p_dev = add("dev", "cmd.dev")
    dev_sub = p_dev.add_subparsers(
        dest="dev_command", metavar="<dev-command>", title=tr.t("help.actions")
    )
    p_cache = dev_sub.add_parser(
        "install-cache",
        help=tr.t("dev.cache_help"),
        description=tr.t("dev.cache_help"),
        formatter_class=_Formatter,
        add_help=False,
    )
    p_cache.add_argument("-h", "--help", action="help", help=tr.t("arg.help"))
    _add_common(p_cache, suppress=True, tr=tr, compact=True)
    p_cache.add_argument("artifact", nargs="?", help=tr.t("arg.artifact"))
    p_cache.add_argument("--allow-unverified", dest="allow_unverified", action="store_true", help=tr.t("arg.allow_unverified"))

    _localize_groups(parser, tr)
    return parser

