---
paths:
  - "**/*.c"
  - "**/*.h"
  - "**/CMakeLists.txt"
  - "**/Makefile"
  - "**/Makefile.*"
---
# C Patterns

> This file extends [common/patterns.md](../common/patterns.md) with C-specific content.

## Opaque Handles / Modules

Expose opaque structs and factory/destroy functions so callers cannot depend on layout:

```c
typedef struct session session_t;
session_t *session_new(const config_t *cfg);
int session_start(session_t *s);
void session_free(session_t *s);
```

Return status codes and out-parameters for results; document ownership and thread-safety.

## Cleanup Pattern

Use a single cleanup path for multiple resources (portable, clear rollback):

```c
int rc = ERR_OK;
buf = malloc(size);
if (!buf) { rc = ERR_NOMEM; goto out; }
if (open_file(path, &fd) != 0) { rc = ERR_IO; goto out; }
/* ... */
out:
    if (fd >= 0) close(fd);
    free(buf);
    return rc;
```

## Boundaries and Buffers

- Keep data structures value-oriented where practical; pass `(ptr, len)` pairs and check lengths before arithmetic.
- Use explicit serialization/parsing helpers; never cast network/file bytes directly to structs.
- Prefer arena/buffer pools with clear lifetimes for hot paths; measure before adding complexity.
- Keep public headers free of implementation-only includes; avoid circular header dependencies.

## Reference

See also [common/patterns.md](../common/patterns.md) and `code-simplification`.
