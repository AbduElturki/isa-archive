# Part 1: Hello, pico32

In this part, you describe a CPU with four instructions, build a simulator for it, and run a program
that prints a character.

This directory has the finished files. If something doesn't work, compare yours with them.

## Create the project

```sh
$ isa-archive init pico32 --xlen 32 --output-dir .
Created pico32/ with 3 files.

  isa.yaml          - ISA root (xlen=32, 32 GPRs)
  layouts.yaml      - RType instruction schema
  instructions.yaml - ADD instruction
```

Open the three files. `isa.yaml` describes the CPU, `layouts.yaml` has one bit layout, and
`instructions.yaml` has one instruction. Every manifest has the same four keys: `apiVersion`, `kind`,
`metadata`, and `spec`.

In `isa.yaml`, change `version` to `"0.1"`. Then name the registers `r0` to `r31`, and remove the
aliases. You'll add aliases back in part 3:

```yaml
  state:
    registers:
      - name: gpr
        width: 32
        count: 32
        zero_register: 0      # r0 always reads as zero
        canonical_prefix: r   # registers are named r0..r31
```

## Describe the machine

A CPU needs memory and a way to print. Add a `machine:` block to `spec:`:

```yaml
  machine:
    ram_base: 0x80000000      # RAM starts here…
    ram_size: 0x08000000      # …128 MiB of it
    reset_vector: 0x80000000  # execution starts at the bottom of RAM
    qemu:
      devices:
        - { name: uart,     type: ns16550,     base: 0x10000000, irq: 10 }
        - { name: poweroff, type: sifive_test, base: 0x00100000 }
```

This block becomes a QEMU board with two devices:

- `uart` prints. Store a byte at `0x10000000`, and it appears in your terminal.
- `poweroff` exits. Store `0x5555` at `0x00100000`, and QEMU stops with status 0.

## Add three instructions

To print a character, the program must build the UART's address, put the character in a register, and
store it. The address `0x10000000` is too large for an immediate field, so you need three
instructions: `LUI`, `ADDI`, and `SW`.

First, add their layouts to `layouts.yaml`. Keep the `RType` that is already there:

```yaml
---
apiVersion: isa-archive/v1
kind: Schema
metadata:
  name: ITypeALU
  description: "Register-immediate: rd ← rs1 op sext(imm12)"
spec:
  length: 32
  fields:
    - { name: opcode, start: 0,  width: 7,  role: opcode }
    - { name: rd,     start: 7,  width: 5,  role: register, type: gpr }
    - { name: funct3, start: 12, width: 3,  role: constant }
    - { name: rs1,    start: 15, width: 5,  role: register, type: gpr }
    - { name: imm,    start: 20, width: 12, role: immediate, type: signed }

---
apiVersion: isa-archive/v1
kind: Schema
metadata:
  name: UType
  description: "Upper immediate: 20 bits destined for the top of a register"
spec:
  length: 32
  fields:
    - { name: opcode, start: 0,  width: 7,  role: opcode }
    - { name: rd,     start: 7,  width: 5,  role: register, type: gpr }
    - { name: imm,    start: 12, width: 20, role: immediate }

---
apiVersion: isa-archive/v1
kind: Schema
metadata:
  name: SType
  description: "Store: the 12-bit offset is split across two fields"
spec:
  length: 32
  fields:
    - { name: opcode,   start: 0,  width: 7, role: opcode }
    - { name: imm_4_0,  start: 7,  width: 5, role: immediate }
    - { name: funct3,   start: 12, width: 3, role: constant }
    - { name: rs1,      start: 15, width: 5, role: register, type: gpr }
    - { name: rs2,      start: 20, width: 5, role: register, type: gpr }
    - { name: imm_11_5, start: 25, width: 7, role: immediate }
```

Each field has a position and a role. `start` is its lowest bit. An `opcode` or `constant` field has a
fixed value for each instruction, a `register` field selects a register, and an `immediate` field
holds a number.

In `SType`, the store offset is split in two so that the register fields stay in the same place in
every layout. The names `imm_4_0` and `imm_11_5` say which bits each piece holds. See
[split immediates](../../../docs/yaml/schemas.md#split-immediates).

Next, add the instructions to `instructions.yaml`:

```yaml
---
apiVersion: isa-archive/v1
kind: Instruction
metadata:
  name: ADDI
  description: Add a sign-extended 12-bit immediate
spec:
  schema: ITypeALU
  opcode: 0x13
  funct3: 0
  behavior: "rd = rs1 + imm"
  description: "rd ← rs1 + sext(imm)"

---
apiVersion: isa-archive/v1
kind: Instruction
metadata:
  name: LUI
  description: "Load upper immediate: set the top 20 bits of a register"
spec:
  schema: UType
  opcode: 0x37
  behavior: "rd = zext(imm) << 12"
  description: "rd ← imm << 12"

---
apiVersion: isa-archive/v1
kind: Instruction
metadata:
  name: SW
  description: Store a 32-bit word
spec:
  schema: SType
  opcode: 0x23
  funct3: 2
  behavior: "mem32[rs1 + {imm_11_5, imm_4_0}] = rs2"
  description: "mem[rs1 + sext(offset)] ← rs2"
```

A behavior uses the names of the fields:

- `rd = rs1 + imm` adds the immediate. The schema types it `signed`, so it is sign-extended.
- `rd = zext(imm) << 12` puts the immediate in the top 20 bits. `lui r1, 0x10000` sets `r1` to
  `0x10000000`, the address of the UART.
- `mem32[rs1 + {imm_11_5, imm_4_0}] = rs2` joins the two pieces of the offset and stores a word.

The [behavior language reference](../../../docs/yaml/behavior.md) has the rest.

## Validate it

```sh
$ isa-archive parse pico32/isa.yaml
Validated pico32/isa.yaml
  [pico32]  pico32 v0.1  xlen=32  4 schemas  4 instructions  0 operands  0 CSRs
```

Now break something and run it again. Misspell a key, such as `widht: 5`, or give two instructions the
same opcode. The error names what you broke. Undo the change before you continue.

## Build the simulator

Generate the QEMU source:

```sh
$ isa-archive generate --isa pico32/isa.yaml -t qemu -o build/qemu-gen
Generated QEMU target (build/qemu-gen)
```

The output includes a decoder, a C function for each instruction, and a board. Add it to QEMU and
build. This takes 10 to 20 minutes the first time:

```sh
git clone --depth=1 --branch v9.2.0 https://github.com/qemu/qemu.git qemu-src
bash build/qemu-gen/patch_qemu.sh qemu-src
mkdir qemu-build && cd qemu-build
../qemu-src/configure --target-list=pico32-softmmu \
    --disable-docs --disable-werror \
    --extra-cflags="-Wno-unused-function -Wno-unused-variable"
ninja -j$(nproc)
cd ..
```

On macOS, replace `$(nproc)` with `$(sysctl -n hw.ncpu)`. You can also run
[`../scripts/01_build_qemu.sh`](../scripts/01_build_qemu.sh), which does the same for the finished
pico32.

When the build finishes, check it:

```sh
$ qemu-build/qemu-system-pico32 --version
QEMU emulator version 9.2.0
```

You now have a QEMU that emulates your CPU.

## Run a program

This program prints `H` and a newline, then powers off. Save it as `hello.s`:

```asm
.text
    lui   r1, 0x10000       # r1 = 0x10000000 (UART base)
    addi  r2, r0, 72        # r2 = 'H'
    sw    r1, r2, 0         # UART ← 'H'
    addi  r2, r0, 10        # r2 = '\n'
    sw    r1, r2, 0         # UART ← '\n'

    lui   r3, 0x100         # r3 = 0x00100000 (sifive_test)
    lui   r4, 0x5           # r4 = 0x5000
    addi  r4, r4, 0x555     # r4 = 0x5555 (the "exit 0" magic value)
    sw    r3, r4, 0         # power off
```

`LUI` sets the top bits of `0x5555`, and `ADDI` adds the rest. In part 3, the C compiler builds large
constants the same way.

Generate the [assembler](../../../docs/targets/assembler/README.md), assemble the program, and run it:

```sh
$ isa-archive generate --isa pico32/isa.yaml -t asm -o build/asm
$ python3 build/asm/pico32_asm.py hello.s -o hello.elf --elf
Written 120 bytes → hello.elf

$ qemu-build/qemu-system-pico32 -M pico32-virt -display none -serial stdio \
      -monitor none -bios none -kernel hello.elf
H
$ echo $?
0
```

The program printed `H` and exited with status 0.

## What this CPU can't do yet

- It has no branches, so a program can't loop or make decisions.
- A program must power off. If it runs past its last instruction, it reaches an illegal instruction
  and the CPU halts.

Next: [Part 2, Branches, loads, and jumps](../pico32-part2/README.md)
