# Concepts

## From manifests to a toolchain

```mermaid
flowchart LR
    Y["YAML manifests<br/><i>ISA · schemas · instructions<br/>operands · enums</i>"] --> V["Validated model"]
    V --> QEMU["qemu<br/><i>a CPU for QEMU</i>"]
    V --> LLVM["llvm<br/><i>a clang backend</i>"]
    V --> ASM["asm<br/><i>an assembler</i>"]
    V --> CR["c and rust<br/><i>intrinsics</i>"]
    V --> CPP["cpp-isa<br/><i>C++ headers</i>"]
    V --> SV["verilog<br/><i>RTL skeletons</i>"]
    V --> DOCS["docs<br/><i>a manual</i>"]
```

ISA-Archive loads your manifests, validates them, and passes the result to a generator. Every
generator reads the same model, so a field position or an opcode has one definition.

## Manifest kinds

An ISA project is a set of YAML documents. Each document has a `kind`.

- An **ISA** is the root. It sets the data width (`xlen`) and the byte order, declares the registers
  and control registers, and lists the other files in `includes:`.
- A **Schema** is a bit layout. It says which bits hold the opcode, a register number, or an
  immediate. Many instructions share one schema.
- An **Instruction** is one operation. It picks a schema, fills in the fixed bits, and says what the
  operation does in `behavior:`.
- A **Constant** and an **Enum** give names to numbers, so you can write `funct3: F3_BRANCH.BEQ`
  instead of `funct3: 0`.
- An **Operand** gives a value named bit fields, like a struct.
- A **uArch** describes hardware that implements the ISA, such as functional units and their
  latencies. One ISA can have several.

Manifests refer to each other by name. An instruction names its schema, and a schema field names a
register file (`type: gpr`) or an enum (`type: enum.F3_ALU`). The
[manifest reference](../yaml/README.md) covers the remaining kinds and every field.

## One behavior for every target

```yaml
behavior: "rd = rs1 + rs2"
```

Each generator turns that line into something different:

- QEMU gets a C helper or a direct JIT operation.
- LLVM gets a selection pattern, `(set GPR:$rd, (add GPR:$rs1, GPR:$rs2))`.
- SystemVerilog gets a datapath assignment.
- The manual shows the line itself.

Several outputs depend on one line, so the language is strict. Every expression has a known bit
width. If the two sides of an assignment don't match, the loader rejects the instruction. See the
[behavior language reference](../yaml/behavior.md).

## What a compiler needs beyond a simulator

A simulator can run any behavior. A C compiler has to know more: which instruction adds, which one
loads a word, which one moves the stack pointer, and which registers hold arguments.

You supply that knowledge in two ways:

- **Compiler roles** are tags such as `alu_rr.add` and `frame.sp_adjust`. ISA-Archive infers most of
  them from behaviors, and you add the rest by hand.
- **A target profile** says what the compiler is for. `c-baremetal` is the default and must compile
  freestanding C. `kernel-only` is for accelerators with no stack. `custom` requires the roles that
  you list.

Every `-t llvm` run writes `COMPILER_COVERAGE.md`, which shows the roles your ISA fills and the ones
it lacks. [Roles and coverage](../targets/compiler/roles-and-coverage.md) explains the report, and
[part 3 of the tutorial](../../examples/tutorial/pico32-part3/README.md) uses it to reach a working
C compiler.
