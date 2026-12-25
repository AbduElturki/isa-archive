# The behavior language

The `behavior:` field says what an instruction does. It uses a small subset of Python syntax. The
simulator, the compiler, the SystemVerilog, and the manual are all generated from it.

```mermaid
flowchart LR
    B["behavior: text<br/><i>rd = rs1 + rs2</i>"] --> IR["parse to width-checked IR"]
    IR --> Q["QEMU C / TCG helper"]
    IR --> L["LLVM ISel pattern"]
    IR --> S["SystemVerilog datapath"]
    IR --> D["reference manual"]
```

## Names

| Name | Refers to |
|---|---|
| A schema field, such as `rd`, `rs1`, or `imm` | A register if the field's role is `register`, or a value if it is `immediate` |
| `pc` | The program counter. If you assign it, the instruction is a branch or a jump. |
| `csr.<name>` and `csr.<name>.<field>` | A control register declared in `state.csrs`. You can read it and write it. |
| Any new name | A temporary. Its width comes from the value that you assign. |

## Operators

| Category | Operators |
|---|---|
| Arithmetic | `+  -  *  /  %` |
| Bitwise | `&  \|  ^  ~  <<  >>` |
| Comparison | `==  !=  <  <=  >  >=` |
| Boolean, in conditions | `and  or` |

Shifts and comparisons are unsigned unless you say otherwise:

- `>>` fills with zeros. To keep the sign, mark the value as signed: `rd = signed(rs1) >> rs2[0:5]`.
- `<`, `<=`, `>`, and `>=` compare unsigned values. For a signed comparison, wrap both sides:
  `if signed(rs1) < signed(rs2): ...`.

## Built-ins

| Built-in | Meaning |
|---|---|
| `sext(x, n)` | Sign-extends the low `n` bits of `x` to the width of the destination |
| `zext(x)` | Zero-extends `x` to the width of the destination |
| `signed(x)` | Treats `x` as signed in a shift or a comparison |
| `mem8[a]`, `mem16[a]`, `mem32[a]`, `mem64[a]` | Reads memory on the right of `=`, and writes memory on the left |
| `range(n)` | Sets how many times a `for` loop runs |
| `SomeOperand(a, b)` | Builds an [Operand](types.md) value |

## Memory

```yaml
behavior: "rd = mem32[rs1 + imm]"            # load a word
behavior: "rd = sext(mem8[rs1 + imm], 8)"    # sign-extending byte load
behavior: "mem16[rs1 + imm] = rs2[0:16]"     # halfword store
```

An address can be a register, a register plus an immediate, or a register plus a register. The value
that you store must match the access width. You can't store a 32-bit value into `mem16[...]`.

## Bit slices and concatenation

```yaml
behavior: "rd = rs1[16:32]"               # bits 16..31 (end-exclusive)
behavior: "rd = {rs2[0:16], rs1[0:16]}"   # concatenation, first item = MSBs
```

A slice `x[lo:hi]` includes bit `lo` and excludes bit `hi`.

`{a, b, c}` joins values, with the most significant first. You can include literal bits: `{imm, 0}`
appends a zero. Use this form to reassemble a [split immediate](schemas.md#split-immediates):

```yaml
behavior: |
  if rs1 == rs2:
      pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)
```

## Control flow

```yaml
behavior: |
  if signed(rs1) < signed(rs2):
      rd = 1
  else:
      rd = 0
```

```yaml
behavior: |
  for i in range(4):
      acc = acc + mem8[rs1 + i]
```

The language has `if`, `elif`, `else`, and `for ... in range(...)`. It has no `while`, and you can't
define a function inside a behavior. Any other statement is an error that names the instruction.

## Reusable functions

If several instructions share a calculation, put it in a `BehaviorFunc` manifest:

```yaml
kind: BehaviorFunc
metadata: { name: clamp }
spec:
  args:
    - { name: x,  type: i32 }
    - { name: lo, type: i32 }
    - { name: hi, type: i32 }
  returns: i32
  behavior: |
    if x < lo: x = lo
    if x > hi: x = hi
    return x
```

```yaml
behavior: "rd = clamp(rs1, 0, 15)"     # value used as the whole right-hand side
behavior: "zero_reg(rd)"               # a void function, called as a statement
```

Each argument has a `type`: a scalar such as `i32` or `f32`, a [`ScalarType`](types.md), or an
[`Operand`](types.md). Calls are expanded inline before generation, so they work in every target.

- **Read-only arguments** are the default. If the body assigns to a read-only scalar, the caller's
  value doesn't change.
- **Editable arguments** have `editable: true`. The caller must pass something assignable: a
  register, `reg.attr`, or `vd[i]`. Writes reach the caller.

These rules apply to functions:

- A function with `returns:` has exactly one `return`, as its last statement.
- A call must be the whole right-hand side of an assignment, or a statement on its own.
  `f(a) + 1` is rejected.
- A function can call another function, but it can't call itself, directly or indirectly.
- If you call a function that returns a value and ignore the result, you get a warning.

## Bit widths

Every expression has a known width, and the loader checks each assignment:

```
Width mismatch: 'rd' is 32 bits but 'rs1_wide' evaluates to 64 bits
```

To fix this error, take a slice (`rs1_wide[0:32]`) or extend the narrower side with `sext` or `zext`.

## Common instructions

These lines come from the bundled examples:

```yaml
behavior: "rd = rs1 + rs2"                       # register ALU op
behavior: "rd = rs1 + imm"                       # immediate ALU op
behavior: "rd = zext(imm) << 12"                 # LUI-style upper immediate
behavior: "rd = mem32[rs1 + imm]"                # word load
behavior: "mem32[rs1 + {imm_11_5, imm_4_0}] = rs2"   # store w/ split offset
behavior: |                                      # compare into 0/1 (SLT-style)
  if signed(rs1) < signed(rs2):
      rd = 1
  else:
      rd = 0
behavior: |                                      # conditional branch
  if rs1 != rs2:
      pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)
behavior: |                                      # jump-and-link
  rd = pc + 4
  pc = pc + sext({imm_20, imm_19_12, imm_11, imm_10_1, 0}, 21)
behavior: "vd = vs1 + vs2"                       # 128-bit add (npu-probe VADD)
behavior: |                                      # struct operand
  v = Vec2(rs1, rs2)
  rd = v.lo + v.hi
```

## CSRs and traps

Read and write the control registers in [`state.csrs`](isa.md#statecsrs) through `csr`. If you write
one field, the other bits keep their values:

```yaml
behavior: "rd = csr.mcause"              # read a whole CSR
behavior: "csr.mtvec = rs1"              # write a whole CSR
behavior: "rd = zext(csr.mstatus.mie)"   # read one field (zext to the dest width)
behavior: "csr.mstatus.mie = 0"          # write one field (the rest is preserved)
```

Two statements enter a trap and return from it. The ISA's [`trap:` block](isa.md#trap) names the CSRs
that they use:

```yaml
behavior: "trap(ecall_m)"     # save pc→epc, set cause, jump to the trap vector
behavior: "trap_return()"     # restore pc from epc (an mret)
```

The argument of `trap()` is an integer or a name from `trap.causes`.

Only the QEMU target implements CSR access and traps. The LLVM backend doesn't select these
instructions, so C code reaches them through inline assembly. The SystemVerilog output contains a
placeholder comment instead. For a working example, see
[`pico32-part4/sys`](../../examples/tutorial/pico32-part4/sys/README.md).

## What the compiler recognizes

The LLVM generator matches common behavior shapes to build instruction selection. If it doesn't
recognize a behavior, the instruction still runs in the simulator, and `COMPILER_COVERAGE.md` lists
it as custom-lowered with the reason. See
[roles and coverage](../targets/compiler/roles-and-coverage.md).

## Limitations

See [what the behavior language can't express](../limitations.md#behavior-language).
