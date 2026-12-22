# Commit Message Conventions

English | [简体中文](zh-CN/commit-conventions.md)

This document defines the commit message and commit hygiene rules for the AgentsKit repository. The rules apply to human contributors and AI-assisted commits alike, and are enforced locally by [`.githooks/commit-msg`](../.githooks/commit-msg) via [`scripts/commit-lint.py`](../scripts/commit-lint.py). Configuration defaults live in [`.commitlint.json`](../.commitlint.json).

## 1. Research Summary and Sources

We reviewed established community specifications and tooling before choosing a small, enforceable policy that fits a Python 3.8+ standard-library-only project:

| Source | Key idea adopted | How it informs AgentsKit |
|---|---|---|
| [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) | Structured `<type>[optional scope]: <description>`, optional body, optional footers; `BREAKING CHANGE:`/`!` communicates incompatible changes | Adopt the type/scope/subject grammar and footer conventions; use `BREAKING CHANGE:` (and allow `BREAKING-CHANGE:`), `Refs:`/`Closes:`; no npm-style release tooling is required |
| [Angular commit message guidelines](https://github.com/angular/angular/blob/main/CONTRIBUTING.md#commit) | Explicit type list, optional scope, short imperative subject, body explains motivation and differences, footers for breaking changes/references | English imperative subject, lowercase first word, no trailing period, body explains *what/why*, scopes map to modules |
| [commitlint](https://commitlint.js.org/) / [rules reference](https://commitlint.js.org/reference/rules.html) | Rule-based linting of type enum, scope format, subject length/case, header length, body/footer blank-line rules | Mirror the enforceable subset in stdlib Python (`type-enum`, `scope-format`, `subject-max-length`, `header-max-length`, `body-leading-blank`, `footer-leading-blank`, `footer-format`); avoid Node.js runtime dependency |
| [gitlint](https://jorisroovers.com/gitlint/) / [rules](https://jorisroovers.com/gitlint/latest/rules/) | Title/body line-length limits, separated body/footer blocks, imperative title checks | Enforce header <= 100, subject <= 72, body lines <= 100, body/footer separation, and imperative/vague-word heuristics |
| [Kubernetes commit message guidelines](https://github.com/kubernetes/community/blob/master/contributors/guide/pull-requests.md#commit-message-guidelines) | Concise one-line summary, explanatory body, reference trailers, reviewable/atomic changes | Keep subject concise and concrete; reference issues with `Refs:`/`Closes:` when applicable; one logical change per commit |
| [Pro Git — Commit Guidelines](https://git-scm.com/book/en/v2/Distributed-Git-Contributing-to-a-Project#_commit_guidelines) | 50-character summary guidance, blank line, wrapped body (~72 chars), imperative mood | Use a short imperative subject (hard limit 72; prefer <= 50), blank line before body, wrapped body lines (hard limit 100; prefer <= 72). Note: Git does not enforce these rules by itself — hooks/lint must do it |

Synthesis and deliberate trade-offs:

- **Standard library only**: we implement our own small linter instead of adding Node `commitlint` or Python `gitlint` as runtime dependencies.
- **Enforced, not aspirational**: the hook/rules are intentionally narrow enough to automate reliably; prose quality and "does the body explain why" remain reviewer responsibilities.
- **Reverts and merges**: use `revert: ...` commits; the linter does not special-case merge commits, so keep the repository history linear or lint merge messages explicitly if a merge workflow is adopted later.
- **No mandatory AI/tool trailers**: humans and AI agents use the same format. Add `Co-authored-by:`/`Signed-off-by:` only when the owner/project actually requires it.

## 2. Format

```text
<type>(<scope>): <subject>

<body>

<footer>
```

- The scope is optional; formats `<type>(<scope>): <subject>` and `<type>: <subject>` are both valid.
- The header is one line: `type`, optional `(scope)`, colon, one space, subject.
- Leave exactly one blank line between the header and the body, and one blank line between the body and a footer block.

### 2.1 Types

| Type | Use for |
|---|---|
| `feat` | User-visible capability or new behavior |
| `fix` | Bug fix or correctness repair |
| `docs` | Documentation, comments, README/MANUAL/PROTOCOL/ADR text only |
| `refactor` | Internal restructuring without intended behavior change |
| `test` | Adding or fixing tests, fixtures or test helpers |
| `chore` | Maintenance, repository tooling, configs, hooks, housekeeping |
| `build` | Packaging, release build scripts, dependency/tooling build changes |
| `ci` | CI configuration and automation |
| `perf` | Performance improvement |
| `revert` | Reverting an earlier commit |
| `style` | Formatting/whitespace only, no logic change |

`wip`, `update`, `misc` and ad-hoc type words are rejected. Choose the type by the primary intent; do not mix unrelated types in one commit — split them.

### 2.2 Scopes

Scope is optional but recommended when a change is localized. Use a lowercase module/area name (letters, digits, `.`, `_`, `/`, `-`), for example for this repository:

`cli`, `mcp`, `init`, `sync`, `check`, `status`, `doctor`, `adopt`, `guard`, `config`, `i18n`, `launcher`, `hooks`, `commits`, `agents`, `rules`, `skills`, `memory`, `readme`, `docs`, `protocol`, `tests`, `packaging`.

### 2.3 Subject

- English, ASCII, imperative mood: "add", "fix", "document", "enforce" — not "added"/"adds"/"adding".
- Start with a lowercase word.
- Concise and specific; avoid vague phrases such as "update stuff", "fix bug", "misc changes", "wip".
- No trailing period (`.` or `。`).
- Maximum **72 characters** (prefer <= 50 when possible); repeated spaces are rejected.

Good:

```text
feat(mcp): add per-project override merge
fix(guard): reject symlinked generated targets
docs(readme): clarify clone placement and shims
test(commit): cover footer and body lint rules
```

Bad:

```text
feat: Added mcp support.
fix: update stuff
wip: misc
docs(cli): Update docs
```

### 2.4 Body

- Recommended/required by default (`require_body: true` in `.commitlint.json`; can be disabled per config for trivial commits).
- Explain **what changed and why**, constraints/decisions, and side effects — do not merely restate the diff.
- Write in English (documentation bodies may quote Chinese identifiers if needed).
- Wrap lines to **<= 100 characters** (prefer <= 72); separate paragraphs with a blank line.
- Include validation commands and truthful results, especially for behavior changes:

```text
Validation:
- python3 -m unittest discover -s tests (<N> tests pass)
- python3 scripts/check-doc-links.py (RELATIVE_LINKS_OK + DOC_PARITY_OK + DOC_STYLE_OK)
```

### 2.5 Footers

Place footers after the body, separated by one blank line. Supported tokens in `.commitlint.json`:

- `BREAKING CHANGE: <description>` or `BREAKING-CHANGE: <description>` — incompatible change; describe migration.
- `Refs: #123` / `Closes: #123` / `Fixes: #123` — issue/reference links.
- Optional trailers: `Reviewed-by:`, `Co-authored-by:`, `Signed-off-by:`.
- Every footer must use `<Token>: <non-empty value>`; malformed lines such as `BREAKING CHANGE missing colon` or `Refs:` fail linting.
- Do not add AI/tool attribution trailers unless the owner explicitly asks for them.

## 3. Commit Hygiene and Atomic Commits

- One logical change per commit. Do not mix refactoring, feature work, formatting and unrelated docs in one commit; split into a small sequence of reviewable commits.
- Every commit should leave the repository usable for its scope; run relevant checks before committing.
- Never commit build artifacts (`dist/`, `*.pyz`), generated caches (`__pycache__/`), secrets/tokens, or `.agents/mcp.local.json`.
- Do not hand-edit generated files (`.mcp.json`, `.opencode/opencode.json`, launcher outputs). Change `.agents/`/templates and run `sync`; keep generated changes in the same logical commit as their source change.
- Do not use `git commit --no-verify` to bypass hooks. If a hook is genuinely wrong, fix the hook/config in a reviewed commit.
- Rewriting commit messages is allowed only for unpublished commits (`git commit --amend`/interactive rebase) and must not change the original commit's tree/content; never rewrite published history.

## 4. Local Tooling and Enforcement

The linter is stdlib-only Python and works on any platform where Python 3.8+ is available:

```bash
# Validate a message file (used by .githooks/commit-msg)
python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG

# JSON output and exit codes
python3 scripts/commit-lint.py --message-file msg.txt --json
git log -1 --format=%B | python3 scripts/commit-lint.py --stdin

# Lint every commit in a git revision range (CI/PR mode)
python3 scripts/commit-lint.py --range origin/main..HEAD
```

Exit codes: `0` valid, `1` lint violations, `2` usage/IO/config error (including invalid git revision ranges). `--range` cannot be combined with `--message-file` or `--stdin`; an empty range is valid and reports zero commits checked. Range JSON adds `mode`, `range`, `commits_checked`, `commits`, and flattened `errors` carrying each failing commit SHA and subject.

Config resolution: `--config PATH` if provided; otherwise `.commitlint.json` in the current directory or repository root; otherwise built-in defaults. Supported keys (see `.commitlint.json`): `allowed_types`, `allow_scopes`, `require_scope`, `scope_pattern`, `max_header_length`, `max_subject_length`, `max_body_line_length`, `require_body`, `require_blank_line_after_header`, `forbid_trailing_period`, `disabled_words`, `past_tense_words`, `gerund_words`, `allowed_footer_tokens`.

Git hooks (local configuration, managed by the repository):

```bash
./scripts/install-hooks.sh   # sets core.hooksPath=.githooks (run once per clone)
```

- `.githooks/commit-msg`: runs `scripts/commit-lint.py --message-file "$1"` and blocks invalid messages.
- `.githooks/pre-commit`: runs `agents-kit check --staged` (staged Git index snapshot), relative Markdown link check, and the commit-lint unit tests.
- CI/remote checks can run the same commands: `python3 scripts/commit-lint.py --message-file <saved-message>`, `python3 scripts/commit-lint.py --range <base>..<head>` (validates each commit in the range; the CI workflow uses the PR/base range and a `HEAD~1..HEAD` or `HEAD` fallback on new branches) and `python3 -m unittest discover -s tests` (offline, no network).
- Windows: Git for Windows provides the POSIX shell used by `.githooks/*`; invoke the Python linter directly as `py -3 scripts/commit-lint.py --message-file ...` when running checks manually.

### AI-assisted commits

Automated agents and AI coding tools must follow the exact same rules:

1. Write conventional `type(scope): subject` headers in English imperative mood.
2. Add a truthful body explaining what/why and the verification commands actually run.
3. Use footers only when applicable (`BREAKING CHANGE:`, `Refs:`, `Closes:`); do not add tool/AI signature trailers by default.
4. Run relevant tests/lints before committing and never claim unrun validation.
5. Never bypass local hooks; keep generated artifacts and secrets out of commits.
