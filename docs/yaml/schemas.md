# Schema

A `Schema` names the bit positions in an instruction format. Many instructions share one schema. In
RISC-V, for example, every register-to-register ALU operation has the same layout with different
fixed values.

```yaml
apiVersion: isa-archive/v1
kind: Schema
metadata:
  name: RType
  description: "Register-register: rd ← rs1 op rs2"
spec:
  length: 32
  compiler: { roles: [alu_rr] }          # optional, see "Compiler roles"
  fields:
    - { name: opcode, start: 0,  width: 7, role: opcode }
    - { name: rd,     start: 7,  width: 5, role: register, type: gpr }
    - { name: funct3, start: 12, width: 3, role: constant, type: enum.F3_ALU }
    - { name: rs1,    start: 15, width: 5, role: register, type: gpr }
    - { name: rs2,    start: 20, width: 5, role: register, type: gpr }
    - { name: funct7, start: 25, width: 7, role: constant, type: enum.F7_ALU }
  constraints:                            # optional decode-time checks
    - { expr: "rd != 0", message: "rd must not be r0" }
```

## `length`

The width of the instruction in bits, up to 512. All schemas in an ISA must have the same length.

## `fields`

Each field has a `name`, a `start`, a `width`, a `role`, and sometimes a `type`. `start` is the
field's lowest bit, and bit 0 is the lowest bit of the instruction. Every schema that an instruction
uses needs an `opcode` field.

| `role` | The bits hold | `type` |
|---|---|---|
| `opcode` | The instruction's `opcode:` value | None |
| `constant` | A fixed value that each instruction sets | Optional: `enum.<Enum>` |
| `reserved` | Zero | None |
| `register` | An index into a register file | Required: the name of the file, such as `gpr` |
| `immediate` | A value | Optional: `signed`, `enum.<Enum>`, or `struct.<Operand>` |

Behaviors refer to a field by its name. You choose the names, and `rd` and `rs1` have no special
meaning.

An immediate with no type is unsigned. If you type it `signed`, it is sign-extended.

## Split immediates

Hardware often scatters the bits of an immediate so that the register fields stay in one place. Name
each piece `imm_<high>_<low>` after the bits of the full value that it holds, or `imm_<bit>` for a
single bit:

```yaml
# A 13-bit branch offset, bit 0 implied zero, scattered across four fields
# (this is pico32's B-type, from the tutorial):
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

In the behavior, join the pieces from the highest bits to the lowest. Here the final `0` supplies
bit 0, which the instruction doesn't store:

```yaml
behavior: |
  if rs1 == rs2:
      pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)
```

The assembler and the LLVM backend also use these names to place the bits.

> **Warning:** Make each piece's `width` match the range in its name. The loader doesn't check this,
> and a mismatch produces wrong encodings.

## `constraints`

A constraint is a condition that the operands must meet:

```yaml
constraints:
  - { expr: "rs1 != rs2", message: "source registers must differ" }
  - "imm % 4 == 0"            # short form: the message is the expression
```

QEMU rejects an instruction that breaks a constraint as illegal and logs your message. The C and Rust
intrinsics check it with an assertion.

## `compiler.roles`

A role on a schema tells the LLVM backend what kind of instruction uses this format, such as `alu_rr`
for register-to-register arithmetic or `branch` for conditional branches. The specific operation
still comes from each behavior. See
[roles and coverage](../targets/compiler/roles-and-coverage.md).

## Limitations

See [the limits on instruction encodings](../limitations.md#instruction-encodings).
