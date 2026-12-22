---
paths:
  - "**/*.c"
  - "**/*.h"
  - "**/CMakeLists.txt"
  - "**/Makefile"
  - "**/Makefile.*"
---
# C Testing

> This file extends [common/testing.md](../common/testing.md) with C-specific content.

## Framework

- Prefer **Unity** (with CMock/ThrowTheSwitch) or **CMocka**; use **CTest**/project build integration.
- Keep tests deterministic and isolated; inject dependencies via functions/pointers or link-time fakes.
- Separate unit tests (internal behavior) from integration tests (APIs, I/O, build wiring).

## Structure

```c
void test_parse_rejects_overflow(void) {
    /* Arrange */
    char buf[] = "999999999999999999999";
    /* Act */
    long out = 0;
    int rc = parse_long(buf, &out);
    /* Assert */
    TEST_ASSERT_EQUAL_INT(ERR_RANGE, rc);
}
```

## Verification

```bash
cmake -S . -B build -DCMAKE_C_FLAGS="-fsanitize=address,undefined -g"
cmake --build build && ctest --test-dir build --output-on-failure
valgrind --leak-check=full ./build/test_binary  # where available
```

Use sanitizers (ASan/UBSan) in CI where feasible; add fuzz tests for parsers/protocols. Test invalid input, allocation failure and boundary sizes; never disable assertions to pass.
