# Common Patterns

## Before Writing New Code

Search for existing project utilities and proven open-source patterns. Evaluate options for security, maintainability, license and fit before adopting or porting code. Prefer a small proven approach over speculative frameworks.

## Architecture Patterns

- **Repository / boundary adapter**: hide storage or external services behind a narrow interface; business logic depends on the abstraction, not the mechanism.
- **Service layer**: keep transport/UI thin; put business rules in testable services.
- **Dependency injection**: pass collaborators via constructors/parameters; avoid hidden global singletons.
- **DTO / value objects**: explicit typed models at boundaries; validate once, then trust the typed value.
- **API response envelope**: consistent success/data/error/metadata shape (or RFC 9457-style problem details) with schemas for every response.
- **Errors as values**: typed errors in libraries, contextual errors in applications; map to stable user-facing codes.

## Reliability Patterns

- **Idempotency keys** for retried writes/webhooks; deduplicate at the boundary.
- **Retries**: only for transient failures; exponential backoff with jitter, bounded attempts and a circuit breaker for remote dependencies.
- **Timeouts and cancellation** on all I/O; do not leave unbounded waits.
- **Feature flags** for risky rollouts; keep old/new paths independently testable and remove flags after rollout.

## Anti-Patterns

Avoid god objects, hidden global state, circular module dependencies, copy-paste implementations, unbounded queries, string-built SQL/shell, and speculative generic frameworks. Keep modules organized by domain/feature.
