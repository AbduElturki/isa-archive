# CLI reference

| Command | What it does |
|---|---|
| [`init`](#init) | Creates a new ISA project with one working instruction |
| [`parse`](#parse) | Validates manifests and writes nothing |
| [`generate`](#generate) | Generates one target, or the default set |
| [`build`](#build) | Generates everything that a Project manifest lists |

`parse`, `generate`, and `build` accept `-v` for debug logging and `-q` to hide informational output.
With `-v`, an error also prints its traceback.

## `init`

```sh
isa-archive init NAME [--xlen N] [--output-dir DIR]
```

This command creates `DIR/NAME/` with a valid ISA:

```
$ isa-archive init my-isa --xlen 32 --output-dir .
Created my-isa/ with 3 files.

  isa.yaml          - ISA root (xlen=32, 32 GPRs)
  layouts.yaml      - RType instruction schema
  instructions.yaml - ADD instruction

Try it:
  isa-archive parse my-isa/isa.yaml
  isa-archive generate --isa my-isa/isa.yaml -t all -o my-isa/build/
```

The project has one file of 32 registers with the aliases `zero`, `ra`, and `sp`, one
register-to-register layout, and an `ADD` instruction. `init` refuses to write into a directory that
isn't empty. [Part 1 of the tutorial](../examples/tutorial/pico32-part1/README.md) starts from this
project.

## `parse`

```sh
isa-archive parse PATH [--uarch FILE]...
```

`PATH` is an ISA manifest, a Project manifest, or a directory. On success, the command prints a
summary:

```
$ isa-archive parse examples/tutorial/pico32-part4/isa.yaml
Validated examples/tutorial/pico32-part4/isa.yaml
  [pico32]  pico32 v0.4  xlen=32  8 schemas  13 instructions  0 operands  0 CSRs
```

A misspelled key is an error:

```
$ isa-archive parse bad.yaml
Error: 1 validation error for ISA
spec.byte_oder
  Extra inputs are not permitted [type=extra_forbidden, input_value='big', input_type=str]
```

[The manifest format](yaml/README.md#validation) lists the other checks.

## `generate`

```sh
isa-archive generate --isa FILE [--isa FILE]... -t TARGET [options]
```

| Flag | Meaning |
|---|---|
| `--isa`, `-i` | An ISA manifest. Repeat the flag for more than one. |
| `--target`, `-t` | What to generate. See [Targets](#targets). |
| `--output`, `-o` | The output directory. The default is `build`. |
| `--uarch`, `-u` | A uArch manifest. The `verilog` target needs one to generate modules. |
| `--format`, `-f` | The format for `-t docs`: `md` (the default), `html`, `pdf`, or `all`. |
| `--strict` | Fail if the LLVM backend lacks a role that its [profile](targets/compiler/README.md#target-profiles) requires. |
| `--clang-format` | Run `clang-format` on generated C and C++. It must be on your `PATH`. |

If an ISA uses `extends:`, only the ISA that you name is generated. To generate the base too, pass it
with its own `-i`.

### Targets

```mermaid
flowchart LR
    QEMU["qemu"] --> QI["qemu-isa"]
    QEMU --> QM["qemu-machine"]
    QEMU --> QB["qemu-build"]
    LLVM["llvm"] --> LT["llvm-tablegen"]
    LLVM --> LB["llvm-backend"]
    LLVM --> LM["llvm-mc"]
    DOCS["docs"] --> DM["docs-md"]
    DOCS --> DH["docs-html"]
    DOCS --> DP["docs-pdf"]
    STD["no sub-targets"] --> SL["asm · c · rust · verilog · cpp-isa"]
```

A parent target generates everything below it. A sub-target generates one part.

| Target | Output | Guide |
|---|---|---|
| `qemu` | A QEMU target laid out like the QEMU source tree: `target/{isa}/`, `hw/{isa}/`, `configs/`, `patch_qemu.sh`, and `INTEGRATE.md` | [QEMU](targets/qemu/README.md) |
| `qemu-isa` | The decoder, helpers, translator, and CPU model, in one flat directory | [QEMU](targets/qemu/README.md) |
| `qemu-machine` | The board: `hw/{isa}/` and `configs/` | [QEMU](targets/qemu/README.md) |
| `qemu-build` | `patch_qemu.sh` and `INTEGRATE.md` | [QEMU](targets/qemu/README.md) |
| `llvm` | An LLVM backend: `llvm/lib/Target/{ISA}/`, `patch_llvm.sh`, and `INTEGRATE.md` | [LLVM](targets/compiler/README.md) |
| `llvm-tablegen` | The `*.td` files | [LLVM](targets/compiler/README.md) |
| `llvm-backend` | The C++ backend sources and `CMakeLists.txt` | [LLVM](targets/compiler/README.md) |
| `llvm-mc` | `MCTargetDesc/` and `TargetInfo/` | [LLVM](targets/compiler/README.md) |
| `asm` | `{isa}_asm.py` and `linker.ld` | [Assembler](targets/assembler/README.md) |
| `c` | `{isa}_intrinsics.h`, `{isa}_structs.h`, and `{isa}_csrs.h` | [Intrinsics](targets/intrinsics/README.md) |
| `rust` | `{isa}_intrinsics.rs`, `{isa}_structs.rs`, and `{isa}_csrs.rs` | [Intrinsics](targets/intrinsics/README.md) |
| `cpp-isa` | C++17 headers with enums, a decoder, an encoder, and instruction metadata | [C++ ISA headers](targets/cpp-isa/README.md) |
| `verilog` | `{isa}_operands.sv`, one module per uArch block, and `{uarch}_top.sv` | [SystemVerilog](targets/verilog/README.md) |
| `docs` | A reference manual in the format that `--format` selects | [Reference manuals](targets/reference-manuals/README.md) |
| `docs-md`, `docs-html`, `docs-pdf` | A reference manual in one fixed format | [Reference manuals](targets/reference-manuals/README.md) |
| `all` | `verilog`, `llvm`, `c`, `rust`, `docs`, and `qemu-isa` | |

### Errors

If a target can't express an instruction, generation stops with an error that names the instruction.
The QEMU target checks every instruction before it writes a file, so one run reports every problem:

```
Error: pico32: QEMU generation failed for 1 instruction(s):
  - instruction 'VADD': uses register file(s) vreg stored as byte arrays; ...
```

The LLVM target is more lenient. It writes `COMPILER_COVERAGE.md`, which lists the instructions that
the compiler can't select. [Roles and coverage](targets/compiler/roles-and-coverage.md) explains the
report.

## `build`

```sh
isa-archive build PROJECT [--only TARGET]...
```

This command generates each `{ target, output }` entry in a [Project](yaml/project.md) manifest.
Output paths are relative to the project file. To run some of the entries, pass `--only` with a
target name. You can repeat `--only` or give it a comma-separated list.
