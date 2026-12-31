"""Load and validate .agents/targets.json and .agents/kit.lock."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from . import LOCK_SCHEMA, PROTOCOL_SCHEMA
from .memory import parse_memory_config
from .model import (
    DEFAULT_MAX_CHUNK_ENTRIES,
    DEFAULT_MAX_FILE_BYTES,
    DEFAULT_MAX_STATUS_BYTES,
    DEFAULT_ROOT_DOC_MARKERS,
    MEMORY_LINT_PROFILES,
    ROLE_FIELD_POLICIES,
    ROOT_DOC_ROLES,
    ROOT_DOC_SKILLS_SUMMARIES,
    RULE_LINT_PROFILES,
    SKILL_LINT_PROFILES,
    SKILL_TRIGGER_SEVERITIES,
    DEFAULT_GENERATED_PATHS,
    GOVERNANCE_LINT_PROFILES,
    LockFile,
    GovernanceLintSpec,
    MemoryLintSpec,
    MemorySpec,
    ProjectConfig,
    RoleFieldsSpec,
    RootDocsSpec,
    RuleLintSpec,
    SkillLintSpec,
    TargetSpec,
)

TARGETS_REL = os.path.join(".agents", "targets.json")
LOCK_REL = os.path.join(".agents", "kit.lock")

# Legacy target locations seen across owner repos; read-only compatibility order.
LEGACY_TARGETS_RELS = (
    TARGETS_REL,
    os.path.join(".agents", "agents", "targets.json"),
    os.path.join("scripts", "agent-targets.json"),
    os.path.join("scripts", "agents", "agent-targets.json"),
)


class ConfigError(ValueError):
    """Invalid or unsupported configuration."""


def load_json(path: str) -> Any:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except OSError as exc:
        raise ConfigError("cannot read %s: %s" % (path, exc))
    except ValueError as exc:
        raise ConfigError("invalid JSON in %s: %s" % (path, exc))


DELIVERY_SURFACES = ("rules", "skills", "agents")
DELIVERY_MODES = ("native", "copy", "symlink")


def _string_list(data: Dict[str, Any], key: str, default: Any = None) -> List[str]:
    raw = data.get(key, default)
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ConfigError("targets %s must be a list of strings" % key)
    out: List[str] = []
    for value in raw:
        if not isinstance(value, str):
            raise ConfigError("targets %s entries must be strings" % key)
        out.append(value)
    return out


def _validate_host_extra(label: str, extra: Dict[str, Any]) -> None:
    if "delivery" in extra:
        delivery = extra.get("delivery")
        if not isinstance(delivery, dict):
            raise ConfigError("host %s delivery must be an object" % label)
        for surface, mode in delivery.items():
            if surface not in DELIVERY_SURFACES:
                raise ConfigError("host %s delivery has unknown surface %r" % (label, surface))
            if not isinstance(mode, str) or mode.strip().lower() not in DELIVERY_MODES:
                raise ConfigError(
                    "host %s delivery.%s must be one of %s" % (label, surface, ", ".join(DELIVERY_MODES))
                )
    if "mcp_format" in extra:
        value = extra.get("mcp_format")
        if not isinstance(value, str) or value.strip().lower() not in ("auto", "v1", "v2"):
            raise ConfigError("host %s mcp_format must be one of auto, v1, v2" % label)
    for key in list(extra.keys()):
        if key.endswith("_delivery"):
            surface = key[: -len("_delivery")]
            if surface not in DELIVERY_SURFACES:
                raise ConfigError("host %s has unknown delivery option %s" % (label, key))
            mode = extra.get(key)
            if not isinstance(mode, str) or mode.strip().lower() not in DELIVERY_MODES:
                raise ConfigError(
                    "host %s %s must be one of %s" % (label, key, ", ".join(DELIVERY_MODES))
                )


def _parse_hosts(raw_hosts: Any) -> List[TargetSpec]:
    if not isinstance(raw_hosts, list):
        raise ConfigError("targets hosts[] must be a list")
    hosts: List[TargetSpec] = []
    for item in raw_hosts:
        if not isinstance(item, dict):
            raise ConfigError("each host entry must be an object")
        label = item.get("label")
        kind = item.get("kind") or label
        if not isinstance(label, str) or not label.strip() or not isinstance(kind, str) or not kind.strip():
            raise ConfigError("host entry requires string label and kind")
        if "enabled" in item and not isinstance(item.get("enabled"), bool):
            raise ConfigError("host %s enabled must be a boolean" % label)
        if "file" in item and item.get("file") is not None and not isinstance(item.get("file"), str):
            raise ConfigError("host %s file must be a string" % label)
        surfaces_raw = item.get("surfaces")
        if surfaces_raw is None:
            surfaces: List[str] = []
        elif isinstance(surfaces_raw, list) and all(isinstance(s, str) for s in surfaces_raw):
            surfaces = list(surfaces_raw)
        else:
            raise ConfigError("host %s surfaces must be a list of strings" % label)
        known = {"label", "kind", "enabled", "file", "surfaces"}
        extra = {k: v for k, v in item.items() if k not in known}
        _validate_host_extra(str(label), extra)
        hosts.append(
            TargetSpec(
                label=str(label),
                kind=str(kind),
                enabled=bool(item.get("enabled", True)),
                file=item.get("file"),
                surfaces=surfaces,
                extra=extra,
            )
        )
    return hosts


ROOT_DOC_MARKER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def _parse_root_docs(raw: Any, present: bool = False) -> RootDocsSpec:
    if not present:
        return RootDocsSpec()
    if not isinstance(raw, dict):
        raise ConfigError("targets root_docs must be an object")
    allowed = {"markers", "managed", "skills_summary", "max_bytes"}
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets root_docs has unknown field(s): %s" % ", ".join(unknown))
    markers = dict(DEFAULT_ROOT_DOC_MARKERS)
    if "markers" in raw:
        raw_markers = raw.get("markers")
        if not isinstance(raw_markers, dict):
            raise ConfigError("targets root_docs markers must be an object")
        unknown_roles = sorted(set(raw_markers.keys()) - set(ROOT_DOC_ROLES))
        if unknown_roles:
            raise ConfigError(
                "targets root_docs markers has unknown role(s): %s" % ", ".join(unknown_roles)
            )
        for role, value in raw_markers.items():
            if not isinstance(value, str) or not ROOT_DOC_MARKER_RE.match(value):
                raise ConfigError(
                    "targets root_docs markers.%s must match [A-Za-z0-9][A-Za-z0-9_.-]*" % role
                )
            markers[role] = value
        if len(set(markers.values())) != len(markers):
            raise ConfigError("targets root_docs markers must be unique across roles")
    managed = list(ROOT_DOC_ROLES)
    if "managed" in raw:
        raw_managed = raw.get("managed")
        if not isinstance(raw_managed, list) or not all(isinstance(item, str) for item in raw_managed):
            raise ConfigError("targets root_docs managed must be a list of roles")
        unknown_roles = sorted(set(raw_managed) - set(ROOT_DOC_ROLES))
        if unknown_roles:
            raise ConfigError(
                "targets root_docs managed has unknown role(s): %s" % ", ".join(unknown_roles)
            )
        if len(raw_managed) != len(set(raw_managed)):
            raise ConfigError("targets root_docs managed contains duplicate roles")
        managed = list(raw_managed)
    skills_summary = "full"
    if "skills_summary" in raw:
        value = raw.get("skills_summary")
        if not isinstance(value, str) or value not in ROOT_DOC_SKILLS_SUMMARIES:
            raise ConfigError(
                "targets root_docs skills_summary must be one of: %s"
                % ", ".join(ROOT_DOC_SKILLS_SUMMARIES)
            )
        skills_summary = value
    max_bytes: Optional[int] = None
    if "max_bytes" in raw:
        value = raw.get("max_bytes")
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ConfigError("targets root_docs max_bytes must be a positive integer")
        max_bytes = value
    return RootDocsSpec(
        markers=markers,
        managed=managed,
        skills_summary=skills_summary,
        max_bytes=max_bytes,
    )


def _parse_role_fields(raw: Any, present: bool = False) -> RoleFieldsSpec:
    if not present:
        return RoleFieldsSpec()
    if not isinstance(raw, dict):
        raise ConfigError("targets role_fields must be an object")
    unknown = sorted(set(raw.keys()) - {"policy"})
    if unknown:
        raise ConfigError("targets role_fields has unknown field(s): %s" % ", ".join(unknown))
    policy = raw.get("policy", "warn")
    if not isinstance(policy, str) or policy not in ROLE_FIELD_POLICIES:
        raise ConfigError(
            "targets role_fields policy must be one of: %s" % ", ".join(ROLE_FIELD_POLICIES)
        )
    return RoleFieldsSpec(policy=policy)


def _positive_int_field(raw: Dict[str, Any], key: str, default: int) -> int:
    if key not in raw:
        return default
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConfigError("targets memory_lint %s must be a positive integer" % key)
    return value


def _parse_memory_lint(raw: Any, present: bool = False) -> MemoryLintSpec:
    if not present:
        return MemoryLintSpec()
    if not isinstance(raw, dict):
        raise ConfigError("targets memory_lint must be an object")
    allowed = {
        "profile", "allow_ids", "evidence_lint",
        "max_status_bytes", "max_file_bytes", "max_chunk_entries",
    }
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets memory_lint has unknown field(s): %s" % ", ".join(unknown))
    profile = raw.get("profile", "off")
    if not isinstance(profile, str) or profile not in MEMORY_LINT_PROFILES:
        raise ConfigError(
            "targets memory_lint profile must be one of: %s" % ", ".join(MEMORY_LINT_PROFILES)
        )
    allow_ids = []
    if "allow_ids" in raw:
        value = raw.get("allow_ids")
        if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
            raise ConfigError("targets memory_lint allow_ids must be a list of non-empty strings")
        allow_ids = [item.strip() for item in value]
    evidence_lint = False
    if "evidence_lint" in raw:
        value = raw.get("evidence_lint")
        if not isinstance(value, bool):
            raise ConfigError("targets memory_lint evidence_lint must be a boolean")
        evidence_lint = value
    return MemoryLintSpec(
        profile=profile,
        allow_ids=allow_ids,
        evidence_lint=evidence_lint,
        max_status_bytes=_positive_int_field(raw, "max_status_bytes", DEFAULT_MAX_STATUS_BYTES),
        max_file_bytes=_positive_int_field(raw, "max_file_bytes", DEFAULT_MAX_FILE_BYTES),
        max_chunk_entries=_positive_int_field(raw, "max_chunk_entries", DEFAULT_MAX_CHUNK_ENTRIES),
    )


def _parse_skill_lint(raw: Any, present: bool = False) -> SkillLintSpec:
    if not present:
        return SkillLintSpec()
    if not isinstance(raw, dict):
        raise ConfigError("targets skill_lint must be an object")
    allowed = {"profile", "triggers_file", "triggers_severity", "allow_commands", "allow_paths"}
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets skill_lint has unknown field(s): %s" % ", ".join(unknown))
    profile = raw.get("profile", "off")
    if not isinstance(profile, str) or profile not in SKILL_LINT_PROFILES:
        raise ConfigError(
            "targets skill_lint profile must be one of: %s" % ", ".join(SKILL_LINT_PROFILES)
        )
    triggers_file: Optional[str] = None
    if "triggers_file" in raw and raw.get("triggers_file") not in (None, ""):
        value = raw.get("triggers_file")
        if not isinstance(value, str):
            raise ConfigError("targets skill_lint triggers_file must be a relative path string")
        normalized = value.strip().replace("\\", "/")
        parts = normalized.split("/") if normalized else []
        if (
            not normalized
            or normalized.startswith("/")
            or ":" in parts[0]
            or any(part in ("", ".", "..") for part in parts)
        ):
            raise ConfigError("targets skill_lint triggers_file must be a safe relative path under skills/")
        triggers_file = normalized
    triggers_severity = raw.get("triggers_severity", "warning")
    if not isinstance(triggers_severity, str) or triggers_severity not in SKILL_TRIGGER_SEVERITIES:
        raise ConfigError(
            "targets skill_lint triggers_severity must be one of: %s"
            % ", ".join(SKILL_TRIGGER_SEVERITIES)
        )
    allow_commands = []
    if "allow_commands" in raw:
        value = raw.get("allow_commands")
        if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
            raise ConfigError("targets skill_lint allow_commands must be a list of non-empty strings")
        allow_commands = [item.strip() for item in value]
    allow_paths = []
    if "allow_paths" in raw:
        value = raw.get("allow_paths")
        if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
            raise ConfigError("targets skill_lint allow_paths must be a list of non-empty strings")
        allow_paths = [item.strip() for item in value]
    return SkillLintSpec(
        profile=profile,
        triggers_file=triggers_file,
        triggers_severity=triggers_severity,
        allow_commands=allow_commands,
        allow_paths=allow_paths,
    )


def _parse_rule_lint(raw: Any, present: bool = False) -> RuleLintSpec:
    if not present:
        return RuleLintSpec()
    if not isinstance(raw, dict):
        raise ConfigError("targets rule_lint must be an object")
    allowed = {"profile", "allow_ids", "allow_paths", "mcp_router_rule"}
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets rule_lint has unknown field(s): %s" % ", ".join(unknown))
    profile = raw.get("profile", "off")
    if not isinstance(profile, str) or profile not in RULE_LINT_PROFILES:
        raise ConfigError(
            "targets rule_lint profile must be one of: %s" % ", ".join(RULE_LINT_PROFILES)
        )
    allow_ids = []
    if "allow_ids" in raw:
        value = raw.get("allow_ids")
        if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
            raise ConfigError("targets rule_lint allow_ids must be a list of non-empty strings")
        allow_ids = [item.strip() for item in value]
    allow_paths = []
    if "allow_paths" in raw:
        value = raw.get("allow_paths")
        if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
            raise ConfigError("targets rule_lint allow_paths must be a list of non-empty strings")
        allow_paths = [item.strip() for item in value]
    router: Optional[str] = None
    if "mcp_router_rule" in raw and raw.get("mcp_router_rule") not in (None, ""):
        value = raw.get("mcp_router_rule")
        if not isinstance(value, str):
            raise ConfigError("targets rule_lint mcp_router_rule must be a relative path string")
        normalized = value.strip().replace("\\", "/")
        parts = normalized.split("/") if normalized else []
        if (
            not normalized
            or normalized.startswith("/")
            or ":" in parts[0]
            or any(part in ("", ".", "..") for part in parts)
        ):
            raise ConfigError("targets rule_lint mcp_router_rule must be a safe relative path under source")
        router = normalized
    return RuleLintSpec(
        profile=profile,
        allow_ids=allow_ids,
        allow_paths=allow_paths,
        mcp_router_rule=router,
    )


def _parse_governance_lint(raw: Any, present: bool = False) -> GovernanceLintSpec:
    if not present:
        return GovernanceLintSpec()
    if not isinstance(raw, dict):
        raise ConfigError("targets governance_lint must be an object")
    allowed = {"profile", "require_acceptance", "generated_tracked", "generated_paths"}
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets governance_lint has unknown field(s): %s" % ", ".join(unknown))
    profile = raw.get("profile", "off")
    if not isinstance(profile, str) or profile not in GOVERNANCE_LINT_PROFILES:
        raise ConfigError(
            "targets governance_lint profile must be one of: %s"
            % ", ".join(GOVERNANCE_LINT_PROFILES)
        )
    require_acceptance = False
    if "require_acceptance" in raw:
        value = raw.get("require_acceptance")
        if not isinstance(value, bool):
            raise ConfigError("targets governance_lint require_acceptance must be a boolean")
        require_acceptance = value
    generated_tracked = False
    if "generated_tracked" in raw:
        value = raw.get("generated_tracked")
        if not isinstance(value, bool):
            raise ConfigError("targets governance_lint generated_tracked must be a boolean")
        generated_tracked = value
    generated_paths = list(DEFAULT_GENERATED_PATHS)
    if "generated_paths" in raw:
        value = raw.get("generated_paths")
        if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
            raise ConfigError("targets governance_lint generated_paths must be a list of non-empty strings")
        generated_paths = []
        for item in value:
            normalized = item.strip().replace("\\", "/")
            parts = normalized.split("/") if normalized else []
            if (
                not normalized
                or normalized.startswith("/")
                or ":" in parts[0]
                or any(part in ("", ".", "..") for part in parts)
            ):
                raise ConfigError(
                    "targets governance_lint generated_paths entries must be safe relative paths"
                )
            generated_paths.append(normalized)
    return GovernanceLintSpec(
        profile=profile,
        require_acceptance=require_acceptance,
        generated_tracked=generated_tracked,
        generated_paths=generated_paths,
    )


def _parse_repo_templates(raw: Any, present: bool = False) -> Dict[str, Any]:
    if not present:
        return {}
    if not isinstance(raw, dict):
        raise ConfigError("targets repo_templates must be an object")

    def safe_rel(value: Any, label: str) -> str:
        if not isinstance(value, str):
            raise ConfigError("%s must be a relative path string" % label)
        normalized = value.strip().replace("\\", "/")
        parts = normalized.split("/") if normalized else []
        if (
            not normalized
            or normalized.startswith("/")
            or ":" in parts[0]
            or any(part in ("", ".", "..") for part in parts)
        ):
            raise ConfigError("%s must be a safe relative path" % label)
        return normalized

    out: Dict[str, Any] = {}
    for dest, spec in raw.items():
        if not isinstance(dest, str):
            raise ConfigError("targets repo_templates keys must be relative path strings")
        dest_rel = safe_rel(dest, "targets repo_templates destination")
        if dest_rel == ".agents" or dest_rel.startswith(".agents/"):
            raise ConfigError("targets repo_templates destination must not be under .agents/")
        if not isinstance(spec, dict):
            raise ConfigError("targets repo_templates.%s must be an object" % dest_rel)
        allowed = {"template", "markers"}
        unknown = sorted(set(spec.keys()) - allowed)
        if unknown:
            raise ConfigError(
                "targets repo_templates.%s has unknown field(s): %s" % (dest_rel, ", ".join(unknown))
            )
        entry: Dict[str, Any] = {}
        if spec.get("template") not in (None, ""):
            entry["template"] = safe_rel(spec.get("template"), "targets repo_templates.%s template" % dest_rel)
        markers_raw = spec.get("markers") or {}
        if not isinstance(markers_raw, dict):
            raise ConfigError("targets repo_templates.%s.markers must be an object" % dest_rel)
        markers: Dict[str, Any] = {}
        for marker_name, marker in markers_raw.items():
            if not isinstance(marker_name, str) or not re.match(
                r"^[A-Za-z0-9][A-Za-z0-9_.-]*$", marker_name
            ):
                raise ConfigError(
                    "targets repo_templates.%s marker name is invalid: %r" % (dest_rel, marker_name)
                )
            label = "targets repo_templates.%s.markers.%s" % (dest_rel, marker_name)
            if not isinstance(marker, dict):
                raise ConfigError("%s must be an object" % label)
            kind = marker.get("kind")
            if kind == "lines":
                m_allowed = {"kind", "file", "join", "width"}
                unknown = sorted(set(marker.keys()) - m_allowed)
                if unknown:
                    raise ConfigError("%s has unknown field(s): %s" % (label, ", ".join(unknown)))
                if marker.get("file") in (None, ""):
                    raise ConfigError("%s.file is required" % label)
                normalized = {
                    "kind": "lines",
                    "file": safe_rel(marker.get("file"), label + ".file"),
                }
                if "join" in marker:
                    if not isinstance(marker.get("join"), str):
                        raise ConfigError("%s.join must be a string" % label)
                    normalized["join"] = marker["join"]
                if "width" in marker:
                    width = marker.get("width")
                    if not isinstance(width, int) or isinstance(width, bool) or width <= 0:
                        raise ConfigError("%s.width must be a positive integer" % label)
                    normalized["width"] = width
            elif kind == "skills":
                m_allowed = {"kind", "template", "limit", "links", "first_sentence", "strip_cjk"}
                unknown = sorted(set(marker.keys()) - m_allowed)
                if unknown:
                    raise ConfigError("%s has unknown field(s): %s" % (label, ", ".join(unknown)))
                normalized = {"kind": "skills"}
                if marker.get("template") not in (None, ""):
                    normalized["template"] = safe_rel(marker.get("template"), label + ".template")
                if "limit" in marker:
                    limit = marker.get("limit")
                    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
                        raise ConfigError("%s.limit must be a positive integer" % label)
                    normalized["limit"] = limit
                for flag in ("links", "first_sentence", "strip_cjk"):
                    if flag in marker:
                        if not isinstance(marker.get(flag), bool):
                            raise ConfigError("%s.%s must be a boolean" % (label, flag))
                        normalized[flag] = marker[flag]
            elif kind == "decisions":
                m_allowed = {"kind", "template", "active", "archive"}
                unknown = sorted(set(marker.keys()) - m_allowed)
                if unknown:
                    raise ConfigError("%s has unknown field(s): %s" % (label, ", ".join(unknown)))
                if marker.get("active") in (None, "") or marker.get("archive") in (None, ""):
                    raise ConfigError("%s active and archive are required" % label)
                if marker.get("template") in (None, ""):
                    raise ConfigError("%s.template is required" % label)
                normalized = {
                    "kind": "decisions",
                    "template": safe_rel(marker.get("template"), label + ".template"),
                    "active": safe_rel(marker.get("active"), label + ".active"),
                    "archive": safe_rel(marker.get("archive"), label + ".archive"),
                }
            else:
                raise ConfigError("%s.kind must be one of: lines, skills, decisions" % label)
            markers[marker_name] = normalized
        entry["markers"] = markers
        if "template" not in entry and not markers:
            raise ConfigError("targets repo_templates.%s needs template or markers" % dest_rel)
        out[dest_rel] = entry
    return out


def _safe_lint_rel(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise ConfigError("%s must be a relative path string" % label)
    normalized = value.strip().replace("\\", "/")
    parts = normalized.split("/") if normalized else []
    if (
        not normalized
        or normalized.startswith("/")
        or ":" in parts[0]
        or any(part in ("", ".", "..") for part in parts)
    ):
        raise ConfigError("%s must be a safe relative path" % label)
    return normalized


def _parse_inventory_lint(raw: Any, present: bool = False) -> Dict[str, Any]:
    if not present:
        return {}
    if not isinstance(raw, dict):
        raise ConfigError("targets inventory_lint must be an object")
    allowed = {"profile", "structure", "directories"}
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets inventory_lint has unknown field(s): %s" % ", ".join(unknown))
    profile = raw.get("profile", "off")
    if profile not in ("off", "strict"):
        raise ConfigError("targets inventory_lint profile must be off or strict")
    if profile == "off":
        return {"profile": "off"}
    out: Dict[str, Any] = {"profile": "strict"}
    if "structure" in raw and raw.get("structure") is not None:
        structure = raw.get("structure")
        if not isinstance(structure, dict):
            raise ConfigError("targets inventory_lint.structure must be an object")
        unknown = sorted(set(structure.keys()) - {"file", "section"})
        if unknown:
            raise ConfigError(
                "targets inventory_lint.structure has unknown field(s): %s" % ", ".join(unknown)
            )
        if structure.get("file") in (None, "") or structure.get("section") in (None, ""):
            raise ConfigError("targets inventory_lint.structure requires file and section")
        section = structure.get("section")
        if not isinstance(section, str) or not re.match(r"^[A-Za-z0-9 _.-]+$", section):
            raise ConfigError("targets inventory_lint.structure.section is invalid")
        out["structure"] = {
            "file": _safe_lint_rel(structure.get("file"), "targets inventory_lint.structure.file"),
            "section": section.strip(),
        }
    directories = []
    if "directories" in raw:
        raw_dirs = raw.get("directories")
        if not isinstance(raw_dirs, list):
            raise ConfigError("targets inventory_lint.directories must be a list")
        for index, item in enumerate(raw_dirs):
            label = "targets inventory_lint.directories[%d]" % index
            if not isinstance(item, dict):
                raise ConfigError("%s must be an object" % label)
            unknown = sorted(set(item.keys()) - {"readme", "root", "flat_sections", "placeholders"})
            if unknown:
                raise ConfigError("%s has unknown field(s): %s" % (label, ", ".join(unknown)))
            if item.get("readme") in (None, "") or item.get("root") in (None, ""):
                raise ConfigError("%s requires readme and root" % label)
            sections = item.get("flat_sections", [])
            if not isinstance(sections, list) or not all(
                isinstance(s, str) and s.strip() and "/" not in s and s.strip() not in (".", "..")
                for s in sections
            ):
                raise ConfigError("%s.flat_sections must be a list of directory names" % label)
            placeholders = item.get("placeholders", [])
            if not isinstance(placeholders, list) or not all(
                isinstance(p, str) and p.strip() and "/" not in p for p in placeholders
            ):
                raise ConfigError("%s.placeholders must be a list of file names" % label)
            directories.append(
                {
                    "readme": _safe_lint_rel(item.get("readme"), label + ".readme"),
                    "root": _safe_lint_rel(item.get("root"), label + ".root"),
                    "flat_sections": [s.strip() for s in sections],
                    "placeholders": [p.strip() for p in placeholders],
                }
            )
    if directories:
        out["directories"] = directories
    if not out.get("structure") and not out.get("directories"):
        raise ConfigError("targets inventory_lint strict requires structure or directories")
    return out


def _parse_quota_lint(raw: Any, present: bool = False) -> Dict[str, Any]:
    if not present:
        return {}
    if not isinstance(raw, dict):
        raise ConfigError("targets quota_lint must be an object")
    allowed = {
        "profile", "caps_file", "caps_section", "roles_dir", "mcp_file",
        "teams_dir", "teams_ignore",
    }
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets quota_lint has unknown field(s): %s" % ", ".join(unknown))
    profile = raw.get("profile", "off")
    if profile not in ("off", "strict"):
        raise ConfigError("targets quota_lint profile must be off or strict")
    if profile == "off":
        return {"profile": "off"}
    out: Dict[str, Any] = {"profile": "strict"}
    for field in ("caps_file", "roles_dir", "mcp_file", "teams_dir"):
        if raw.get(field) in (None, ""):
            raise ConfigError("targets quota_lint.%s is required" % field)
        out[field] = _safe_lint_rel(raw.get(field), "targets quota_lint." + field)
    section = raw.get("caps_section")
    if not isinstance(section, str) or not section.strip():
        raise ConfigError("targets quota_lint.caps_section is required")
    out["caps_section"] = section.strip()
    ignore = raw.get("teams_ignore", [])
    if not isinstance(ignore, list) or not all(
        isinstance(item, str) and item.strip() and "/" not in item for item in ignore
    ):
        raise ConfigError("targets quota_lint.teams_ignore must be a list of file names")
    out["teams_ignore"] = [item.strip() for item in ignore]
    return out


def _positive_int(value: Any, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError("%s must be a positive integer" % label)
    return value


def _parse_budget_lint(raw: Any, present: bool = False) -> Dict[str, Any]:
    if not present:
        return {}
    if not isinstance(raw, dict):
        raise ConfigError("targets budget_lint must be an object")
    allowed = {"profile", "instructions", "files", "docs", "decisions", "inventory"}
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ConfigError("targets budget_lint has unknown field(s): %s" % ", ".join(unknown))
    profile = raw.get("profile", "off")
    if profile not in ("off", "strict"):
        raise ConfigError("targets budget_lint profile must be off or strict")
    if profile == "off":
        return {"profile": "off"}
    out: Dict[str, Any] = {"profile": "strict"}
    if "instructions" in raw:
        item = raw.get("instructions")
        if not isinstance(item, dict) or set(item.keys()) - {"file", "max_total_bytes"}:
            raise ConfigError("targets budget_lint.instructions must be {file, max_total_bytes}")
        if item.get("file") in (None, ""):
            raise ConfigError("targets budget_lint.instructions.file is required")
        out["instructions"] = {
            "file": _safe_lint_rel(item.get("file"), "targets budget_lint.instructions.file"),
            "max_total_bytes": _positive_int(
                item.get("max_total_bytes"), "targets budget_lint.instructions.max_total_bytes"
            ),
        }
    if "files" in raw:
        raw_files = raw.get("files")
        if not isinstance(raw_files, list):
            raise ConfigError("targets budget_lint.files must be a list")
        files = []
        for index, item in enumerate(raw_files):
            label = "targets budget_lint.files[%d]" % index
            if not isinstance(item, dict) or set(item.keys()) != {"path", "max_bytes"}:
                raise ConfigError("%s must be {path, max_bytes}" % label)
            files.append({
                "path": _safe_lint_rel(item.get("path"), label + ".path"),
                "max_bytes": _positive_int(item.get("max_bytes"), label + ".max_bytes"),
            })
        out["files"] = files
    if "docs" in raw:
        item = raw.get("docs")
        if not isinstance(item, dict):
            raise ConfigError("targets budget_lint.docs must be an object")
        unknown = sorted(set(item.keys()) - {"root", "default_max_bytes", "file_caps", "prefix_caps"})
        if unknown:
            raise ConfigError("targets budget_lint.docs has unknown field(s): %s" % ", ".join(unknown))
        if item.get("root") in (None, ""):
            raise ConfigError("targets budget_lint.docs.root is required")
        docs = {
            "root": _safe_lint_rel(item.get("root"), "targets budget_lint.docs.root"),
            "default_max_bytes": _positive_int(
                item.get("default_max_bytes"), "targets budget_lint.docs.default_max_bytes"
            ),
            "file_caps": [],
            "prefix_caps": [],
        }
        for index, cap in enumerate(item.get("file_caps") or []):
            label = "targets budget_lint.docs.file_caps[%d]" % index
            if not isinstance(cap, dict) or set(cap.keys()) != {"path", "max_bytes"}:
                raise ConfigError("%s must be {path, max_bytes}" % label)
            docs["file_caps"].append({
                "path": _safe_lint_rel(cap.get("path"), label + ".path"),
                "max_bytes": _positive_int(cap.get("max_bytes"), label + ".max_bytes"),
            })
        for index, cap in enumerate(item.get("prefix_caps") or []):
            label = "targets budget_lint.docs.prefix_caps[%d]" % index
            if not isinstance(cap, dict) or set(cap.keys()) != {"prefix", "max_bytes"}:
                raise ConfigError("%s must be {prefix, max_bytes}" % label)
            raw_prefix = cap.get("prefix")
            if isinstance(raw_prefix, str):
                raw_prefix = raw_prefix.rstrip("/")
            prefix = _safe_lint_rel(raw_prefix, label + ".prefix").rstrip("/") + "/"
            docs["prefix_caps"].append({
                "prefix": prefix,
                "max_bytes": _positive_int(cap.get("max_bytes"), label + ".max_bytes"),
            })
        out["docs"] = docs
    if "decisions" in raw:
        item = raw.get("decisions")
        allowed_d = {"active_max_bytes", "chunk_max_bytes", "chunk_max_entries"}
        if not isinstance(item, dict) or set(item.keys()) != allowed_d:
            raise ConfigError(
                "targets budget_lint.decisions must be {active_max_bytes, chunk_max_bytes, chunk_max_entries}"
            )
        out["decisions"] = {
            "active_max_bytes": _positive_int(
                item.get("active_max_bytes"), "targets budget_lint.decisions.active_max_bytes"
            ),
            "chunk_max_bytes": _positive_int(
                item.get("chunk_max_bytes"), "targets budget_lint.decisions.chunk_max_bytes"
            ),
            "chunk_max_entries": _positive_int(
                item.get("chunk_max_entries"), "targets budget_lint.decisions.chunk_max_entries"
            ),
        }
    if "inventory" in raw:
        item = raw.get("inventory")
        expected = {"path", "template", "rules_dir", "skills_dir"}
        if not isinstance(item, dict) or set(item.keys()) != expected:
            raise ConfigError(
                "targets budget_lint.inventory must be {path, template, rules_dir, skills_dir}"
            )
        inv_path = _safe_lint_rel(item.get("path"), "targets budget_lint.inventory.path")
        if inv_path == ".agents" or inv_path.startswith(".agents/"):
            raise ConfigError("targets budget_lint.inventory.path must not be under .agents/")
        out["inventory"] = {
            "path": inv_path,
            "template": _safe_lint_rel(item.get("template"), "targets budget_lint.inventory.template"),
            "rules_dir": _safe_lint_rel(item.get("rules_dir"), "targets budget_lint.inventory.rules_dir"),
            "skills_dir": _safe_lint_rel(item.get("skills_dir"), "targets budget_lint.inventory.skills_dir"),
        }
    if not any(key in out for key in ("instructions", "files", "docs", "decisions", "inventory")):
        raise ConfigError("targets budget_lint strict requires at least one configured section")
    return out


def find_targets_path(repo: str) -> Optional[str]:
    """Return the first existing targets file, preferring the canonical path."""
    for rel in LEGACY_TARGETS_RELS:
        candidate = os.path.join(repo, rel)
        if os.path.isfile(candidate):
            return candidate
    return None


def load_targets_from_path(path: str) -> Tuple[ProjectConfig, str, bool]:
    """Load targets config from an explicit path."""
    if not os.path.isfile(path):
        raise ConfigError("targets file not found: %s" % path)
    data = load_json(path)
    if not isinstance(data, dict):
        raise ConfigError("targets file must contain a JSON object")
    legacy = not path.replace(os.sep, "/").endswith(TARGETS_REL.replace(os.sep, "/")) or "targets" in data
    raw_hosts = data.get("hosts")
    if raw_hosts is None and isinstance(data.get("targets"), list):
        raw_hosts = data["targets"]
    schema = data.get("schema", 0 if legacy else PROTOCOL_SCHEMA)
    if not isinstance(schema, int) or isinstance(schema, bool):
        raise ConfigError("targets schema must be an integer")
    if schema > PROTOCOL_SCHEMA:
        raise ConfigError("targets schema %r is newer than supported schema %r" % (schema, PROTOCOL_SCHEMA))
    if "source" in data and not isinstance(data.get("source"), str):
        raise ConfigError("targets source must be a string")
    if "locale" in data and not isinstance(data.get("locale"), str):
        raise ConfigError("targets locale must be a string")
    memory = MemorySpec()
    if "memory" in data:
        try:
            memory = parse_memory_config(data.get("memory"), present=True)
        except ValueError as exc:
            raise ConfigError(str(exc))
    root_docs = _parse_root_docs(data.get("root_docs"), present="root_docs" in data)
    role_fields = _parse_role_fields(data.get("role_fields"), present="role_fields" in data)
    memory_lint = _parse_memory_lint(data.get("memory_lint"), present="memory_lint" in data)
    skill_lint = _parse_skill_lint(data.get("skill_lint"), present="skill_lint" in data)
    rule_lint = _parse_rule_lint(data.get("rule_lint"), present="rule_lint" in data)
    governance_lint = _parse_governance_lint(
        data.get("governance_lint"), present="governance_lint" in data
    )
    repo_templates = _parse_repo_templates(
        data.get("repo_templates"), present="repo_templates" in data
    )
    inventory_lint = _parse_inventory_lint(
        data.get("inventory_lint"), present="inventory_lint" in data
    )
    quota_lint = _parse_quota_lint(data.get("quota_lint"), present="quota_lint" in data)
    budget_lint = _parse_budget_lint(data.get("budget_lint"), present="budget_lint" in data)
    config = ProjectConfig(
        schema=schema,
        kit_version=str(data.get("kit_version", "")),
        source=str(data.get("source", ".agents")),
        locale=str(data.get("locale", "en")),
        packs=_string_list(data, "packs"),
        hosts=_parse_hosts(raw_hosts or []),
        forbidden_paths=_string_list(data, "forbidden_paths"),
        memory=memory,
        root_docs=root_docs,
        role_fields=role_fields,
        memory_lint=memory_lint,
        skill_lint=skill_lint,
        rule_lint=rule_lint,
        governance_lint=governance_lint,
        repo_templates=repo_templates,
        inventory_lint=inventory_lint,
        quota_lint=quota_lint,
        budget_lint=budget_lint,
        raw=data,
    )
    return config, path, legacy


def load_targets(repo: str) -> Tuple[ProjectConfig, str, bool]:
    """Load targets config.

    Returns (config, path, legacy). Supports legacy `targets[]` shape read-only.
    """
    path = find_targets_path(repo)
    if path is None:
        raise ConfigError("no targets.json found under %s/.agents" % repo)
    return load_targets_from_path(path)


def validate_lock_path(value: object, require_agents: bool = False) -> str:
    """Validate a kit.lock path as a safe repository-relative POSIX path."""
    text = str(value).replace("\\", "/")
    parts = text.split("/") if text else []
    if (
        not text
        or text.startswith("/")
        or any(part in ("", ".", "..") for part in parts)
        or ":" in parts[0]
    ):
        raise ConfigError("kit.lock contains invalid path: %r" % (value,))
    if require_agents and not text.startswith(".agents/"):
        raise ConfigError("kit.lock pack path must stay under .agents/: %s" % text)
    return text


PACK_DEST_PREFIXES = (
    ".agents/rules/",
    ".agents/skills/",
    ".agents/agents/",
    ".agents/teams/",
    ".agents/memorys/",
)
RESERVED_PACK_DESTS = frozenset(
    {
        ".agents/targets.json",
        ".agents/mcp.json",
        ".agents/mcp.local.json",
        ".agents/mcp.local.json.example",
        ".agents/workspace.json",
        ".agents/workspace.lock",
        ".agents/kit.lock",
    }
)


def validate_pack_lock_path(value: object) -> str:
    """Validate a lock.packs.files destination as an installable pack path."""
    text = validate_lock_path(value, require_agents=True)
    if text in RESERVED_PACK_DESTS or not any(text.startswith(prefix) for prefix in PACK_DEST_PREFIXES):
        raise ConfigError(
            "kit.lock pack destination must stay under installable .agents/ pack prefixes: %s" % text
        )
    return text


def load_lock(repo: str) -> Optional[LockFile]:
    path = os.path.join(repo, LOCK_REL)
    if not os.path.isfile(path):
        return None
    data = load_json(path)
    if not isinstance(data, dict):
        raise ConfigError("kit.lock must contain a JSON object")
    schema = data.get("schema", LOCK_SCHEMA)
    if not isinstance(schema, int) or isinstance(schema, bool) or schema != LOCK_SCHEMA:
        raise ConfigError("unsupported kit.lock schema: %r" % (schema,))
    files_raw = data.get("files") or {}
    if not isinstance(files_raw, dict):
        raise ConfigError("kit.lock files must be an object")
    files = {}
    for rel_path, expected in files_raw.items():
        files[validate_lock_path(rel_path)] = str(expected)
    packs_raw = data.get("packs") or {}
    if not isinstance(packs_raw, dict):
        raise ConfigError("kit.lock packs must be an object")
    if packs_raw:
        selected = packs_raw.get("selected") or []
        pack_files = packs_raw.get("files") or {}
        if not isinstance(selected, list) or not isinstance(pack_files, dict):
            raise ConfigError("kit.lock packs must contain selected[] and files{}")
        packs = {
            "selected": [str(x) for x in selected],
            "files": {},
        }
        for path, entry in pack_files.items():
            if not isinstance(entry, dict) or not isinstance(entry.get("sha256"), str):
                raise ConfigError("kit.lock packs.files entries require sha256")
            if "overridden" in entry and not isinstance(entry.get("overridden"), bool):
                raise ConfigError("kit.lock packs.files overridden must be a boolean")
            record = {
                "sha256": entry["sha256"],
                "pack": str(entry.get("pack") or ""),
            }
            if entry.get("overridden") is True:
                record["overridden"] = True
            packs["files"][validate_pack_lock_path(path)] = record
    else:
        packs = {}
    return LockFile(
        schema=schema,
        kit_version=str(data.get("kit_version", "")),
        artifact=data.get("artifact"),
        sha256=data.get("sha256"),
        files=files,
        packs=packs,
    )
