# Constant, Enum, Operand, and ScalarType

These kinds give names to numbers and structure to values.

## Constant

A `Constant` names a number:

```yaml
apiVersion: isa-archive/v1
kind: Constant
metadata: { name: STORE, description: memory store opcode }
spec: { value: 0x23, width: 7 }
```

Use the name wherever a fixed value goes, such as `opcode: STORE`.

## Enum

An `Enum` names the values of a field:

```yaml
apiVersion: isa-archive/v1
kind: Enum
metadata: { name: F3_BRANCH, description: branch condition selector }
spec:
  width: 3
  values: { BEQ: 0, BNE: 1, BLT: 4, BLTU: 6 }
```

You can refer to it in two places:

- On a schema field, `type: enum.F3_BRANCH` says which values the field takes.
- In an instruction, `funct3: F3_BRANCH.BEQ` sets the field.

## Operand

An `Operand` gives a value named bit fields, like a struct. Operands can contain other operands.

```yaml
apiVersion: isa-archive/v1
kind: Operand
metadata:
  name: Vec2
  description: Pair of 16-bit lanes packed into a 32-bit register
spec:
  width: 32
  fields:
    - { name: lo, start: 0,  width: 16 }
    - { name: hi, start: 16, width: 16 }
  constraints:
    - { expr: "lo != hi", message: "Vec2 lanes must be distinct" }
```

You can use an operand in three places:

- **In a behavior**, build it and read its fields:

   ```yaml
   behavior: |
     v = Vec2(rs1, rs2)
     rd = v.lo + v.hi
   ```

- **In an immediate field**, set the field's type to `struct.Vec2`.
- **In a register file**, set `type: Vec2`. Behaviors can read the fields, and the compiler treats
  the registers as plain bits.

The [C and Rust headers](../targets/intrinsics/README.md) define a matching struct for each operand.

## ScalarType

The built-in element types are the integers `i8` to `i128` and the floats `f16`, `bf16`, `f32`,
`f64`, and `f128`. A `ScalarType` adds another, such as an 8-bit float:

```yaml
apiVersion: isa-archive/v1
kind: ScalarType
metadata: { name: fp8_e4m3, description: "8-bit float, E4M3" }
spec:
  width: 8
  arith_class: ieee_float    # "int" (default) or "ieee_float"

  llvm_mvt: f8E4M3           # LLVM value type. OMIT → files using this type are
                            #   simulator-only (not an LLVM register class).
  c_type: fp8_e4m3_t         # QEMU/C type (used in the u2f/f2u float helpers).
  c_include: "<fp8.h>"       # header for c_type; only needed if it isn't a C built-in.
  cpp_type: fp8_e4m3_t       # cpp-isa C++ type   (defaults to c_type)
  cpp_include: "<fp8.h>"     # header for cpp_type (defaults to c_include)
```

```yaml
# then, in state.registers:
- { name: qreg, width: 8, count: 16, type: fp8_e4m3 }
```

Each target needs its own name for the type, and every name is optional:

| Field | Used by | If you leave it out |
|---|---|---|
| `llvm_mvt` | LLVM | Register files with this type run only in the simulator |
| `c_type` | QEMU | The type can be loaded, stored, and copied, but not used in arithmetic |
| `c_include` | QEMU | No header is included. Set it if `c_type` isn't a built-in C type. |
| `cpp_type` | `cpp-isa` | `c_type` is used |
| `cpp_include` | `cpp-isa` | `c_include` is used |

Write a header with its delimiters, as in `"<fp8.h>"`. A bare name such as `fp8.h` becomes `<fp8.h>`.
You supply the header itself.

`arith_class` is `int` or `ieee_float`. Other number systems, such as fixed-point and posit, aren't
supported. [`npu-probe`](../../examples/npu-probe/README.md) declares an 8-bit float and uses it for
two register files.

## Example

This file declares a constant, an enum, a schema that uses the enum, and an instruction that uses all
three:

```yaml
apiVersion: isa-archive/v1
kind: Constant
metadata: { name: VOP }
spec: { value: 0x0B, width: 7 }
---
apiVersion: isa-archive/v1
kind: Enum
metadata: { name: VFUNC }
spec: { width: 3, values: { PACK: 0, SWAP: 1 } }
---
apiVersion: isa-archive/v1
kind: Schema
metadata: { name: VType }
spec:
  length: 32
  fields:
    - { name: opcode, start: 0,  width: 7, role: opcode }
    - { name: rd,     start: 7,  width: 5, role: register, type: gpr }
    - { name: vfunc,  start: 12, width: 3, role: constant, type: enum.VFUNC }
    - { name: rs1,    start: 15, width: 5, role: register, type: gpr }
    - { name: rs2,    start: 20, width: 5, role: register, type: gpr }
    - { name: pad,    start: 25, width: 7, role: reserved }
---
apiVersion: isa-archive/v1
kind: Instruction
metadata: { name: VPACK, description: pack two halfwords }
spec:
  schema: VType
  opcode: VOP
  vfunc: VFUNC.PACK
  behavior: "rd = {rs2[0:16], rs1[0:16]}"
  description: "rd ← {rs2[15:0], rs1[15:0]}"
```
