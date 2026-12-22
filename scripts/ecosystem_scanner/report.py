"""Source orchestration, report aggregation and JSON/Markdown rendering."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .common import (
    ScanError,
    is_remote_input,
    prepare_source,
    read_text,
    url_slug,
    utc_now,
)
from .constants import DEFAULT_CACHE_SUBDIR, DEFAULT_CONFIG
from .scanner import scan_repository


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
