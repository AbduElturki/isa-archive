# The behavior IR

This page explains how a `behavior:` string becomes code. `BehaviorIR`, in `compiler/behavior.py`,
parses and analyzes the string. The backends then walk the result.

To learn the language itself, read [The behavior language](../yaml/behavior.md). To add to it, follow
[Add a behavior DSL construct](extending.md#add-a-behavior-dsl-construct).

```mermaid
flowchart LR
    S["behavior: string<br/><i>rd = rs1 + rs2</i>"] --> P["ast.parse<br/><i>Python AST</i>"]
    P --> A["_analyze + get_width<br/><i>vars · widths · flags</i>"]
    A --> IR["BehaviorIR<br/><i>one per instruction</i>"]
    IR --> T["_BackendBase.visit_*<br/><i>shared nodes</i>"]
    IR --> TC["backend.visit_*<br/><i>stateful nodes, per target</i>"]
    T --> O["target output<br/><i>C/TCG · SystemVerilog · LLVM DAG</i>"]
    TC --> O
```

## Parsing

The language is a subset of Python, so there is no custom parser. `BehaviorIR` does the following:

1. Calls Python's `ast.parse`.
2. Replaces each call to a [`BehaviorFunc`](../yaml/behavior.md#reusable-functions) with the body of
   the function.
3. Rewrites `x += v` as `x = x + v`, so backends handle only one kind of assignment.
4. Analyzes the tree.

These statements have a meaning:

| Statement | Example |
|---|---|
| Assignment | `rd = rs1 + rs2` |
| Augmented assignment | `rd += imm` |
| `if`, `elif`, `else` | `if rs1 != rs2: pc = pc + imm` |
| `for` over a range | `for i in range(4): vd[i] = vs1[i] + vs2[i]` |
| Trap call | `trap(cause)`, `trap_return()` |

Some Python syntax has a different meaning here. `{a, b}` is a set in Python and joins bits in a
behavior. `x[lo:hi]` is a bit slice.

## Analysis

`_analyze()` walks the tree twice. The first pass finds names that aren't variables: `csr`, trap
causes, and register attributes. The second pass collects the variables. Generators and backends read
these results:

| Member | Meaning |
|---|---|
| `used_vars`, `read_vars`, `write_vars` | All names, and the ones that are read or written. `vd[i] = ...` counts as a write to `vd`. |
| `temporaries` | `{name: (width, type)}` for each name that the behavior introduces. `type` is an Operand name if the value is an operand. |
| `modifies_pc` | The behavior assigns `pc` or calls a trap function |
| `is_unconditional_jump` | It does so outside any `if` |
| `reads_csr`, `writes_csr`, `csrs_used` | Whether it uses CSRs, and which ones |
| `uses_trap`, `trap_causes_used` | Whether it calls a trap function, and with which named causes |
| `attr_regs`, `unknown_reg_attrs` | Registers used as `reg.attr`, and attributes that don't exist. The loader rejects the second group. |
| `uses_shaped_elem` | It indexes a vector or tile element |

Two properties tell a backend that it may not support the behavior:

- `uses_sys` is true if the behavior uses a CSR, a trap function, or a register attribute. The TCG
  backend then uses a C helper, and the LLVM backend returns `custom`.
- `uses_structured` is true in the same cases, and also for vector and tile elements. The Verilog
  backend then emits a placeholder comment.

## Bit widths

`get_width(node)` returns the width of an expression:

| Node | Width |
|---|---|
| Integer literal | The number of bits it needs, and at least 1 |
| Name | The width of the field, register, temporary, or memory access |
| `a + b` and other binary operators | The wider of the two sides |
| `x[lo:hi]` | `hi - lo` |
| `{a, b}` | The sum of the parts |
| Comparison, `and`, `or` | 1 |
| `signed(x)` | The width of `x` |
| `sext(...)`, `zext(...)` | The width of the assignment's target |
| `csr.X`, `csr.X.field`, `reg.attr`, `tmp.field` | The declared width |

Extensions depend on their context. When a backend translates an assignment, it sets `_cast_width` to
the width of the target. `rd = sext(mem32[a], 32)` therefore extends to the width of `rd`.

## Recognizing names

A name, a subscript, or an attribute can mean several things. These checks decide which one, and the
loader and backends share them:

| Construct | Recognized by | AST shape |
|---|---|---|
| `csr.X`, `csr.X.field` | `csr_ref(node)` | `Attribute` with the base name `csr` |
| `vd[i]`, `vd[i][j]` | `reg_element_access(node)` | `Subscript` without a slice, on a register whose file has a shape |
| `reg.attr` | `reg_attr_access(node)` | `Attribute` on a register whose file declares `attr` |
| `trap(cause)`, `trap_return()` | `TRAP_BUILTINS` | `Call` |
| `{a, b}` | Node type | `Set` |
| `x[lo:hi]` | Node type | `Subscript` with a `Slice` |
| `mem32[addr]` | `MEM_KEYWORDS` | `Subscript` on a memory name |

## Building a `BehaviorIR`

Generators don't construct a `BehaviorIR`. They call `ISARegistry.behavior_ir(instr)`, which builds
each one once and returns the same object to every generator. Treat it as read-only.

`behavior_ir()` collects the constructor's arguments:

| Argument | Source | Contents |
|---|---|---|
| `register_map`, `var_widths` | `build_reg_maps(schema, isa_reg)` | The register file of each field, and the width of each name |
| `csrs` | `csr_map(isa_reg)` | CSRs by name |
| `regfile_shapes` | `build_regfile_shapes(isa_reg)` | The element type and dimensions of shaped files |
| `regfile_attrs` | `build_regfile_attrs(isa_reg)` | The attributes of each file and their widths |
| `operands`, `behavior_funcs` | The registry | Declared Operands and BehaviorFuncs |

The builder functions are in `compiler/utils.py`. The
[call chain](architecture.md#what-runs-when-the-generate-call-chain) shows when they run.

## Translating to text

`qemu_c` and `verilog` extend `_BackendBase`, which is an `ast.NodeVisitor`. `visit(node)` calls the
method named after the node's type:

- The base class handles operators, comparisons, constants, `if`, and `for`, which look alike in C
  and SystemVerilog.
- Each backend handles names, subscripts, calls, assignments, and bit concatenation, because state is
  stored differently in each target.
- A node with no method raises an error.

For example, `qemu_c` translates two pico32 behaviors like this:

| Behavior | C |
|---|---|
| `rd = rs1 + rs2` | `env->gpr[rd] = (rs1_val + rs2_val);` |
| `mem32[rs1 + {imm_11_5, imm_4_0}] = rs2` | `cpu_stl_data_ra(env, (rs1_val + (imm_4_0 \| (imm_11_5 << 5))), rs2_val, GETPC());` |

In the first one, the base class writes the addition and `qemu_c` writes the assignment.

## Classifying for LLVM

`llvm_dag` doesn't translate every statement. It decides what kind of instruction the behavior
describes, such as an ALU operation, a load, or a branch with a condition. It returns a matching
selection pattern, or `custom` if there isn't one.
