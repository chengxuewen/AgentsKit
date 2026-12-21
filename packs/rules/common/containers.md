# Containers (common)

Treat container configuration as production code: reproducible, minimal and secure.

## Dockerfile

- Pin base image versions/digests where reproducibility matters; prefer minimal images and multi-stage builds for compiled apps.
- Order layers for cache: dependency manifests/lockfiles first, source later; add `.dockerignore` for `.git`, secrets, build artifacts and caches.
- Run as a non-root user where possible; do not bake secrets, tokens or local config into layers or build args.
- Use `exec`/PID-1-friendly entrypoints, explicit `EXPOSE`, health checks where useful, and signal-safe shutdown.
- Keep build-time tools out of the runtime image; document required native dependencies.

## Compose and Local Development

- Pin image tags and mount only what is needed; keep dependency caches/build artifacts in named volumes, not bind mounts, when performance matters.
- Map ports explicitly and document required UDP/TCP ranges; avoid exposing debug/admin ports publicly.
- Use healthchecks/depends_on conditions; keep secrets in untracked env files/secret stores, never committed.
- Provide one-command start/stop/test commands and document how to verify inside the container (`exec`, logs, health endpoint).

## Verification

- [ ] `docker build` succeeds cleanly and image runs as non-root
- [ ] `docker compose config` validates; services become healthy
- [ ] No secrets in `docker history`/layers/config; `.dockerignore` effective
- [ ] Tests/smoke checks run in the same environment as CI/production
