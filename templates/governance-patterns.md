# Governance Patterns (Copyable Templates)

Reusable patterns for project-owned checks. AgentsKit does not execute a project gate runner inside `check`; copy the parts that fit your repository.

## Tri-state gate protocol

Each gate script reports exactly one result: `ok`, `skip`, or `fail`. A skip names its reason and a `fix` command; missing results or an exit code that disagrees with the reported status fail closed. Run a `--list` census of gate legs and make CI `--strict` treat a required skip as failure.

```sh
gate_ok()   { printf 'ok %s: %s\n' "$1" "${2:-}" >&2; exit 0; }
gate_skip() { printf 'skip %s: %s (fix: %s)\n' "$1" "$2" "$3" >&2; exit 0; }
gate_fail() { printf 'fail %s: %s\n' "$1" "$2" >&2; exit 1; }
```

## Executable constraints and negative proof

A constraint is real only when it has a runnable command and a pass/fail criterion. Before trusting a new gate, plant a violation, watch it go red, then remove it and watch it go green (negative proof). Prefer an existing gate first, then a script, then a rule, then a process.

```text
C<n>: "<constraint>" + `<runnable check command>`; negative proof: planted violation produced red before green.
```

## Evidence and claim lint

For decision records, a sentence claiming something is covered, tested, or verified must name the test or command (`tests/...`, `scripts/...`, or a backticked command). Unsupported claims are speculation; label them explicitly.

```text
Verified by `<command or test path>` — observed result: `<summary>`.
```

## Role/team and quota patterns

- Give every role a single acceptance criterion (`My acceptance:`) that no other role can sign.
- Team `lead`/`members` must name existing roles; keep teams small and bounded.
- Optional quotas can cap role files, MCP servers, and members per team from one documented table; keep skills report-only unless a project chooses stricter limits.
- Track generated files in git and keep them out of ignore patterns; regenerate/sync before review instead of hand-editing.
