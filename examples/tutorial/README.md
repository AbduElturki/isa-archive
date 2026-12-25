# Tutorial: build pico32

In this tutorial, you design a small CPU in YAML. By the end, you'll have a simulator that runs it, an
assembler, and a `clang` that compiles C for it.

pico32 is a 32-bit, little-endian ISA with 32 registers, `r0` to `r31`. `r0` always reads zero. It
starts with four instructions and ends with fourteen.

## The parts

| Part | You add | At the end |
|---|---|---|
| [1. Hello, pico32](pico32-part1/README.md) | Four instructions, a UART, and a power switch | Your program prints `H` in QEMU |
| [2. Branches, loads, and jumps](pico32-part2/README.md) | Nine instructions, constants, and enums | An assembly loop prints the alphabet |
| [3. Compile C](pico32-part3/README.md) | ABI names and compiler roles | Your `clang` compiles `fib.c`, and your QEMU runs it |
| [4. Extend the ISA](pico32-part4/README.md) | A multiply extension and a uArch manifest | C uses your multiply instruction, and you have a manual and SystemVerilog |

Most of the waiting is in two builds, which you do once. QEMU takes 10 to 20 minutes in part 1, and
LLVM takes 40 to 60 minutes in part 3. After you change the ISA, QEMU rebuilds in seconds and LLVM in
minutes.

## Before you start

- Do the [quickstart](../../docs/getting-started/quickstart.md) if you haven't used the tool before.
- For part 1, install the QEMU build tools. For part 3, install the LLVM ones.
  [Installation](../../docs/getting-started/installation.md#optional-tools) lists both.

## Why pico32 borrows RISC-V's field positions

pico32 puts its opcode, registers, and immediate bits where RISC-V puts them, and labels its object
files as `riscv32`. The mnemonics, register names, and ABI are its own.

This is because of the linker. A linker patches addresses into specific bits of an instruction, and it
supports only the positions that it already knows. Since pico32 uses RISC-V's positions, the LLD that
comes with LLVM can link its programs. With your own positions, you could still use the simulator and
the [assembler](../../docs/targets/assembler/README.md), but you couldn't link compiled C.
[Linking](../../docs/targets/compiler/build-and-use.md#linking) has the details.

## If you get stuck

The directory for each part contains the finished manifests. Compare yours with them, or continue from
the snapshot:

```sh
diff -r my-pico32/ pico32-part1/
```

The scripts in [`scripts/`](scripts/) run the QEMU and LLVM builds for you.

Next: [Part 1, Hello, pico32](pico32-part1/README.md)
