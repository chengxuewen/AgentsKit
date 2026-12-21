# Platform Compatibility (common)

Code, scripts and generated files should work on Linux, macOS and Windows unless the project explicitly targets one OS.

## Paths and Files

- Use platform-aware path APIs (`pathlib`/`os.path`/`filepath` equivalents); avoid hardcoded `/bin/...`, `C:\...` or home directories.
- Accept both path separators when parsing user/config input; normalize where comparisons require it.
- Use LF for generated text files and stable JSON ordering/indentation; preserve existing line endings where required by tooling.
- Avoid case-only filename collisions and characters invalid on Windows (`<>:"|?*`).

## Shells and Wrappers

- Keep POSIX `.sh` and Windows `.cmd` wrappers thin over a shared cross-platform core (Python/Node/etc.).
- Use `python3` with fallback to `py -3`/`python` on Windows wrappers; quote paths with spaces.
- Avoid POSIX-only commands (`grep`, `sed`, `chmod`, `ln -s`) in required cross-platform flows; implement logic in the shared core or provide equivalents.
- For executable bits, set them where supported and handle non-POSIX filesystems gracefully.

## Environment and Tests

- Use `os.pathsep`, `sys.executable`, `tempfile`, and environment-variable lookups; do not assume `HOME`, `/tmp` or a specific shell.
- Tests should use temporary directories, skip unsupported symlink/permission cases, and avoid platform-specific assertions without guards.
- Document platform-specific requirements clearly and verify at least one command path per supported OS/CI matrix entry.
