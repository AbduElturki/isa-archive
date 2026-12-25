# npu-probe: an accelerator ISA

This ISA checks that the generators don't assume a RISC-style CPU. It is big-endian, has 64-bit
instructions, and has no stack or function calls. It isn't meant to run C.

## What it tests

| Feature | What it checks |
|---|---|
| `byte_order: big` | A big-endian QEMU target and big-endian NOPs in LLVM |
| 64-bit instructions | The wide instruction fetch in QEMU |
| `gpr` with no aliases | The generators don't invent `sp`, `ra`, or `zero` |
| `vreg` (128-bit) and `VADD` | 128-bit arithmetic in QEMU. LLVM leaves these out. |
| `preg` (1-bit) and `PSET_LT` | Registers narrower than any C type. LLVM leaves these out. |
| `qreg` and `QMOV` | A [`ScalarType`](../../docs/yaml/types.md#scalartype) for an 8-bit float |
| `vec` with `VLANEADD`, `VLOAD`, and `VSTORE` | A vector of four `i32` values, which LLVM can use |
| `fvec` and `VFADD` | A vector of four `f32` values |
| `tile` with `TMOV` and `TROWMOV` | An 8 by 8 tile, copied by element and by row. LLVM leaves these out. |
| `TSETVALID` and `TCOPYLAYOUT` | Register [attributes](../../docs/yaml/registers.md#attributes) |
| `profile: kernel-only` | A compiler report that doesn't require C support |

## Generate it

```sh
isa-archive generate --isa examples/npu-probe/isa.yaml -t qemu -o build/npu-qemu
isa-archive generate --isa examples/npu-probe/isa.yaml -t llvm -o build/npu-llvm
```

Both commands succeed. The LLVM command prints two kinds of warning:

- `preg`, `tile`, and `vreg` have no LLVM register class.
- `VADD`, `PSET_LT`, `TMOV`, `TROWMOV`, `TSETVALID`, and `TCOPYLAYOUT` use those files, so the backend
  leaves them out.

The report says `COMPILER-COMPLETE`, because `kernel-only` requires nothing. To see what C would need,
remove the `compiler:` block and generate again. The report then lists the missing roles and the
missing `sp`, `ra`, and `zero` aliases.

## Limitations

See [the limits on registers](../../docs/limitations.md#registers-and-state) and
[the limits of the QEMU target](../../docs/limitations.md#qemu-emulator).
