# Architecture

ISA-Archive loads YAML manifests into a validated model. Generators read the model, translate each
instruction's `behavior:` into a target language, and fill in templates.

```mermaid
flowchart TB
    CLI["cli.py<br/><i>parse · generate · build · init</i>"] --> LOADER

    subgraph FRONT["Front end"]
        LOADER["compiler/loader.py<br/><i>load_isa / load_uarch / load_project</i>"]
        MODELS["models/<br/><i>Pydantic StrictModels per kind</i>"]
        REG["Registry / ISARegistry<br/><i>validated, in-memory</i>"]
        LOADER --> MODELS --> REG
    end

    REG --> TARGETS["generators/targets.py<br/><i>name → generator dispatch</i>"]

    subgraph BACK["Per-target generation"]
        TARGETS --> GEN["generators/*<br/><i>qemu · llvm · sv · software · docs · asm · cpp_isa</i>"]
        GEN --> IR["compiler/behavior.py<br/><i>BehaviorIR</i>"]
        IR --> BK["compiler/backends/*<br/><i>qemu_c · qemu_tcg · verilog · llvm_dag</i>"]
        GEN --> TPL["generators/templates/*<br/><i>Jinja</i>"]
    end

    BK --> OUT["generated artifacts"]
    TPL --> OUT
```

## The layers

| Layer | Location | What it does |
|---|---|---|
| CLI | `cli.py` | Defines `parse`, `generate`, `build`, and `init` |
| Models | `models/` | Defines one Pydantic model per manifest kind. `scalar_types.py` holds the table of element types. |
| Loader | `compiler/loader.py` | Reads YAML, resolves `includes:` and `extends:`, builds the `Registry`, and validates each ISA |
| Behavior IR | `compiler/behavior.py` | Parses a `behavior:` string and records its variables, widths, and side effects |
| Backends | `compiler/backends/` | Translate a `BehaviorIR`: `qemu_c`, `qemu_tcg`, `verilog`, and `llvm_dag` |
| Generators | `generators/` | Build the data for each target and render its templates. `targets.py` maps target names to generators. |
| Templates | `generators/templates/` | Hold the Jinja templates, in one directory per target |

## One behavior for every backend

An instruction's semantics are in its `behavior:` string and nowhere else. From `rd = rs1 + rs2`,
the backends produce a TCG operation, a C helper, an LLVM pattern, and SystemVerilog. The field
positions in the `Schema` work the same way: the decoder, assembler, and encoder all read them.

We chose this because handwritten copies of an instruction stop agreeing over time. The cost is that
each new behavior construct needs a translation, or an explicit refusal, in every backend.

## An example: `ADD`

```yaml
kind: Instruction
metadata: { name: ADD }
spec: { schema: RType, opcode: OP, funct3: F3_ALU.ADD_SUB, funct7: F7_ALU.BASE,
        behavior: "rd = rs1 + rs2" }
```

1. The loader looks up `OP`, `F3_ALU.ADD_SUB`, and `F7_ALU.BASE`. It checks that no other instruction
   has the same fixed bits, and that every name in the behavior is a field, a register, or a
   temporary.
2. `build_reg_maps` in `compiler/utils.py` maps `rd`, `rs1`, and `rs2` to the `gpr` file and its width.
   `BehaviorIR` parses the behavior and records that it writes `rd`.
3. Each backend translates it. For example, `llvm_dag` returns
   `(set GPR:$rd, (add GPR:$rs1, GPR:$rs2))`.
4. The generators render the results into files.

[The behavior IR](behavior-ir.md) describes steps 2 and 3 in detail.

## What runs when: the `generate` call chain

This is what happens when you run `isa-archive generate -i isa.yaml -t <target> -o out/`:

```mermaid
flowchart TB
    A["<b>cli.py</b> · generate()"] --> B["<b>loader.py</b> · load_isa()<br/><i>load_manifest (kind→model) · ISARegistry · resolve extends/includes</i>"]
    B --> V["<b>loader.py</b> · ISARegistry.validate()<br/><i>per instruction: BehaviorIR(…) + validate_ir(ir)<br/>+ decoder-collision / field / enum / CSR checks</i>"]
    V --> D["<b>targets.py</b> · run_target(name)<br/><i>_TARGETS[name] lambda (+ components= for a sub-target)</i>"]
    D --> G["a generator entry<br/><i>qemu/core._write_isa_files · cpp_isa.generate_cpp_isa · llvm/core.generate_llvm · …</i>"]
    G --> C["build the template ctx<br/><i>consult the registry; lower behaviors via compiler/backends/*</i>"]
    C --> R["<b>base.py</b> · make_renderer → render(template, dest)"]
    R --> W["<b>base.py</b> · write_generated → normalize_generated"]
    W --> F["file on disk"]
```

1. `generate()` in `cli.py` creates a `Registry` and calls `load_isa` for each `-i` and `load_uarch`
   for each `-u`. It then keeps only the ISAs that you named, without their `extends:` bases.
2. `load_isa()` in `loader.py` reads the YAML, turns each document into a model with `load_manifest`,
   and resolves `extends:` and `includes:`.
3. `ISARegistry.validate()` checks fields, encodings, enums, and CSRs. It builds each instruction's
   `BehaviorIR`, keeps it for the generators, and runs `validate_ir` on it. Every `BehaviorIR` rule
   that applies to all targets is checked here.
4. `run_target()` in `targets.py` finds the target in `_TARGETS` and calls its generator. For a
   sub-target such as `qemu-isa`, the entry restricts what the generator writes.
5. The generator checks the limits of its own target, such as `_validate_for_qemu` for QEMU. It then
   translates the behaviors and renders the templates.
6. `write_generated()` in `generators/base.py` cleans up whitespace, writes the file, and runs
   `clang-format` if you asked for it.

`build` calls `load_project`, then runs steps 4 to 6 for each entry in the
[Project](../yaml/project.md) manifest. `parse` stops after step 3.

## When a backend can't express something

Some constructs have no equivalent in some targets. Each target reports what it can't do:

| Target | What happens |
|---|---|
| QEMU | A complex behavior uses a C helper instead of inline TCG. An unsupported one stops generation with an error. |
| LLVM | An instruction with no pattern is listed as custom-lowered in `COMPILER_COVERAGE.md`. An instruction whose register file has no register class is left out with a warning. |
| SystemVerilog | An instruction that uses CSRs, traps, vector elements, or attributes gets a placeholder comment. |
