"""Command-line entrypoint for scripts/ecosystem_scan.py."""

from __future__ import annotations

import argparse
import os
import sys
from typing import Optional, Sequence

from .common import ScanError, load_project_catalog
from .constants import DEFAULT_CACHE_SUBDIR, DEFAULT_CONFIG, REPO_ROOT
from .report import (
    _counts,
    _license_info,
    _risk_counts,
    _skill_classes,
    build_report,
    load_config,
    normalize_sources,
    write_outputs,
)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Scan external skill/agent repositories for adoption into AgentsKit.")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="watchlist JSON (schema 1); default: .agents/ecosystem-sources.json")
    parser.add_argument("--source", action="append", default=[], help="source URL or local path (repeatable; overrides config list)")
    parser.add_argument("--project-root", default=REPO_ROOT, help="AgentsKit repository root used for catalog comparison (default: %s)" % REPO_ROOT)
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
