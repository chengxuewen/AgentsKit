"""MCP pin-registry schema and project-local lifecycle helpers.

The pin registry is host-owned data with the ``mcp-servers.json`` shape: a flat
object mapping server names to pinned specs. Upstream owns schema validation and
the project-local provisioning/index mechanics (no global installs; child
processes get a scrubbed environment; network happens only on explicit
``mcp setup``/``mcp sync`` commands).
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

from ..config import ConfigError
from ..i18n import Translator

DEFAULT_PINS_REL = "scripts/agents/mcp-servers.json"
INSTALL_ROOT_REL = ".cache/agents-kit/mcp"
NPM_PREFIX_REL = INSTALL_ROOT_REL + "/npm"
STATE_REL = INSTALL_ROOT_REL + "/install-state.json"
SKIP_RC = 3
ALLOWED_KINDS = ("npm", "pixi")
ALLOWED_FIELDS = {
    "kind",
    "pkg",
    "version",
    "bin",
    "args",
    "browser",
    "probe_mode",
    "headless",
    "pixi_env",
    "task",
    "index_task",
    "probe",
    "description",
}


def _string_list(value: Any, label: str, allow_empty: bool = True) -> List[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise ConfigError("MCP pin registry %s must be a list of non-empty strings" % label)
    if not allow_empty and not value:
        raise ConfigError("MCP pin registry %s must not be empty" % label)
    return [item.strip() for item in value]


def _safe_token(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("MCP pin registry %s must be a non-empty string" % label)
    text = value.strip()
    if text.startswith("-") or any(ch.isspace() or ord(ch) < 32 for ch in text):
        raise ConfigError("MCP pin registry %s must be a plain token without whitespace or leading '-'" % label)
    return text


def _validate_pin(name: str, spec: Any) -> Dict[str, Any]:
    if not isinstance(name, str) or not name.strip():
        raise ConfigError("MCP pin registry server names must be non-empty strings")
    _safe_token(name, "server name")
    if not isinstance(spec, dict):
        raise ConfigError("MCP pin registry server %r must be an object" % name)
    unknown = sorted(set(spec) - ALLOWED_FIELDS)
    if unknown:
        raise ConfigError("MCP pin registry server %r has unknown field(s): %s" % (name, ", ".join(unknown)))
    kind = spec.get("kind")
    if not isinstance(kind, str) or kind not in ALLOWED_KINDS:
        raise ConfigError("MCP pin registry server %r has unsupported kind %r" % (name, kind))
    version = _safe_token(spec.get("version"), "%s.version" % name)
    if version.lower() == "latest":
        raise ConfigError("MCP pin registry server %r requires an exact non-empty version" % name)
    if "args" in spec:
        _string_list(spec.get("args"), "%s.args" % name)
    if "probe" in spec:
        _string_list(spec.get("probe"), "%s.probe" % name, allow_empty=False)
    if "headless" in spec and not isinstance(spec.get("headless"), bool):
        raise ConfigError("MCP pin registry %s.headless must be a boolean" % name)
    for key in ("browser", "probe_mode", "index_task", "description"):
        if key in spec and (not isinstance(spec.get(key), str) or not spec.get(key).strip()):
            raise ConfigError("MCP pin registry %s.%s must be a non-empty string" % (name, key))
    if kind == "npm":
        for key in ("pkg", "bin"):
            _safe_token(spec.get(key), "%s.%s" % (name, key))
    else:
        for key in ("pixi_env", "task"):
            _safe_token(spec.get(key), "%s.%s" % (name, key))
    return spec


def load_pin_registry(repo: str, pins_path: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
    repo_abs = os.path.abspath(repo)
    rel = pins_path or DEFAULT_PINS_REL
    path = rel if os.path.isabs(rel) else os.path.join(repo_abs, *rel.replace("\\", "/").split("/"))
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise ConfigError("MCP pin registry is missing or unreadable: %s (%s)" % (path, exc))
    except ValueError as exc:
        raise ConfigError("invalid JSON in MCP pin registry %s: %s" % (path, exc))
    if not isinstance(data, dict):
        raise ConfigError("MCP pin registry %s must contain a JSON object" % path)
    for name, spec in data.items():
        _validate_pin(name, spec)
    return path, data


def pin_registry_path(repo: str, pins_path: Optional[str] = None) -> str:
    repo_abs = os.path.abspath(repo)
    rel = pins_path or DEFAULT_PINS_REL
    return rel if os.path.isabs(rel) else os.path.join(repo_abs, *rel.replace("\\", "/").split("/"))


def _cache_root(repo: str) -> str:
    return os.path.join(repo, *INSTALL_ROOT_REL.replace("/", os.sep).split(os.sep))


def _npm_prefix(repo: str) -> str:
    return os.path.join(repo, *NPM_PREFIX_REL.replace("/", os.sep).split(os.sep))


def _state_path(repo: str) -> str:
    return os.path.join(repo, *STATE_REL.replace("/", os.sep).split(os.sep))


def _clean_env(*dirs: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Return a minimal child environment from an explicit allowlist."""
    allow = (
        "PATH",
        "HOME",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
        "XDG_DATA_HOME",
        "XDG_STATE_HOME",
        "PIXI_HOME",
        "PIXI_BIN",
        "PLAYWRIGHT_BROWSERS_PATH",
        "TEMP",
        "TMP",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
    )
    env = {key: os.environ[key] for key in allow if os.environ.get(key) is not None}
    path_parts = [item for item in dirs if item]
    if env.get("PATH"):
        path_parts.append(env["PATH"])
    env["PATH"] = os.pathsep.join(path_parts)
    if extra:
        env.update({str(k): str(v) for k, v in extra.items()})
    return env


def _find_tool(repo: str, name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    candidates: List[str] = []
    for base in (".agents/.pixi", ".pixi"):
        candidates.extend(glob.glob(os.path.join(repo, *base.split("/"), "envs", "*", "bin", name)))
    for cand in sorted(candidates, reverse=True):
        if os.access(cand, os.X_OK):
            return cand
    if name == "pixi":
        home = os.path.join(os.path.expanduser("~"), ".pixi", "bin", "pixi")
        if os.access(home, os.X_OK):
            return home
    return ""


def _browsers_dir() -> str:
    override = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if override and override != "0":
        return override
    home = os.path.expanduser("~")
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
        return os.path.join(base, "ms-playwright")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Caches", "ms-playwright")
    return os.path.join(home, ".cache", "ms-playwright")


def _browser_present(browser: str) -> bool:
    prefix = {"chromium": "chromium-",
              "chromium-headless-shell": "chromium_headless_shell-",
              "firefox": "firefox-",
              "webkit": "webkit-"}.get(browser, browser + "-")
    try:
        entries = os.listdir(_browsers_dir())
    except OSError:
        return False
    return any(entry.startswith(prefix) for entry in entries)


def _npm_pin_ready(repo: str, name: str, spec: Dict[str, Any], state: Dict[str, Any]) -> bool:
    record = (state.get("servers") or {}).get(name) or {}
    if record.get("version") != spec.get("version"):
        return False
    bin_path = os.path.join(_npm_prefix(repo), "node_modules", ".bin", str(spec.get("bin", "")))
    return os.access(bin_path, os.X_OK)


def _load_state(repo: str) -> Dict[str, Any]:
    try:
        with open(_state_path(repo), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {"schema": 1, "servers": {}}
    if not isinstance(data, dict) or not isinstance(data.get("servers"), dict):
        return {"schema": 1, "servers": {}}
    return data


def _save_state(repo: str, state: Dict[str, Any]) -> None:
    root = _cache_root(repo)
    os.makedirs(root, exist_ok=True)
    path = _state_path(repo)
    fd, tmp = tempfile.mkstemp(prefix="install-state-", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _npm_install(repo: str, npm: str, spec: Dict[str, Any]) -> None:
    prefix = _npm_prefix(repo)
    os.makedirs(prefix, exist_ok=True)
    cmd = [npm, "install", "--prefix", prefix, "--", "%s@%s" % (spec["pkg"], spec["version"])]
    proc = subprocess.run(
        cmd, cwd=repo, env=_clean_env(os.path.dirname(npm)), capture_output=True, text=True
    )
    if proc.returncode != 0:
        raise ConfigError(
            "npm install failed for %s@%s (rc=%d): %s"
            % (spec["pkg"], spec["version"], proc.returncode, (proc.stderr or proc.stdout or "").strip()[:300])
        )


def _install_browser(repo: str, npm: str, browser: str) -> None:
    prefix = _npm_prefix(repo)
    cli = os.path.join(prefix, "node_modules", ".bin", "playwright")
    node = shutil.which("node") or os.path.join(os.path.dirname(npm), "node")
    cmd: Optional[List[str]] = None
    if os.access(cli, os.X_OK):
        cmd = [cli, "install", browser]
    else:
        cli_js = os.path.join(prefix, "node_modules", "playwright", "cli.js")
        if os.path.isfile(cli_js) and node:
            cmd = [node, cli_js, "install", browser]
    if not cmd:
        raise ConfigError("cannot install Playwright browser %s (playwright CLI absent)" % browser)
    env = _clean_env(os.path.join(prefix, "node_modules", ".bin"), os.path.dirname(npm))
    proc = subprocess.run(cmd, cwd=repo, env=env, capture_output=True, text=True)
    if proc.returncode == 0:
        return
    if sys.platform.startswith("linux"):
        override = os.environ.get("AGENTS_KIT_MCP_PLATFORM_OVERRIDE", "ubuntu22.04-x64")
        env["PLAYWRIGHT_HOST_PLATFORM_OVERRIDE"] = override
        retry = subprocess.run(cmd, cwd=repo, env=env, capture_output=True, text=True)
        if retry.returncode == 0:
            return
        proc = retry
    raise ConfigError(
        "Playwright browser %s install failed (rc=%d): %s"
        % (browser, proc.returncode, (proc.stderr or proc.stdout or "").strip()[:300])
    )


def _pixi_manifest(repo: str) -> str:
    for rel in (".agents/pixi.toml", "pixi.toml"):
        path = os.path.join(repo, *rel.split("/"))
        if os.path.isfile(path):
            return path
    raise ConfigError("pixi manifest not found (expected .agents/pixi.toml or pixi.toml)")


def _pixi_env_dir(repo: str, spec: Dict[str, Any], manifest: str) -> str:
    env = str(spec.get("pixi_env", ""))
    manifest_dir = os.path.dirname(manifest)
    candidates = [
        os.path.join(manifest_dir, ".pixi", "envs", env),
        os.path.join(repo, ".agents", ".pixi", "envs", env),
        os.path.join(repo, ".pixi", "envs", env),
    ]
    for cand in candidates:
        if os.path.isdir(cand):
            return cand
    return ""


def _pixi_ready(repo: str, spec: Dict[str, Any], manifest: str, pixi: str) -> Tuple[bool, str]:
    env_dir = _pixi_env_dir(repo, spec, manifest)
    if not env_dir:
        return False, "env absent"
    probe = [str(item) for item in (spec.get("probe") or [])]
    if not probe:
        return True, "installed"
    cmd = [pixi, "run", "-e", str(spec["pixi_env"]), "--manifest-path", manifest] + probe
    proc = subprocess.run(
        cmd, cwd=repo, env=_clean_env(os.path.dirname(pixi)), capture_output=True, text=True, timeout=120
    )
    output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if proc.returncode != 0:
        return False, "probe failed: %s" % (lines[-1] if lines else "exit %d" % proc.returncode)
    expected = str(spec.get("version") or "")
    if expected and expected not in output:
        return False, "version mismatch (expected %s, got %s)" % (expected, lines[-1] if lines else "?")
    return True, (lines[-1] if lines else "ok")


def _server_result(name: str, spec: Dict[str, Any], status: str, detail: str, rc: int = 0) -> Dict[str, Any]:
    return {
        "name": name,
        "kind": spec.get("kind"),
        "version": spec.get("version"),
        "status": status,
        "detail": detail,
        "rc": rc,
    }


def run_setup(repo: str, pins_path: Optional[str] = None, force: bool = False) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    path, registry = load_pin_registry(repo_abs, pins_path)
    state = _load_state(repo_abs)
    npm = _find_tool(repo_abs, "npm")
    pixi = _find_tool(repo_abs, "pixi")
    results: List[Dict[str, Any]] = []
    counts = {"ready": 0, "changed": 0, "present": 0, "failed": 0, "unavailable": 0}
    rc = 0
    for name, spec in registry.items():
        kind = spec.get("kind")
        if kind == "npm":
            if not npm:
                results.append(_server_result(name, spec, "unavailable", "npm absent", SKIP_RC))
                counts["unavailable"] += 1
                rc = max(rc, SKIP_RC)
                continue
            installed = _npm_pin_ready(repo_abs, name, spec, state)
            browser = spec.get("browser")
            browser_ok = (not browser) or _browser_present(browser)
            if not force and installed and browser_ok:
                results.append(_server_result(name, spec, "present", "already at pin"))
                counts["present"] += 1
                counts["ready"] += 1
                continue
            changed = False
            try:
                if force or not installed:
                    _npm_install(repo_abs, npm, spec)
                    servers = state.setdefault("servers", {})
                    servers[name] = {
                        "kind": "npm",
                        "pkg": spec.get("pkg"),
                        "version": spec.get("version"),
                        "bin": spec.get("bin"),
                    }
                    _save_state(repo_abs, state)
                    changed = True
                if browser and not browser_ok:
                    _install_browser(repo_abs, npm, browser)
                    servers = state.setdefault("servers", {})
                    servers.setdefault(name, {})["browser"] = browser
                    _save_state(repo_abs, state)
                    changed = True
                    if not _browser_present(browser):
                        raise ConfigError("Playwright browser %s still absent after install" % browser)
            except (ConfigError, OSError) as exc:
                results.append(_server_result(name, spec, "failed", str(exc), 1))
                counts["failed"] += 1
                rc = max(rc, 1)
                continue
            detail = "resolved %s@%s" % (spec.get("pkg"), spec.get("version"))
            results.append(_server_result(name, spec, "installed" if changed else "present", detail))
            counts["ready"] += 1
            if changed:
                counts["changed"] += 1
            else:
                counts["present"] += 1
        else:  # pixi
            if not pixi:
                results.append(_server_result(name, spec, "unavailable", "pixi absent", SKIP_RC))
                counts["unavailable"] += 1
                rc = max(rc, SKIP_RC)
                continue
            try:
                manifest = _pixi_manifest(repo_abs)
                ready, detail = _pixi_ready(repo_abs, spec, manifest, pixi)
                if not force and ready:
                    results.append(_server_result(name, spec, "present", "already at pin (%s)" % detail))
                    counts["present"] += 1
                    counts["ready"] += 1
                    continue
                cmd = [pixi, "install", "-e", str(spec["pixi_env"]), "--manifest-path", manifest]
                proc = subprocess.run(
                    cmd, cwd=repo_abs, env=_clean_env(os.path.dirname(pixi)),
                    capture_output=True, text=True,
                )
                if proc.returncode != 0:
                    raise ConfigError(
                        "pixi install failed for env %s (rc=%d): %s"
                        % (spec["pixi_env"], proc.returncode, (proc.stderr or proc.stdout or "").strip()[:300])
                    )
                ready, detail = _pixi_ready(repo_abs, spec, manifest, pixi)
                if not ready:
                    raise ConfigError("pixi env %s not ready after install (%s)" % (spec["pixi_env"], detail))
            except (ConfigError, OSError, subprocess.SubprocessError) as exc:
                results.append(_server_result(name, spec, "failed", str(exc), 1))
                counts["failed"] += 1
                rc = max(rc, 1)
                continue
            results.append(_server_result(name, spec, "installed", "resolved pixi env %s" % spec["pixi_env"]))
            counts["ready"] += 1
            counts["changed"] += 1
    return {
        "repo": repo_abs,
        "pins": path,
        "mode": "force-reinstall" if force else "idempotent",
        "servers": results,
        "total": len(registry),
        "rc": rc,
        **counts,
    }


def _index_pin(registry: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    for name, spec in registry.items():
        if spec.get("kind") == "npm" and (spec.get("bin") == "codegraph" or "codegraph" in name):
            return name, spec
    raise ConfigError("MCP pin registry has no codegraph server for mcp index")


def _index_bin(repo: str, spec: Dict[str, Any]) -> str:
    bin_name = str(spec.get("bin", ""))
    local = os.path.join(_npm_prefix(repo), "node_modules", ".bin", bin_name)
    if os.access(local, os.X_OK):
        return local
    return shutil.which(bin_name) or ""


def _rel(repo: str, path: str) -> str:
    if not path:
        return "absent"
    try:
        abs_path = os.path.abspath(path)
        if abs_path == repo or abs_path.startswith(repo + os.sep):
            return os.path.relpath(abs_path, repo).replace(os.sep, "/")
    except Exception:
        pass
    return path


def collect_pin_status(repo: str, pins_path: Optional[str] = None) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    path, registry = load_pin_registry(repo_abs, pins_path)
    state = _load_state(repo_abs)
    npm = _find_tool(repo_abs, "npm")
    pixi = _find_tool(repo_abs, "pixi")
    servers: List[Dict[str, Any]] = []
    for name, spec in registry.items():
        kind = spec.get("kind")
        if kind == "npm":
            bin_name = str(spec.get("bin", ""))
            local = os.path.join(_npm_prefix(repo_abs), "node_modules", ".bin", bin_name)
            resolved = local if os.access(local, os.X_OK) else (shutil.which(bin_name) or "")
            record = (state.get("servers") or {}).get(name) or {}
            at_pin = bool(resolved) and record.get("version") == spec.get("version")
            browser = spec.get("browser")
            browser_ok = _browser_present(browser) if browser else None
            if at_pin and (not browser or browser_ok):
                status = "ready"
            elif not resolved:
                status = "not ready: bin absent"
            elif record.get("version") != spec.get("version"):
                status = "not ready: version not installed by setup"
            else:
                status = "not ready: browser %s absent" % browser
            detail = "pin npm %s@%s -> installed %s; bin %s" % (
                spec.get("pkg", "?"),
                spec.get("version", "?"),
                record.get("version") or "not installed",
                _rel(repo_abs, resolved) if resolved else "not resolved (run: agents-kit mcp setup)",
            )
            if browser:
                detail += "; browser %s" % ("present" if browser_ok else "absent")
            servers.append({
                "name": name,
                "kind": "npm",
                "pkg": spec.get("pkg"),
                "version": spec.get("version"),
                "bin": bin_name,
                "resolved_bin": _rel(repo_abs, resolved) if resolved else None,
                "installed_version": record.get("version") or None,
                "browser": browser,
                "browser_present": browser_ok,
                "status": status,
                "detail": detail,
            })
        else:
            try:
                manifest = _pixi_manifest(repo_abs)
                env_dir = _pixi_env_dir(repo_abs, spec, manifest)
            except ConfigError:
                env_dir = ""
            ready = bool(env_dir)
            detail = "pin pixi env %s task %s -> %s (version %s)" % (
                spec.get("pixi_env", "-"),
                spec.get("task", "-"),
                ("installed at %s" % _rel(repo_abs, env_dir)) if ready
                else "not ready: env absent (run: agents-kit mcp setup)",
                spec.get("version", "?"),
            )
            servers.append({
                "name": name,
                "kind": "pixi",
                "pixi_env": spec.get("pixi_env"),
                "task": spec.get("task"),
                "version": spec.get("version"),
                "env_dir": _rel(repo_abs, env_dir) if env_dir else None,
                "status": "ready" if ready else "not ready: env absent",
                "detail": detail,
            })
    canonical = None
    mcp_path = os.path.join(repo_abs, ".agents", "mcp.json")
    if os.path.isfile(mcp_path):
        try:
            with open(mcp_path, encoding="utf-8") as handle:
                config = json.load(handle)
            if config.get("schema") != 2:
                canonical = {"path": ".agents/mcp.json", "error": ".agents/mcp.json must be schema 2"}
            else:
                enabled = sorted(
                    name for name, item in (config.get("servers") or {}).items()
                    if isinstance(item, dict) and item.get("enabled")
                )
                canonical = {
                    "path": ".agents/mcp.json",
                    "schema": 2,
                    "enabled": enabled,
                }
        except (OSError, ValueError) as exc:
            canonical = {"path": ".agents/mcp.json", "error": str(exc)}
    return {
        "repo": repo_abs,
        "registry": _rel(repo_abs, path),
        "toolchain": {
            "npm": _rel(repo_abs, npm) if npm else "",
            "pixi": _rel(repo_abs, pixi) if pixi else "",
        },
        "servers": servers,
        "canonical": canonical,
    }


def run_index(repo: str, pins_path: Optional[str] = None) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    path, registry = load_pin_registry(repo_abs, pins_path)
    name, spec = _index_pin(registry)
    exe = _index_bin(repo_abs, spec)
    if not exe:
        return {
            "repo": repo_abs,
            "pins": path,
            "server": name,
            "status": "unavailable",
            "rc": SKIP_RC,
            "detail": "%s absent" % spec.get("bin", "index binary"),
        }
    env = _clean_env(os.path.dirname(exe))
    if not os.path.isdir(os.path.join(repo_abs, ".codegraph")):
        init = subprocess.run([exe, "init"], cwd=repo_abs, env=env)
        if init.returncode != 0:
            return {"repo": repo_abs, "pins": path, "server": name, "status": "failed",
                    "rc": init.returncode, "detail": "init failed"}
    proc = subprocess.run([exe, "index"], cwd=repo_abs, env=env)
    return {
        "repo": repo_abs,
        "pins": path,
        "server": name,
        "status": "ok" if proc.returncode == 0 else "failed",
        "rc": proc.returncode,
        "detail": "index complete" if proc.returncode == 0 else "index failed",
    }
