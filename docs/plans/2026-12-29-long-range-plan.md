# AgentsKit Long-Range Task Plan

Status: Planned (adjudicated 2026-12-29) — all long-range owner adjudications completed for private-use scope; execution follows the remediation plan and phase gates; public release is not planned unless separately authorized.

Goal: guide AgentsKit from the current `0.2.0` remediation baseline through `0.3.x` contract and interoperability stabilization to a private-use `1.0.0` API freeze with minimal maintenance burden, explicit compatibility promises, and evidence-based gates.

Architecture: three horizons. Horizon 0 completes the expert-panel remediation plan adjusted for private/local use; Horizon 1 stabilizes public contracts, host interop, documentation and the pre-commit gate layering; Horizon 2 requires private internal pilot evidence and a 1.0 readiness review before freezing the public API. Post-1.0 work remains maintenance-mode only unless a new owner-approved ADR reopens a capability.

Tech stack / constraints: Python 3.8+ legacy compatibility floor (re-evaluated at 1.0), standard library only, no third-party runtime dependencies, `.agents/` single source of truth, EN/zh-CN mirrors, offline/private-use distribution, no gateway/daemon/control-plane drift, no commits or publishes without explicit owner authorization, never weaken gates/tests silently.

## Decision Ledger

| ID | Decision | Authority | Ruling | Status |
|---|---|---|---|---|
| D-01 | Version trajectory and 1.0 gate | Owner-adjudicated one by one (2026-12-29, Long-range Adjudication 1 = A) | Follow `0.2.0` remediation baseline -> `0.3.x` contract/interoperability stabilization -> `1.0.0` API freeze. 1.0 requires a declared public-contract inventory, completed deprecation/removal windows (including legacy Skills fields), Python support-floor re-evaluation, docs/tests/check gates, private pilot evidence and owner sign-off. | Accepted |
| D-02 | Distribution and CI ownership | Owner-adjudicated one by one (2026-12-29, Long-range Adjudication 2 = A; amended by private-use scope) | Gitee remains the canonical private repository and source of record; no public PyPI, GitHub Release publication, external CI run evidence or public promotional distribution is required. Builds stay local/source-checkout `.pyz`/wheel with `SHA256SUMS`; CI remains optional local/GitHub-mirror quality aid, not a public release gate. | Accepted (private-use amendment) |
| D-03 | Provenance and signing depth | Owner ruling 2026-12-29 (private use; supersedes Long-range Adjudication 3 options) | No attestation, SBOM, PEP 740, Sigstore, GPG/minisign or other signing-key workflow. Keep `SHA256SUMS` integrity checks for locally built artifacts; do not add signing keys or release-provenance steps. remediation D-09 and remediation Task 9 are scaled down accordingly. | Accepted |
| D-04 | Remote MCP configuration scope | Owner-adjudicated one by one (2026-12-29, Long-range Adjudication 4 = B) | Keep minimal remote MCP support (`type` + `url`/enabled); headers/OAuth/CIMD authentication stays with the host; keep no gateway/runtime. Re-open with an owner-approved ADR only when a real remote MCP need appears. | Accepted |
| D-05 | Pre-commit gate layering | Owner-adjudicated one by one (2026-12-29, Long-range Adjudication 6 = A) | Keep fast staged checks in pre-commit (`check --staged`, doc links, commit-msg lint); move the full test suite to pre-push; keep `scripts/verify` as the authoritative full manual gate; update hook installers and docs. | Accepted |
| D-06 | Internal adoption and pilot gate | Owner-adjudicated one by one (2026-12-29, Long-range Adjudication 7 = A) | Before 1.0, run a lightweight internal pilot on 1-2 real private repositories through init/adopt -> packs install -> sync -> check (plus upgrade/recover where applicable); record a sanitized results summary (version, date, commands/exit codes, issues, fixes, gaps; no internal names/paths). Self-host tests/host e2e remain supporting evidence. | Accepted |
| D-07 | Deferred and not-planned scope | Owner ruling / ADR-0044 maintenance mode; Long-range Adjudication 5 = deferred (remote/shared packs and per-pack signing) | Remote/shared packs and per-pack signing, extra host adapters beyond the agreed Claude thin adapter, MCP remote auth/gateway/runtime, daemon/leases/control-plane features, additional locales and personal global skill install are deferred. Re-open only with a real private-use need and owner-approved ADR or explicit request. | Accepted (deferred) |

## Reconciliation Notes

- Long-range Adjudication 2 was originally presented as public Gitee/GitHub/PyPI distribution; the owner clarified that the project is for private use, so D-02 is recorded as private/local distribution and public release obligations are removed.
- Long-range Adjudication 3 is superseded by the private-use ruling: provenance/signing infrastructure is not needed. Remediation Task 9 is reduced to local-value release checks (version/tag preflight, no `--clobber`, pinned build tooling if CI is used) and Task 12 drops public PyPI/`uvx`/`pipx` publication promises.
- The remediation plan remains the execution plan for the `0.2.0` baseline (Tasks 1-18; Task 1 done, continue Tasks 2-18; Task 9/12 adjusted for private use, while Task 10 evidence honesty and Task 11 sanitization remain in scope); this long-range plan owns post-remediation horizons and 1.0 gates.
- No public release, publish or push occurs without separate explicit owner authorization; external evidence is not required for private milestones.

## Horizon 0: 0.2.0 remediation baseline (current)

- Execute `docs/plans/2026-12-29-expert-panel-remediation.md` Tasks 1-18 in numeric order (Task 1 done; continue 2-18), with the private-use adjustments: Task 9 minimal local release checks only; Task 12 local/offline packaging/docs polish; Task 10 evidence honesty and Task 11 sanitization remain in scope; Task 17 Claude adapter and Task 18 Skills metadata remain in scope.
- Exit criteria: all remediation acceptance criteria pass; `0.2.0` local artifacts/CHANGELOG ready; public release/provenance work explicitly absent by D-02/D-03.

## Horizon 1: 0.3.x contract, interop and developer-workflow stabilization

### LR-1: Contract inventory and compatibility policy

Blocked by: remediation Task 16

Files: modify `PROTOCOL.md`, `PROTOCOL.zh-CN.md`, `docs/03-features.md`, `docs/zh-CN/03-features.md`, `docs/12-cli-reference.md`, `docs/zh-CN/12-cli-reference.md`, `docs/13-configuration-reference.md`, `docs/zh-CN/13-configuration-reference.md`, `ROADMAP.md`, `.agents/memorys/decisions.md`, `docs/adr/README.md`, `docs/zh-CN/adr/README.md`; create `docs/adr/0049-public-contract-and-version-policy.md` and `docs/zh-CN/adr/0049-public-contract-and-version-policy.md` (next free ADR number at landing; coordinate with any earlier ADRs; 0047 is reserved by the pending memory-switch plan and 0048 by remediation Task 17); test `tests/test_json_contracts.py`, `tests/test_governance_gates.py`.

1. Write failing checks/tests for a declared public-contract inventory: CLI commands/exit codes/JSON envelopes, `.agents/targets.json`, `.agents/mcp.json`, `.agents/kit.lock`, `.agents/workspace.json`, generated layer/root markers, packs ledger/install closure, usage report schema; mark stable vs experimental and document deprecation (at least one minor warning before removal).
2. Run: `python3 -m unittest tests.test_json_contracts tests.test_governance_gates` (expect failure where new checks are added).
3. Implement the contract inventory/compatibility policy (extending remediation Task 16 additive-only JSON policy rather than declaring a conflicting one) and update EN/zh docs/ADR index/memory; verify docs mirrors.
4. Run focused tests again (expect pass).
5. Verify: `python3 scripts/check-doc-links.py`, `PYTHONPATH=. python3 -m agents_kit --repo . check --json`, `python3 scripts/run_tests.py --jobs 6`.
6. Commit only when authorized: `docs(contracts): declare public API and compatibility policy`.

### LR-2: Pre-commit gate layering

Blocked by: remediation Task 4, remediation Task 15 (or Horizon 0 complete)

Files: modify `.githooks/pre-commit`, create `.githooks/pre-push`, modify `scripts/install-hooks.sh`, `scripts/install-hooks.cmd`, `docs/06-dev-workflow.md`, `docs/zh-CN/06-dev-workflow.md`, `README.md`, `README.zh-CN.md`, `MANUAL.md`, `MANUAL.zh-CN.md`, `PROTOCOL.md`, `PROTOCOL.zh-CN.md`, `docs/commit-conventions.md`, `docs/zh-CN/commit-conventions.md`, `CONTRIBUTING.md`, `CONTRIBUTING.zh-CN.md`; create or update `tests/test_hooks.py`, `tests/test_run_tests.py`.

1. Write failing tests: pre-commit runs only fast staged checks (`agents-kit check --staged`, doc links; keep Task 15 env guards; commit-msg hook remains separate) and does not invoke the full test suite; pre-push runs the full test suite via `scripts/run_tests.py`; installers configure `core.hooksPath`/executable bits for both hook files (`init --with-hooks` refusal semantics unchanged); `scripts/verify.sh`/`scripts/verify.cmd` remain the full manual gate; generated consumer hooks in `kit_templates.py`/`services/init.py`/`i18n.py` stay pre-commit-only unless a later owner decision changes them.
2. Run: `python3 -m unittest tests.test_hooks tests.test_run_tests` (expect failure).
3. Implement `.githooks/pre-commit` (fast checks only), create `.githooks/pre-push` (full suite), update POSIX/Windows installers and docs, keep commit-msg lint and generated consumer hook behavior unchanged; do not weaken `scripts/verify.sh`/`scripts/verify.cmd`.
4. Run focused tests again (expect pass).
5. Verify: `python3 scripts/check-doc-links.py`, `PYTHONPATH=. python3 -m agents_kit --repo . check --json`, `python3 scripts/run_tests.py --jobs 6`.
6. Commit only when authorized: `chore(hooks): split fast pre-commit from full pre-push`.

### LR-3: Private-use distribution and documentation reconciliation

Blocked by: remediation Task 9, Task 12, Task 15, Task 17

Files: modify `docs/01-positioning.md`, `docs/zh-CN/01-positioning.md`, `docs/03-features.md`, `docs/zh-CN/03-features.md`, `docs/05-distribution.md`, `docs/zh-CN/05-distribution.md`, `docs/06-dev-workflow.md`, `docs/zh-CN/06-dev-workflow.md`, `README.md`, `README.zh-CN.md`, `MANUAL.md`, `MANUAL.zh-CN.md`, `PROTOCOL.md`, `PROTOCOL.zh-CN.md`, `ROADMAP.md`, `.agents/memorys/backlog.md`, `.agents/memorys/status.md`, `.agents/memorys/decisions.md`, optional `.github/workflows/release.yml` if retained; test `tests/test_packaging.py`, `scripts/check-doc-links.py`.

1. Write failing checks for residual public-distribution wording after Tasks 9/12 (files listed above, including `docs/01-positioning.md`, `uvx` examples in `docs/06-dev-workflow.md`, PyPI/signing/upload claims in `docs/05-distribution.md`, PROTOCOL install claims, ROADMAP/backlog/decisions, and optional release workflow): no public PyPI/`uvx`/`pipx` or public GitHub Release publication/attestation/SBOM promise remains; local `.pyz`/wheel + `SHA256SUMS` and optional CI are described accurately.
2. Run: `python3 scripts/check-doc-links.py` and focused doc/packaging checks (expect failure where new assertions are added).
3. Implement the private-use distribution docs/roadmap/backlog/status reconciliation; remove obsolete planned-public-publication claims while keeping the Gitee canonical repository and local build/cache instructions.
4. Run focused checks again (expect pass).
5. Verify: `python3 scripts/check-doc-links.py`, `PYTHONPATH=. python3 -m agents_kit --repo . check --json`, `python3 scripts/run_tests.py --jobs 6`.
6. Commit only when authorized: `docs(dist): align distribution docs with private use`.

### LR-3A: 0.3.0 deprecation release and legacy Skills removal window

Blocked by: LR-1, LR-2, LR-3, remediation Task 18

Files: modify `CHANGELOG.md`, `CHANGELOG.zh-CN.md`, `agents_kit/__init__.py`, `.agents/targets.json`, `.agents/kit.lock`, `packs/targets/default.json`, `.agents/skills/*/SKILL.md` (if needed), `agents_kit/gates/skills.py`, `agents_kit/pack_catalog.py`, `agents_kit/cli/dispatch.py`, `docs/11-workflow-layering.md`, `docs/zh-CN/11-workflow-layering.md`, `docs/12-cli-reference.md`, `docs/zh-CN/12-cli-reference.md`, `PROTOCOL.md`, `PROTOCOL.zh-CN.md`, `packs/skills/README.md`, `.agents/memorys/status.md`, `README.md`, `README.zh-CN.md`; test `tests/test_presets.py`, `tests/test_governance_gates.py`, `tests/test_packs_adapters.py`, `tests/test_cli.py`.

1. Write failing checks for the 0.3.0 release: version/targets/lock metadata and CHANGELOG EN/zh sections move to `0.3.0`; legacy top-level `tier`/`requires` still parse with a deprecation warning and built-in content uses `metadata`; docs state `0.3.x` is the deprecation window and removal happens at 1.0; no public release/signing/PyPI requirements are added.
2. Run focused tests/checks (expect failure before version/changelog update).
3. Implement the `0.3.0` local version/CHANGELOG/metadata update and deprecation-window documentation (this is a local private milestone; no publish/tag unless separately authorized); refresh `kit.lock` only when pack/template files change.
4. Run focused tests/checks again (expect pass).
5. Verify: `python3 scripts/check-doc-links.py`, `PYTHONPATH=. python3 -m agents_kit --repo . check --json`, `python3 scripts/run_tests.py --jobs 6`.
6. Commit only when authorized: `release: cut 0.3.0 deprecation baseline`.

## Horizon 2: 1.0 readiness and API freeze

### LR-4: Internal private-repository pilot validation

Blocked by: LR-1, LR-2, LR-3, remediation Tasks 17-18

Files: create `docs/plans/YYYY-MM-DD-internal-pilot-record.md` and `docs/zh-CN/plans/YYYY-MM-DD-internal-pilot-record.md` (date = execution date; sanitized summary only, detailed private notes stay outside the repository); optionally add a helper/report template under `docs/plans/`; test/check via existing CLI commands (`init`, `adopt`, `packs install <profile|--declared>`, `sync`, `check`, `upgrade --dry-run`, `recover --json`).

1. Prepare a sanitized pilot checklist: repository shape (standalone or nested/workspace/submodule/worktree), version/commit, commands and exit codes, issues found, fixes/waivers, uncovered areas; no internal names, hosts, home paths or secrets.
2. Run the pilot on 1-2 real private repositories (at least one non-self-host repository; include workspace/submodule/worktree where available): `python3 -m agents_kit --repo <repo> init|adopt` -> `packs install <profile|--declared>` -> `sync` -> `check`, plus `upgrade --dry-run` or `recover --json` (read-only without `--write`) where applicable.
3. Record sanitized results in the pilot record; file blockers in backlog/follow-up tasks (not back into the closed remediation task list) and do not hide failures.
4. Re-run pilot commands after blocker fixes where applicable.
5. Verify: `python3 scripts/check-doc-links.py`, `PYTHONPATH=. python3 -m agents_kit --repo . check --json`, `python3 scripts/run_tests.py --jobs 6`.
6. Commit only when authorized: `docs(pilot): record sanitized internal pilot evidence`.

### LR-5: 1.0 readiness review and release gate

Blocked by: LR-1, LR-2, LR-3, LR-3A, LR-4, remediation Tasks 1-18

Files: modify `CHANGELOG.md`, create `CHANGELOG.zh-CN.md` if not already present, create `docs/plans/YYYY-MM-DD-1.0-readiness-record.md` and `docs/zh-CN/plans/YYYY-MM-DD-1.0-readiness-record.md`, modify `agents_kit/__init__.py`, `pyproject.toml`, `setup.py`, `.python-version`, `.github/workflows/ci.yml` (if retained), `.github/workflows/release.yml` (if retained), `CONSTRAINTS.md`, `CONSTRAINTS.zh-CN.md`, `.agents/rules/agentskit/constraints.md`, `packs/targets/default.json`, `.agents/targets.json`, `.agents/kit.lock`, `.agents/skills/**/SKILL.md`, `packs/index.json`, `agents_kit/gates/skills.py`, `agents_kit/pack_catalog.py`, `agents_kit/cli/dispatch.py`, `agents_kit/cli/emit.py`, `docs/11-workflow-layering.md`, `docs/zh-CN/11-workflow-layering.md`, `docs/12-cli-reference.md`, `docs/zh-CN/12-cli-reference.md`, `docs/05-distribution.md`, `docs/zh-CN/05-distribution.md`, `docs/06-dev-workflow.md`, `docs/zh-CN/06-dev-workflow.md`, `PROTOCOL.md`, `PROTOCOL.zh-CN.md`, `README.md`, `README.zh-CN.md`, `MANUAL.md`, `MANUAL.zh-CN.md`, `ROADMAP.md`, `docs/03-features.md`, `docs/zh-CN/03-features.md`, `docs/08-risks-decisions.md`, `docs/zh-CN/08-risks-decisions.md`, `.agents/memorys/status.md`, `.agents/memorys/backlog.md`; test `tests/test_packaging.py`, `tests/test_presets.py`, `tests/test_workspace.py`, `tests/test_upgrade.py`, `tests/test_governance_gates.py`, `tests/test_packs_adapters.py`, `tests/test_cli.py`.

1. Write failing readiness checks for: frozen public-contract inventory and ADR status; legacy Skills top-level `tier`/`requires` removed from gates/catalog/code and migrated content (remediation D-07) with the 0.3.x deprecation window complete; Python support-floor decision recorded with re-evaluated minimum (remediation D-04) and an explicit owner ruling; local/private smoke evidence including Windows cmd wrappers where available or an explicitly documented owner-accepted gap (optional CI is not required); private pilot blockers closed or explicitly waived; host e2e/rollout evidence is honest and 1.0 may close with honest `inconclusive`/`exit0_only` evidence and no server disabled if the 14-day/10-session floor is not met (record residual risk), without bypassing the floor; owner sign-off recorded in the readiness record with owner and ISO date; docs/check/tests green.
2. Run focused readiness tests (expect failure before checklist is complete).
3. Implement version/changelog/metadata updates for `1.0.0` only after all readiness items are satisfied; record owner sign-off (owner/ISO date) and any residual risk in the readiness record; do not add public release signing/PyPI tasks under private use; archive/update roadmap/backlog status.
4. Run focused tests again (expect pass).
5. Verify: `python3 scripts/check-doc-links.py`, `PYTHONPATH=. python3 -m agents_kit --repo . check --json`, `python3 scripts/run_tests.py --jobs 6`; tag/publish only with separate explicit owner authorization.
6. Commit only when authorized: `release: prepare 1.0.0 readiness gate`.

## Post-1.0 Maintenance

- Strict SemVer after 1.0 for LR-1 stable contracts: breaking stable-contract changes require a major release; deprecate stable contracts for at least one minor before removal; contracts marked experimental are exempt until promoted.
- Keep ADR-0044 maintenance-mode scope discipline; no new capability in workspace/journal/recover/upgrade orchestration/ecosystem-scan without owner-approved ADR.
- Keep preset curation cadence and periodic docs/check audits; keep private-use distribution constraints unless owner re-decides public release.

## Deferred and Not Planned (private-use scope)

- Public PyPI/uvx/pipx publication, GitHub public release publication, external CI evidence, attestation/SBOM/PEP 740/Sigstore/GPG/minisign signing: not planned unless owner later re-decides public release and new adjudication/ADR.
- Remote/shared packs, independent pack versions/signing, long-tail host adapters, MCP remote auth client/gateway/runtime, daemon/leases/control-plane, extra locales, personal global skill install: deferred; re-open only on real private need with owner-approved ADR or explicit request.
- Rollout trial result remains locked until `2027-01-12T02:00:00Z` and at least 10 project sessions; otherwise `inconclusive` with no server disabled.

## Acceptance Criteria

- Horizon 0 completes remediation acceptance criteria under private-use adjustments.
- Horizon 1 produces a declared public-contract inventory/compatibility policy, fast pre-commit + full pre-push hooks, and docs/roadmap/backlog consistent with private/local distribution.
- Horizon 2 has sanitized pilot evidence from 1-2 real private repositories and a completed 1.0 readiness checklist with owner sign-off; no hidden waiver for failed gates.
- Every phase passes `python3 scripts/check-doc-links.py`, `PYTHONPATH=. python3 -m agents_kit --repo . check --json`, and `python3 scripts/run_tests.py --jobs 6` with fresh output.
- No commit/push/release occurs without explicit owner authorization; no public provenance/signing or PyPI work is reintroduced under private-use scope.
