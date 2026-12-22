# Coding Style (common)

Language-agnostic baseline. Language packs under `.agents/rules/<language>/` extend and may override these defaults where idiom requires it.

## Core Principles

- **KISS**: prefer the simplest solution that actually works; optimize for clarity.
- **DRY**: extract real repetition; do not create speculative abstractions.
- **YAGNI**: do not build features or generality before they are needed.
- **Immutability by default**: prefer new values over in-place mutation where the language supports it ([language note](#language-note) applies).
- **Small cohesive units**: keep files focused (roughly 200-400 lines; 800 hard ceiling) and functions short (roughly <50 lines). Split by domain, not by file type.

## Error Handling

- Handle errors explicitly at every boundary; never silently swallow failures.
- Library code returns typed errors; application code adds context and user-facing messages.
- Log detailed context server-side; never expose stack traces, secrets or internal paths to users.
- Retry only transient failures (timeouts, connection resets, 5xx); do not retry validation, auth or not-found errors. Use exponential backoff with jitter and a circuit breaker for remote calls.

## Input Validation

- Validate at system boundaries (user input, network, files, environment); fail fast with clear messages.
- Prefer parse-don't-validate: convert untrusted data into typed values once at the boundary.

## Naming and Structure

- Follow the existing project conventions first; match local style even if you would choose differently.
- Use descriptive names; boolean names read as `is_`/`has_`/`should_`/`can_`.
- Avoid deep nesting (>4 levels), magic numbers and duplicated business rules; use early returns and named constants.

## No Hardcoded Values

Never hardcode secrets, tokens, private URLs, environment-specific hosts, ports or machine paths. Use configuration, environment variables or a secret manager. Prototype-only literals must be marked with `TODO:` and a replacement plan.

## Code Quality Checklist

- [ ] Readable names and focused functions
- [ ] Explicit error handling; no swallowed errors
- [ ] Inputs validated at boundaries
- [ ] No hardcoded secrets/ports/URLs/machine paths
- [ ] No debug prints or temporary hacks left behind
- [ ] Behavior covered by tests and verified with a runnable command

## Language Note

Language-specific rules take precedence where a principle is not idiomatic (for example Go pointer receivers or Rust ownership). Document intentional deviations in the language pack or project rules.
