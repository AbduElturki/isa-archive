# C and Rust intrinsics

```sh
isa-archive generate --isa my-isa/isa.yaml -t c    -o build/sw
isa-archive generate --isa my-isa/isa.yaml -t rust -o build/sw
```

These headers let C and Rust programs use your instructions directly. Some instructions have no
matching C operation, so a wrapper is the only way to reach them. The doc comment on each wrapper says
when that is the case.

## Generated files

`-t c` writes `.h` files, and `-t rust` writes `.rs` files:

| File | Contents |
|---|---|
| `{isa}_intrinsics` | One inline-assembly wrapper per instruction |
| `{isa}_structs` | One struct per [Operand](../../yaml/types.md#operand), with a constructor |
| `{isa}_csrs` | Constants for your CSRs and their fields |

For an operand named `Point` with two fields, the C header contains:

```c
typedef struct __attribute__((packed)) {
    uint32_t x;
    uint32_t y;
} Point_t;

static inline Point_t Point(uint32_t x, uint32_t y) { ... }
```

## Use them

```c
#include "pico32_intrinsics.h"
```

Compile with [your generated clang](../compiler/build-and-use.md). Other assemblers don't know your
mnemonics.

An immediate must be a constant that the compiler knows. In C, an instruction with an immediate is a
macro. In Rust, it is a function with a `const` generic parameter.

If a schema or an instruction has [`constraints:`](../../yaml/schemas.md#constraints), its wrapper
checks them with an assertion.

## Limitations

See [the limits of the intrinsics](../../limitations.md#c-and-rust-intrinsics).
