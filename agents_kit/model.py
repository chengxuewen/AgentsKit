"""Domain models shared by CLI, adapters, gates and services.

Keep this module dependency-free and Python 3.8 compatible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

ROOT_DOC_ROLES = ("skills", "memory", "mcp")
DEFAULT_ROOT_DOC_MARKERS = {
    "skills": "agents-skills",
    "memory": "agents-memory",
    "mcp": "agents-mcp",
}
ROOT_DOC_SKILLS_SUMMARIES = ("full", "compact")
ROLE_FIELD_POLICIES = ("warn", "preserve", "strict", "off")


@dataclass
class RoleFieldsSpec:
    """Optional source role-field loss policy for host adapters."""

    policy: str = "warn"

    def to_dict(self) -> Dict[str, Any]:
        return {"policy": self.policy}


@dataclass
class RootDocsSpec:
    """Optional root-document ownership and budget configuration."""

    markers: Dict[str, str] = field(default_factory=lambda: dict(DEFAULT_ROOT_DOC_MARKERS))
    managed: List[str] = field(default_factory=lambda: list(ROOT_DOC_ROLES))
    skills_summary: str = "full"
    max_bytes: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "markers": dict(self.markers),
            "managed": list(self.managed),
            "skills_summary": self.skills_summary,
            "max_bytes": self.max_bytes,
        }


@dataclass
class TargetSpec:
    """A host declaration from .agents/targets.json hosts[]."""

    label: str
    kind: str
    enabled: bool = True
    file: Optional[str] = None
    surfaces: List[str] = field(default_factory=list)
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "label": self.label,
            "kind": self.kind,
            "enabled": self.enabled,
        }
        if self.file:
            data["file"] = self.file
        if self.surfaces:
            data["surfaces"] = list(self.surfaces)
        return data


@dataclass
class MemorySpec:
    """Optional project memory integration from targets.json (no embedded engine)."""

    backend: str = "none"
    digest: str = "full"
    workspace: str = ""
    mcp_server: str = "memory"
    configured: bool = False

    @property
    def mcp_enabled(self) -> bool:
        return self.backend in ("basic-memory", "reme", "sqlite-fts5")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "backend": self.backend,
            "digest": self.digest,
            "workspace": self.workspace,
            "mcp_server": self.mcp_server,
            "configured": bool(self.configured),
            "mcp_enabled": bool(self.mcp_enabled),
        }


@dataclass
class ProjectConfig:
    """Parsed .agents/targets.json (schema 3)."""

    schema: int = 3
    kit_version: str = ""
    source: str = ".agents"
    locale: str = "en"
    packs: List[str] = field(default_factory=list)
    hosts: List[TargetSpec] = field(default_factory=list)
    forbidden_paths: List[str] = field(default_factory=list)
    memory: MemorySpec = field(default_factory=MemorySpec)
    root_docs: RootDocsSpec = field(default_factory=RootDocsSpec)
    role_fields: RoleFieldsSpec = field(default_factory=RoleFieldsSpec)
    raw: Dict[str, Any] = field(default_factory=dict)

    def enabled_hosts(self) -> List[TargetSpec]:
        return [h for h in self.hosts if h.enabled]


@dataclass
class LockFile:
    """Parsed .agents/kit.lock."""

    schema: int = 1
    kit_version: str = ""
    artifact: Optional[str] = None
    sha256: Optional[str] = None
    files: Dict[str, str] = field(default_factory=dict)
    packs: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "schema": self.schema,
            "kit_version": self.kit_version,
            "artifact": self.artifact,
            "sha256": self.sha256,
            "files": dict(self.files),
        }
        if self.packs:
            data["packs"] = self.packs
        return data


@dataclass
class KitInfo:
    """Which AgentsKit implementation is running."""

    name: str = "agents-kit"
    version: str = ""
    source: str = "installed"  # dev | locked | installed
    path: Optional[str] = None
    dirty: Optional[bool] = None

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "name": self.name,
            "version": self.version,
            "source": self.source,
        }
        if self.path:
            data["path"] = self.path
        if self.dirty is not None:
            data["dirty"] = self.dirty
        return data


@dataclass
class Finding:
    """A read-only check result."""

    code: str
    severity: str  # error | warning
    path: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
        }


@dataclass
class PlannedFile:
    """A deterministic output file computed by an adapter or hub renderer."""

    path: str
    content: Any  # str or bytes (binary skill assets)
    policy: str = "replace"  # replace | markers | skip-if-exists
    source: Optional[str] = None
    markers: Optional[List[str]] = None
    mode: Optional[int] = None


@dataclass
class RenderPlan:
    """All planned writes for one project."""

    files: List[PlannedFile] = field(default_factory=list)

    def paths(self) -> List[str]:
        return [f.path for f in self.files]
