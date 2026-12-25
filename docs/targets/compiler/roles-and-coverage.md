# Compiler roles and the coverage report

To compile C, LLVM must know which of your instructions adds, which one loads a word, and which one
moves the stack pointer. A role records that: it is a tag, such as `alu_rr.add` or
`frame.sp_adjust`, that ties a job to an instruction.

## How roles are assigned

```mermaid
flowchart TB
    L1["1. Behavior<br/><i>rd = rs1 + rs2 gives alu_rr.add</i>"] --> R["Role to instruction map"]
    L2["2. Schema roles<br/><i>roles: [branch]</i>"] --> R
    L3["3. Instruction roles<br/><i>roles: [const.hi]</i>"] --> R
```

An instruction's roles come from three places, and it gets all of them:

1. **Its behavior.** `rd = rs1 + rs2` gives `alu_rr.add`, `rd = mem32[rs1 + imm]` gives `mem.load32`,
   and `if rs1 == rs2: pc = ...` gives `branch.eq`. Most roles come from here, and you write nothing.
2. **Its schema.** A schema can name a general shape, such as `roles: [branch]`. The behavior still
   decides which branch it is.
3. **Its own tags.** You write these for jobs that the behavior doesn't show.

The third kind covers choices that only you can make. Nothing in `rd = rs1 + imm` says that this
instruction should build large constants, so you say it:

```yaml
# LUI: sets the top half of constants and addresses
compiler: { roles: [const.hi, global.hi] }

# ADDI: sets the low half, and moves the stack pointer
compiler: { roles: [const.lo, global.lo, frame.sp_adjust] }
```

If two instructions claim the same role, the first one gets it and the report lists the conflict. To
fix a conflict, remove one of the tags.

## Roles

| Family | Members | Source |
|---|---|---|
| `alu_rr.*` | `add sub and or xor shl srl sra` | `rd = rs1 OP rs2` |
| `alu_ri.*` | `add and or xor shl srl sra` | `rd = rs1 OP imm` |
| `mem.*` | `load8s load8u load16s load16u load32 store8 store16 store32`, for a 32-bit ISA. The widths follow `xlen`. | `mem*[...]` |
| `branch.*` | `eq ne lt ge ltu geu` | The branch condition |
| `cmp.*` | `lt ltu lti ltui` | A comparison that writes 0 or 1 |
| `control.*` | `jump call call_indirect ret` | The behavior gives `jump` and `call_indirect`. You tag `call` and `ret`. |
| `const.*` | `hi lo load` | You tag them |
| `global.*` | `hi lo` | You tag them. They build the addresses of globals. |
| `frame.sp_adjust` | | You tag your add-immediate instruction |

## How the compiler builds a constant

A value such as `0x12345678` doesn't fit in one 32-bit instruction. The backend chooses a method from
the instructions that you tag:

| You tag | Method | Why |
|---|---|---|
| `const.hi` on `LUI` and `const.lo` on `ADDI` | `hi_lo_add` | `ADDI` sign-extends, so the high part is adjusted to compensate |
| `const.hi` on `LUI` and `const.lo` on `ORI` | `hi_lo_or` | `ORI` zero-extends, so no adjustment is needed |
| `const.load` on an instruction with a full-width immediate | `single_imm` | One instruction is enough |

pico32 uses the first method.

## Read the coverage report

Every `-t llvm` run writes `COMPILER_COVERAGE.md`. This is the report for part 3 of the tutorial:

```markdown
# PICO32 compiler coverage

Profile: `c-baremetal`

- **ALU rr**: add ✓  sub ✓  and ✗  or ✓  xor ✗  shl ✗  srl ✗  sra ✗
- **ALU ri**: add ✓  and ✗  or ✗  xor ✗  shl ✗  srl ✗  sra ✗
- **Const**: hi ✓  lo ✓  load ✗
- **Memory**: load8s ✗  load8u ✗  load16s ✗  load16u ✗  load32 ✓  store8 ✗  store16 ✗  store32 ✓
- **Branch**: eq ✓  ne ✓  lt ✓  ge ✗  ltu ✓  geu ✗
- **Compare**: lt ✗  ltu ✗  lti ✗  ltui ✗
- **Control**: jump ✓  call ✓  call_indirect ✓  ret ✓
- **Frame**: sp_adjust ✓
- **Global**: hi ✓  lo ✓
- **Const strategy**: `hi_lo_add`

## Custom-lowered instructions (no selectable pattern)
- `LUI`: complex expression

**STATUS: COMPILER-COMPLETE ✓** (profile `c-baremetal`)
```

- **The check marks** show which roles your ISA fills. A missing role isn't always a problem. pico32
  has no AND instruction, so C code that uses `&` doesn't compile, but other code does.
- **The status** depends only on what the [profile](README.md#target-profiles) requires. If something
  is missing, the status line names it. A name such as `alias:sp` means that a register alias is
  missing.
- **Custom-lowered instructions** have behaviors that don't fit one selection pattern. They still run
  in the simulator. The backend has its own code for some of them, such as `LUI` here. You can reach
  the others through [intrinsics](../intrinsics/README.md).

## Fail the build when a role is missing

```sh
isa-archive generate --isa my-isa/isa.yaml -t llvm -o build/llvm --strict
```

With `--strict`, an incomplete backend is an error:

```
Error: MY_ISA: profile 'c-baremetal' is missing ['branch.ne', 'alias:sp'].
Tag instructions with compiler.roles, declare the missing register aliases,
or set spec.compiler.profile to match the target...
```

Add this command to your CI after your ISA first reaches `COMPILER-COMPLETE`. An edit that removes a
required role then fails the build.

## Limitations

See [the limits of role inference](../../limitations.md#compiler-roles-and-coverage).
