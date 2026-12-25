# Examples

Use this page to find the example closest to your ISA.

| Example | What it demonstrates |
|---|---|
| [`tutorial/pico32-part1` to `part4`](../examples/tutorial/README.md) | A 32-bit CPU that grows from 4 instructions to a target that compiles C |
| [`tutorial/pico32-part4/mul`](../examples/tutorial/pico32-part4/mul/) | An `extends:` layer that adds a multiply instruction |
| [`tutorial/pico32-part4/fp`](../examples/tutorial/pico32-part4/fp/README.md) | A second register class for `f32`, and an ABI that passes floats in registers |
| [`tutorial/pico32-part4/sys`](../examples/tutorial/pico32-part4/sys/README.md) | Control registers, traps, and interrupts |
| [`npu-probe`](../examples/npu-probe/README.md) | A big-endian accelerator with vectors, tiles, and predicates, and no stack |
| [`wide-probe`](../examples/wide-probe/) and [`wide-probe-be`](../examples/wide-probe-be/) | 128-bit instruction words, in little-endian and big-endian |

## pico32

```mermaid
flowchart LR
    Part1["Part 1<br/><i>4 instructions, a UART</i><br/>runs in QEMU"] --> Part2["Part 2<br/><i>branches, loads, jumps</i><br/>assembly loops"]
    Part2 --> Part3["Part 3<br/><i>ABI, compiler roles</i><br/>clang compiles C"]
    Part3 --> Part4["Part 4<br/><i>extends: layers</i><br/>intrinsics, manual, RTL"]
```

Each part's finished manifests sit beside its `README.md`. If your version misbehaves, compare it
with the snapshot:

```sh
diff -r my-pico32/ examples/tutorial/pico32-part3/
```

Three scripts build and run the whole toolchain:

```sh
bash examples/tutorial/scripts/01_build_qemu.sh   # YAML to qemu-system-pico32, about 15 min
bash examples/tutorial/scripts/02_build_llvm.sh   # YAML to clang, about 40 min
bash examples/tutorial/scripts/03_run_demo.sh     # compile fib.c and run it
```

The three extension layers in part 4 each extend the same base, and none of them changes it. Copy
that structure when your ISA has optional features.

## npu-probe

Start here if your target doesn't run C. The example sets `profile: kernel-only`, so the compiler
report doesn't ask for a stack or function calls. Its
[README](../examples/npu-probe/README.md) says what each feature tests.
