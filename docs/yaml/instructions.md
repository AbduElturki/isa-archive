# Instruction

An `Instruction` manifest describes one operation:

```yaml
apiVersion: isa-archive/v1
kind: Instruction
metadata:
  name: BEQ
  description: Branch if equal          # shows in the generated manual
spec:
  schema: BType                         # which bit layout
  opcode: BRANCH                        # int literal, or a Constant name
  funct3: F3_BRANCH.BEQ                 # fills the schema's constant fields
  behavior: |
    if rs1 == rs2:
        pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)
  description: "if rs1 == rs2: pc ← pc + sext(offset)"
  exec_type: alu_branch                 # optional: routes to uArch blocks
  constraints: []                       # optional decode-time checks
  compiler: { roles: [...] }            # optional role tags
```

| Field | Required | Meaning |
|---|---|---|
| `schema` | Yes | The [Schema](schemas.md) that lays out the bits |
| `opcode` | Yes | An integer, or the name of a `Constant` |
| `behavior` | Yes | What the instruction does, in the [behavior language](behavior.md) |
| Any `constant` field of the schema | Yes | The fixed value of that field |
| `description` | No | The semantics, in your own words |
| `exec_type` | No | A tag that assigns the instruction to a hardware block |
| `constraints` | No | Checks on the operands, as in a [schema](schemas.md#constraints) |
| `compiler.roles` | No | Tags for the LLVM backend |

The smallest instruction needs a schema, an opcode, a behavior, and a value for each constant field:

```yaml
spec:
  schema: RType
  opcode: 0x33
  funct3: 0          # every constant field of the schema needs a value
  funct7: 0
  behavior: "rd = rs1 + rs2"
```

## Constant fields

If a key in `spec:` isn't in the table above, it sets a field of the schema. `funct3: 0` sets the
`funct3` field. The value can be:

- an integer, such as `funct3: 2`
- the name of a `Constant`, such as `opcode: STORE`
- an `Enum` member, such as `funct3: F3_BRANCH.BEQ`

You must set every field whose role is `constant`. If two instructions have the same fixed bits, a
decoder couldn't tell them apart, so the loader rejects them.

## `exec_type`

This tag connects an instruction to a [uArch](uarch.md) block. A block with `handles: [alu_int]`
implements every instruction tagged `alu_int`. You choose the names, with one exception. In the
[standalone assembler](../targets/assembler/README.md#operands), a tag that contains `mem_load` or
`mem_store` changes the instruction's operands to the `offset(base)` form.

## `compiler.roles`

Roles tell the LLVM backend what an instruction is for. ISA-Archive infers most of them from the
behavior. You tag the ones that are a matter of convention, such as which instructions build
constants and move the stack pointer:

```yaml
# on LUI
compiler: { roles: [const.hi, global.hi] }
# on ADDI
compiler: { roles: [const.lo, global.lo, frame.sp_adjust] }
```

See [roles and coverage](../targets/compiler/roles-and-coverage.md) for the full list.

## `description`

`metadata.description` is a one-line summary. `spec.description` states the semantics. The
generated QEMU code uses it in comments. The generated manual shows the behavior instead.

## Limitations

See [the limits on instruction encodings](../limitations.md#instruction-encodings).
