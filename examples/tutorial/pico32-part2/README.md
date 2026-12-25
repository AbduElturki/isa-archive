# Part 2: Branches, loads, and jumps

In this part, you add nine instructions and write programs with loops. You also split the project into
several files, as larger ISAs do.

This directory has the finished files. The text shows the parts that are new, so copy the remaining
schemas and instructions from here.

## What you'll add

| Instructions | Purpose |
|---|---|
| `SUB`, `OR` | More arithmetic |
| `LW` | Reads memory |
| `BEQ`, `BNE`, `BLT`, `BLTU` | Decisions and loops |
| `JAL`, `JALR` | Jumps and function calls |

The C compiler in part 3 needs instructions of these kinds.

## Name the numbers

Numbers such as `opcode: 0x33` are hard to read. Create `constants.yaml` and give them names with
[Constant and Enum](../../../docs/yaml/types.md) manifests:

```yaml
apiVersion: isa-archive/v1
kind: Constant
metadata: { name: BRANCH, description: conditional branch opcode }
spec: { value: 0x63, width: 7 }
---
apiVersion: isa-archive/v1
kind: Enum
metadata: { name: F3_BRANCH, description: branch condition selector }
spec:
  width: 3
  values: { BEQ: 0, BNE: 1, BLT: 4, BLTU: 6 }
```

Then rename `layouts.yaml` to `schemas.yaml`, and split the instructions into a directory:

```
pico32/
  isa.yaml
  schemas.yaml          # was layouts.yaml
  constants.yaml
  instructions/
    alu.yaml            # ADD SUB OR ADDI LUI
    memory.yaml         # LW SW
    control.yaml        # BEQ BNE BLT BLTU JAL JALR
```

List the files in `isa.yaml`, and change `version` to `"0.2"`:

```yaml
  includes:
    - "schemas.yaml"
    - "constants.yaml"
    - "instructions/*.yaml"
```

An instruction can now say `opcode: BRANCH` and `funct3: F3_BRANCH.BEQ`.

## Add the branch layout

A branch holds a 13-bit offset. Bit 0 is always zero, so the instruction doesn't store it. The other
bits are split across four fields:

```yaml
apiVersion: isa-archive/v1
kind: Schema
metadata:
  name: BType
spec:
  length: 32
  fields:
    - { name: opcode,   start: 0,  width: 7, role: opcode }
    - { name: imm_11,   start: 7,  width: 1, role: immediate }
    - { name: imm_4_1,  start: 8,  width: 4, role: immediate }
    - { name: funct3,   start: 12, width: 3, role: constant, type: enum.F3_BRANCH }
    - { name: rs1,      start: 15, width: 5, role: register, type: gpr }
    - { name: rs2,      start: 20, width: 5, role: register, type: gpr }
    - { name: imm_10_5, start: 25, width: 6, role: immediate }
    - { name: imm_12,   start: 31, width: 1, role: immediate }
```

The behavior joins the four pieces, and the final `0` supplies bit 0:

```yaml
apiVersion: isa-archive/v1
kind: Instruction
metadata:
  name: BEQ
  description: Branch if equal
spec:
  schema: BType
  opcode: BRANCH
  funct3: F3_BRANCH.BEQ
  behavior: |
    if rs1 == rs2:
        pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)
  description: "if rs1 == rs2: pc ← pc + sext(offset)"
```

Because this behavior assigns `pc`, the instruction is a branch. `BNE` is the same with `!=`.

Comparisons are unsigned unless you use `signed()`. This is the difference between `BLT` and `BLTU`:

```yaml
# BLT: signed comparison must say so
behavior: |
  if signed(rs1) < signed(rs2):
      pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)

# BLTU: comparisons are unsigned by default
behavior: |
  if rs1 < rs2:
      pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)
```

## Add the jumps

`JAL` saves the return address and jumps by an offset. `JALR` jumps to an address in a register:

```yaml
# JAL (JType)
behavior: |
  rd = pc + 4
  pc = pc + sext({imm_20, imm_19_12, imm_11, imm_10_1, 0}, 21)

# JALR (ITypeJalr)
behavior: |
  rd = pc + 4
  pc = rs1 + imm
```

To call a function, write `jal r1, target`. To return from it, write `jalr r0, r1, 0`.

## Rebuild

Validate the ISA, then rebuild the simulator and the assembler. The QEMU build takes about ten seconds
this time:

```sh
$ isa-archive parse pico32/isa.yaml
  [pico32]  pico32 v0.2  xlen=32  8 schemas  13 instructions  0 operands  0 CSRs
$ isa-archive generate --isa pico32/isa.yaml -t qemu -o build/qemu-gen
$ bash build/qemu-gen/patch_qemu.sh qemu-src
$ ninja -C qemu-build        # ~10 s
$ isa-archive generate --isa pico32/isa.yaml -t asm -o build/asm
```

## Print the alphabet

Save this program as `loop.s`. It prints a character, adds one, and branches back until it passes `Z`:

```asm
.text
    lui   r1, 0x10000       # UART
    addi  r2, r0, 65        # 'A'
    addi  r3, r0, 91        # one past 'Z'

print_loop:
    sw    r1, r2, 0
    addi  r2, r2, 1
    bne   r2, r3, print_loop

    addi  r2, r0, 10        # '\n'
    sw    r1, r2, 0

    lui   r4, 0x100         # power off
    lui   r5, 0x5
    addi  r5, r5, 0x555
    sw    r4, r5, 0
```

Assemble and run it. The assembler calculates the branch offset from the label:

```sh
$ python3 build/asm/pico32_asm.py loop.s -o loop.elf --elf
$ qemu-build/qemu-system-pico32 -M pico32-virt -display none -serial stdio \
      -monitor none -bios none -kernel loop.elf
ABCDEFGHIJKLMNOPQRSTUVWXYZ
$ echo $?
0
```

## Add up an array

Copy [`programs/sum.s`](programs/sum.s) from this directory. It stores the numbers 1 to 5 in memory,
loads them, and adds them up. It then checks the total with `BEQ`, and prints `OK` or `NO`:

```sh
$ python3 build/asm/pico32_asm.py sum.s -o sum.elf --elf
```

```sh
$ qemu-build/qemu-system-pico32 -M pico32-virt -display none -serial stdio \
      -monitor none -bios none -kernel sum.elf
OK
$ echo $?
0
```

If a program misbehaves, add `-d in_asm` to the QEMU command. It shows each instruction as QEMU
decodes it. If one looks wrong, check the bit positions in its schema.

## What this CPU can't do yet

- It runs only assembly, with one source file per program. In part 3, you compile C and link it.

Next: [Part 3, Compile C](../pico32-part3/README.md)
