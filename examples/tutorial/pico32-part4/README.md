# Part 4: Extend the ISA

In this part, you add a multiply instruction without editing pico32. You then generate C headers, a
manual, and SystemVerilog.

This directory has the finished files.

## Add an extension

C programs that multiply don't link yet, because pico32 has no multiply instruction. You'll add one in
a separate ISA that extends pico32.

First, prepare the base:

1. In `isa.yaml`, change `version` to `"0.4"`.
2. In `constants.yaml`, add `MULDIV: 1` to the `F7_ALU` enum.

Then create a `mul/` directory next to `isa.yaml`, with two files:

```yaml
# mul/isa.yaml
apiVersion: isa-archive/v1
kind: ISA
metadata:
  name: pico32m
  description: pico32 with a hardware multiply instruction
spec:
  version: "0.4"
  extends: "../isa.yaml"      # inherit all of pico32
  includes:
    - "instructions.yaml"     # add what's new
```

```yaml
# mul/instructions.yaml
apiVersion: isa-archive/v1
kind: Instruction
metadata:
  name: MUL
  description: Integer multiplication (low 32 bits)
spec:
  schema: RType              # reuse pico32's R-type layout
  exec_type: mul_int
  opcode: OP
  funct3: F3_ALU.ADD_SUB
  funct7: F7_ALU.MULDIV      # a new F7_ALU enum value, added in part 4's constants.yaml
  behavior: "rd = rs1 * rs2"
  description: "rd ← (rs1 × rs2)[31:0]"
```

`pico32m` inherits everything from pico32, including its registers, machine, ABI, and compiler
settings. Validate it:

```sh
$ isa-archive parse pico32/mul/isa.yaml
Validated pico32/mul/isa.yaml
  [pico32m]  pico32m v0.4  xlen=32  8 schemas  14 instructions  0 operands  0 CSRs
  [pico32]   pico32  v0.4  xlen=32  8 schemas  13 instructions  0 operands  0 CSRs
```

pico32m has fourteen instructions: the thirteen from pico32, and `MUL`. The compiler recognizes
`rd = rs1 * rs2` as a multiply, so you don't need to tag it.

## Use the new instruction

Build QEMU and LLVM for `pico32m` as you did in parts 1 and 3. Use `pico32/mul/isa.yaml` as the ISA,
`pico32m-softmmu` as the QEMU target, and `PICO32M` as the LLVM target. Your existing pico32 builds
don't change.

Now `a * b` compiles to one instruction:

```sh
$ clang --target=riscv32-unknown-elf -march=rv32i -mabi=ilp32 \
        -nostdlib -ffreestanding -O1 -S mul.c -o -
...
	mul	r3, r4, r3           # one instruction, not a library call
```

[`programs/mul.c`](programs/mul.c) in this directory multiplies 6 by 7 and checks the result. Compile
it with `start.c` and `link.ld`, then run it:

```sh
$ qemu-system-pico32m -M pico32m-virt -display none -serial stdio \
      -monitor none -bios none -kernel mul.elf
6 x 7 = OK
$ echo $?
0
```

## Generate C headers

The [intrinsics target](../../../docs/targets/intrinsics/README.md) writes a C function for each
instruction, so programs can use one directly:

```sh
isa-archive generate --isa pico32/mul/isa.yaml -t c -o build/sw
```

```c
// build/sw/pico32m_intrinsics.h - call MUL from C
static inline uint32_t isa_archive_mul(uint32_t rs1, uint32_t rs2) { ... }
```

## Generate a manual

The [docs target](../../../docs/targets/reference-manuals/README.md) writes a reference manual. PDF
output needs the `pdf` extra. If you don't have it, use `-f html`:

```sh
isa-archive generate --isa pico32/mul/isa.yaml -t docs -f pdf -o build/manual
# build/manual/pico32m_reference.pdf
```

## Generate SystemVerilog

To generate hardware, you describe which unit runs each instruction. First, give each instruction an
`exec_type`, such as `exec_type: alu_int`. The files in `instructions/` show the tag for each one.

> **Note:** The `mem_load` and `mem_store` tags also change the assembler's syntax. After this step,
> write `sw r2, 0(r1)` instead of `sw r1, r2, 0`.

Then create `uarch.yaml`. Each block lists the tags that it handles:

```yaml
apiVersion: isa-archive/v1
kind: uArch
metadata: { name: pico32-tiny }
spec:
  isa: pico32
  blocks:
    - { name: IntegerALU,    count: 1, latency: 1, pipelined: true,
        handles: [alu_int, alu_branch, alu_jump] }
    - { name: LoadStoreUnit, count: 1, latency: 2, pipelined: true,
        handles: [mem_load, mem_store] }
```

Generate the modules:

```sh
isa-archive generate --isa pico32/isa.yaml --uarch pico32/uarch.yaml \
    -t verilog -o build/rtl
# pico32_operands.sv, pico32-tiny_IntegerALU.sv, pico32-tiny_LoadStoreUnit.sv,
# pico32-tiny_top.sv
```

Each module implements the instructions that its block handles. The result is a skeleton, not a
finished CPU. The [SystemVerilog guide](../../../docs/targets/verilog/README.md) says what you'd need
to add.

## Where to go next

You now have a simulator, an assembler, a C compiler, headers, a manual, and a hardware skeleton, all
generated from your YAML.

- [`fp/`](fp/README.md) extends pico32 with floating-point registers.
- [`sys/`](sys/README.md) extends it with control registers, traps, and interrupts.
- [`npu-probe`](../../npu-probe/README.md) is an accelerator that doesn't run C.
- The [manifest reference](../../../docs/yaml/README.md) describes every field.
