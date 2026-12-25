# pico32f: floating point

This extension adds single-precision floating point to pico32 with `extends: ../isa.yaml`.

## What it adds

- **Registers:** a second file, `fpr`, with 32 registers of type `f32`. Their ABI names include `fa0`
  to `fa3`, `fs0`, `fs1`, and `ft0` to `ft2`.
- **Arithmetic:** `FADD`, `FSUB`, and `FMUL`. Their behaviors look like the integer ones, such as
  `rd = rs1 + rs2`. The compiler treats them as floating point because the registers hold `f32`
  values.
- **Memory:** `FLW` and `FSW` load and store a float. The address comes from an integer register.
- **Function calls:** `fp_arg_registers` and `fp_ret_registers` in the `abi:` block pass floats in
  `fa*` registers.

## Why it repeats the `gpr` file

An extension that declares any register file replaces the base's whole list. This one adds `fpr`, so it
must also repeat `gpr`. It repeats the `abi:` block to add the floating-point registers. It inherits
everything else.

## Try it

Run these commands from this directory:

```sh
# A compiler with a real float register class + FADD patterns:
uv run isa-archive generate -i isa.yaml -t llvm -o build/fp-llvm
grep -n 'FPR : RegisterClass\|ISD::FADD\|CCIfType<\[f32' \
    build/fp-llvm/llvm/lib/Target/PICO32F/*.td build/fp-llvm/llvm/lib/Target/PICO32F/*.cpp

# QEMU helpers that do real float math (f2u32(u2f32(a) + u2f32(b))):
uv run isa-archive generate -i isa.yaml -t qemu-isa -o build/fp-qemu
```

After you build `clang` from this ISA, it compiles [`programs/float.c`](programs/float.c) to `FLW`,
`FMUL`, and `FADD`. [`02_build_llvm.sh`](../../scripts/02_build_llvm.sh) shows the build steps.

## Limitations

There are no instructions that convert between floats and integers or compare floats. For that reason,
`float.c` checks the bits of its result instead of printing it.
