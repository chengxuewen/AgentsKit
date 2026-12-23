"""Human-readable output emitters for the AgentsKit CLI."""

from __future__ import annotations

import json
import sys
from typing import List

from ..i18n import Translator
from ..services.upgrade import ACTION_ORDER


def _print_json(data) -> None:
    sys.stdout.write(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def _human_server_line(entry, tr: Translator) -> str:
    state = tr.t("on") if entry.get("enabled") else tr.t("off")
    deps = entry.get("dependencies") or {}
    dep_text = ", ".join(
        "%s:%s" % (req, tr.t("yes") if (deps.get(req) or {}).get("ok") else tr.t("no"))
        for req in entry.get("requires") or []
    ) or "-"
    source = entry.get("source") or "-"
    fetch_state = tr.t("mcp.fetch_allowed") if entry.get("allow_fetch", True) else tr.t("mcp.fetch_disabled")
    line = "%s  %-18s kind=%s source=%s deps=[%s] available=%s fetch=%s" % (
        state,
        entry.get("name", ""),
        entry.get("kind", "custom"),
        source,
        dep_text,
        tr.t("yes") if entry.get("available") else tr.t("no"),
        fetch_state,
    )
    if entry.get("error"):
        line += " error=%s" % entry.get("error")
    return line


def _human_findings(findings, tr: Translator) -> List[str]:
    if not findings:
        return [tr.t("mcp.no_findings")]
    lines = []
    for finding in findings:
        lines.append(
            "[%s] %s %s: %s"
            % (finding["severity"], finding["code"], finding["path"], finding["message"])
        )
    return lines


def _emit_sync_result(data, tr: Translator, show_diff: bool = False, prune: bool = False) -> None:
    if show_diff and data.get("diff"):
        sys.stdout.write(data["diff"])
        if not data["diff"].endswith("\n"):
            sys.stdout.write("\n")
    for warning in data.get("warnings") or []:
        sys.stderr.write(
            "agents-kit: warning: %s %s: %s\n"
            % (warning.get("code", "WARNING"), warning.get("path", "-"), warning.get("message", ""))
        )
    if not prune:
        for stale in data.get("stale") or []:
            sys.stderr.write(
                "agents-kit: warning: %s %s: %s\n"
                % (stale.get("code", "ADAPTER_STALE"), stale.get("path", "-"), stale.get("message", ""))
            )
    for path in data.get("written") or []:
        if data.get("dry_run"):
            sys.stdout.write(tr.t("msg.would_write", path=path) + "\n")
        else:
            sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
    for path in data.get("pruned") or []:
        sys.stdout.write(tr.t("msg.pruned", path=path) + "\n")
    for path in data.get("would_prune") or []:
        sys.stdout.write(tr.t("msg.would_prune", path=path) + "\n")
    for path in data.get("cache_pruned") or []:
        sys.stdout.write(tr.t("msg.cache_pruned", path=path) + "\n")
    for path in data.get("cache_would_prune") or []:
        sys.stdout.write(tr.t("msg.cache_would_prune", path=path) + "\n")


def _emit_workspace_lock(data, tr: Translator) -> None:
    sys.stdout.write(tr.t("workspace.lock_title", path=data["lock_path"]) + "\n")
    for member in data.get("members") or []:
        sys.stdout.write(
            tr.t(
                "workspace.lock_member",
                id=member.get("id", "-"),
                path=member.get("path", "-"),
                present=tr.t("yes") if member.get("lock_present") else tr.t("no"),
                version=member.get("kit_version") or "-",
            )
            + "\n"
        )
    for path in data.get("written") or []:
        sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
    for path in data.get("would_write") or []:
        sys.stdout.write(tr.t("msg.would_write", path=path) + "\n")
    if not data.get("written") and not data.get("would_write"):
        sys.stdout.write(tr.t("workspace.lock_no_changes") + "\n")


def _emit_workspace_upgrade_plan(data, tr: Translator) -> None:
    sys.stdout.write(tr.t("workspace.upgrade_title", repo=data["repo"]) + "\n")
    sys.stdout.write(
        tr.t(
            "workspace.upgrade_versions",
            tool=data["tool_version"],
            target=data["target_version"],
        )
        + "\n"
    )
    if data.get("dev_mode"):
        sys.stdout.write(tr.t("upgrade.dev_mode") + "\n")
    summary = ", ".join(
        "%s=%d" % (name, int(data["counts"].get(name, 0))) for name in ACTION_ORDER
    )
    sys.stdout.write(tr.t("upgrade.counts", value=summary) + "\n")
    for member in data.get("members") or []:
        line = tr.t(
            "workspace.upgrade_member",
            id=member.get("id", "-"),
            path=member.get("path", "-"),
            status=member.get("status", "-"),
        )
        if member.get("reason"):
            line += " - %s" % member["reason"]
        sys.stdout.write(line + "\n")
        for item in member.get("actions") or []:
            if item.get("action") == "unchanged":
                continue
            action_line = "  %-16s %s" % (
                item.get("action"),
                (
                    item.get("path", "")
                    if member.get("path", ".") == "."
                    else member.get("path", ".").rstrip("/") + "/" + item.get("path", "")
                ),
            )
            if item.get("pack"):
                action_line += " [%s]" % item["pack"]
            elif item.get("source") == "template":
                action_line += " [%s]" % tr.t("upgrade.template")
            if item.get("reason"):
                action_line += " - %s" % item["reason"]
            sys.stdout.write(action_line + "\n")
    if not any(item.get("action") != "unchanged" for item in data.get("actions") or []):
        sys.stdout.write(tr.t("upgrade.no_changes") + "\n")
    if data.get("unavailable_packs"):
        sys.stdout.write(
            tr.t("upgrade.unavailable_packs", value=", ".join(data["unavailable_packs"])) + "\n"
        )
    sys.stdout.write(tr.t("upgrade.conflicts", count=len(data.get("conflicts") or [])) + "\n")
    if data.get("sync_after_apply"):
        sys.stdout.write(tr.t("workspace.upgrade_next_sync") + "\n")


def _emit_workspace_upgrade_apply(data, tr: Translator) -> None:
    sys.stdout.write(tr.t("workspace.upgrade_apply_title", repo=data["repo"]) + "\n")
    if not data.get("applied"):
        for item in data.get("conflicts") or []:
            line = "  conflict         %s" % item.get("path", "")
            if item.get("reason"):
                line += " - %s" % item["reason"]
            sys.stdout.write(line + "\n")
        for item in data.get("blocked") or []:
            sys.stdout.write(
                "  blocked          %s - %s" % (item.get("id", ""), item.get("reason", ""))
                + "\n"
            )
        if data.get("unavailable_packs"):
            sys.stdout.write(
                tr.t("upgrade.unavailable_packs", value=", ".join(data["unavailable_packs"])) + "\n"
            )
        sys.stdout.write(
            tr.t(
                "workspace.upgrade_blocked",
                conflicts=len(data.get("conflicts") or []),
                blocked=len(data.get("blocked") or []),
                unavailable=len(data.get("unavailable_packs") or []),
            )
            + "\n"
        )
        return
    for path in data.get("written") or []:
        sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
    for path in data.get("deleted") or []:
        sys.stdout.write(tr.t("upgrade.deleted", path=path) + "\n")
    sys.stdout.write(
        tr.t(
            "workspace.upgrade_applied",
            written=len(data.get("written") or []),
            deleted=len(data.get("deleted") or []),
            lock=tr.t("yes") if data.get("workspace_lock_updated") else tr.t("no"),
        )
        + "\n"
    )
    if data.get("sync_after_apply"):
        sys.stdout.write(tr.t("workspace.upgrade_next_sync") + "\n")


def _emit_workspace_upgrade_rejects(data, tr: Translator) -> None:
    sys.stdout.write(tr.t("workspace.upgrade_rejects_title", repo=data["repo"]) + "\n")
    rejects = data.get("rejects") or []
    skipped = data.get("rejects_skipped") or []
    if not rejects and not skipped:
        sys.stdout.write(tr.t("upgrade.no_rejects") + "\n")
    for item in rejects:
        sys.stdout.write(
            tr.t(
                "upgrade.reject_written",
                path=item.get("path", ""),
                reject=item.get("reject_path", ""),
            )
            + "\n"
        )
    for item in skipped:
        sys.stdout.write(
            tr.t(
                "upgrade.reject_skipped",
                path=item.get("path", ""),
                reason=item.get("reason", ""),
            )
            + "\n"
        )
    if data.get("unavailable_packs"):
        sys.stdout.write(
            tr.t("upgrade.unavailable_packs", value=", ".join(data["unavailable_packs"])) + "\n"
        )
    if data.get("conflicts"):
        sys.stdout.write(tr.t("upgrade.next_after_rejects", target=data["target_version"]) + "\n")


def _emit_recover_result(data, tr: Translator) -> None:
    if not data.get("present"):
        if data.get("orphan_cleaned"):
            sys.stdout.write(tr.t("recover.orphan_cleaned") + "\n")
        else:
            sys.stdout.write(tr.t("recover.none") + "\n")
        return
    sys.stdout.write(tr.t("recover.title", path=data.get("journal_path", "-")) + "\n")
    sys.stdout.write(
        tr.t(
            "recover.state",
            state=data.get("state", "-"),
            transaction=data.get("transaction_id", "-"),
        )
        + "\n"
    )
    for item in data.get("entries") or []:
        sys.stdout.write(
            tr.t("recover.entry", action=item.get("action", "-"), path=item.get("path", "-")) + "\n"
        )
    if data.get("state") == "committed":
        sys.stdout.write(tr.t("recover.committed") + "\n")
    if data.get("write"):
        if data.get("state") == "committed":
            sys.stdout.write(tr.t("recover.cleaned") + "\n")
        else:
            sys.stdout.write(
                tr.t(
                    "recover.restored",
                    restored=len(data.get("restored") or []),
                    dirs=len(data.get("removed_dirs") or []),
                )
                + "\n"
            )
    elif data.get("state") == "committed":
        sys.stdout.write(tr.t("recover.plan_cleanup") + "\n")
    else:
        sys.stdout.write(
            tr.t(
                "recover.plan",
                restored=len(data.get("would_restore") or []),
                dirs=len(data.get("would_remove_dirs") or []),
            )
            + "\n"
        )


def _emit_upgrade_plan(data, tr: Translator) -> None:
    sys.stdout.write(tr.t("upgrade.title", repo=data["repo"]) + "\n")
    sys.stdout.write(
        tr.t(
            "upgrade.versions",
            current=data["current_version"] or "-",
            targets=data["targets_version"] or "-",
            tool=data["tool_version"],
            target=data["target_version"],
        )
        + "\n"
    )
    sys.stdout.write(
        tr.t(
            "upgrade.version_updates",
            lock=tr.t("yes") if data["version_updates"]["lock"] else tr.t("no"),
            targets=tr.t("yes") if data["version_updates"]["targets"] else tr.t("no"),
        )
        + "\n"
    )
    if data["dev_mode"]:
        sys.stdout.write(tr.t("upgrade.dev_mode") + "\n")
    summary = ", ".join(
        "%s=%d" % (name, int(data["counts"].get(name, 0))) for name in ACTION_ORDER
    )
    sys.stdout.write(tr.t("upgrade.counts", value=summary) + "\n")
    changes = [item for item in data["actions"] if item["action"] != "unchanged"]
    if changes:
        sys.stdout.write(tr.t("upgrade.actions") + "\n")
        for item in changes:
            line = "  %-16s %s" % (item["action"], item["path"])
            if item.get("pack"):
                line += " [%s]" % item["pack"]
            elif item.get("source") == "template":
                line += " [%s]" % tr.t("upgrade.template")
            if item.get("reason"):
                line += " - %s" % item["reason"]
            sys.stdout.write(line + "\n")
    else:
        sys.stdout.write(tr.t("upgrade.no_changes") + "\n")
    if data.get("unavailable_packs"):
        sys.stdout.write(
            tr.t("upgrade.unavailable_packs", value=", ".join(data["unavailable_packs"])) + "\n"
        )
    sys.stdout.write(tr.t("upgrade.conflicts", count=len(data["conflicts"])) + "\n")
    if data.get("sync_after_apply"):
        sys.stdout.write(tr.t("upgrade.next_sync") + "\n")


def _emit_upgrade_apply(data, tr: Translator) -> None:
    sys.stdout.write(tr.t("upgrade.apply_title", repo=data["repo"]) + "\n")
    sys.stdout.write(
        tr.t(
            "upgrade.versions",
            current=data["current_version"] or "-",
            targets=data["targets_version"] or "-",
            tool=data["tool_version"],
            target=data["target_version"],
        )
        + "\n"
    )
    if not data.get("applied"):
        for item in data.get("conflicts") or []:
            line = "  conflict         %s" % item["path"]
            if item.get("reason"):
                line += " - %s" % item["reason"]
            sys.stdout.write(line + "\n")
        if data.get("unavailable_packs"):
            sys.stdout.write(
                tr.t("upgrade.unavailable_packs", value=", ".join(data["unavailable_packs"])) + "\n"
            )
        sys.stdout.write(
            tr.t(
                "upgrade.blocked",
                conflicts=len(data.get("conflicts") or []),
                unavailable=len(data.get("unavailable_packs") or []),
            )
            + "\n"
        )
        return
    for path in data.get("written") or []:
        sys.stdout.write(tr.t("msg.wrote", path=path) + "\n")
    for path in data.get("deleted") or []:
        sys.stdout.write(tr.t("upgrade.deleted", path=path) + "\n")
    sys.stdout.write(
        tr.t(
            "upgrade.applied",
            written=len(data.get("written") or []),
            deleted=len(data.get("deleted") or []),
        )
        + "\n"
    )
    if data.get("sync_after_apply"):
        sys.stdout.write(tr.t("upgrade.next_sync") + "\n")


def _emit_upgrade_rejects(data, tr: Translator) -> None:
    sys.stdout.write(tr.t("upgrade.rejects_title", repo=data["repo"]) + "\n")
    rejects = data.get("rejects") or []
    skipped = data.get("rejects_skipped") or []
    if not rejects and not skipped:
        sys.stdout.write(tr.t("upgrade.no_rejects") + "\n")
    for item in rejects:
        sys.stdout.write(
            tr.t("upgrade.reject_written", path=item["path"], reject=item["reject_path"]) + "\n"
        )
    for item in skipped:
        sys.stdout.write(
            tr.t("upgrade.reject_skipped", path=item["path"], reason=item.get("reason", "")) + "\n"
        )
    if data.get("unavailable_packs"):
        sys.stdout.write(
            tr.t("upgrade.unavailable_packs", value=", ".join(data["unavailable_packs"])) + "\n"
        )
    if data.get("conflicts"):
        sys.stdout.write(tr.t("upgrade.next_after_rejects", target=data["target_version"]) + "\n")

