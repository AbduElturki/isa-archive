# Examples

| Example | What it is |
|---|---|
| [`tutorial/`](tutorial/README.md) | pico32, a 32-bit CPU that you build in four parts |
| [`npu-probe/`](npu-probe/README.md) | An accelerator that doesn't run C |
| [`wide-probe/`](wide-probe/), [`wide-probe-be/`](wide-probe-be/) | The smallest ISAs with 128-bit instructions, in little-endian and big-endian |

## pico32

Each part of the tutorial has a complete set of manifests and a walkthrough:

| Snapshot | What it adds |
|---|---|
| [`pico32-part1`](tutorial/pico32-part1/README.md) | Four instructions and a QEMU board |
| [`pico32-part2`](tutorial/pico32-part2/README.md) | Branches, loads, and jumps, so you can write loops |
| [`pico32-part3`](tutorial/pico32-part3/README.md) | A calling convention and compiler roles, so you can compile C |
| [`pico32-part4`](tutorial/pico32-part4/README.md) | A uArch manifest and three extensions |

Each extension in part 4 uses `extends:` to build on the same base:

- [`mul/`](tutorial/pico32-part4/mul/) adds a multiply instruction.
- [`fp/`](tutorial/pico32-part4/fp/README.md) adds single-precision floating point.
- [`sys/`](tutorial/pico32-part4/sys/README.md) adds control registers, traps, and interrupts.

The scripts in [`tutorial/scripts/`](tutorial/scripts/) build QEMU and LLVM and run a demo.

## Generate from an example

Run these commands from the repository root:

```sh
uv run isa-archive generate -i examples/tutorial/pico32-part4/isa.yaml -t all -o build/pico32
uv run isa-archive generate -i examples/npu-probe/isa.yaml             -t c   -o build/npu
```

The [CLI reference](../docs/cli.md) lists every target.
