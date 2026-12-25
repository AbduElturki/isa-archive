<div align="center">

<img src="banner.png" alt="ISA-Archive" width="100%">

**Define a processor's instruction set once in YAML. Generate its simulator, compiler, assembler, hardware skeleton, and manual from that one source.**

[![CI](https://github.com/abduelturki/isa-archive/actions/workflows/ci.yml/badge.svg)](https://github.com/abduelturki/isa-archive/actions/workflows/ci.yml)
[![License: GPLv3](https://img.shields.io/badge/license-GPLv3-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.12%2B-blue.svg)
![status](https://img.shields.io/badge/status-alpha%200.1.0-orange.svg)

[Quick start](#quick-start) · [Tutorial](examples/tutorial/README.md) · [Docs](docs/README.md) · [Examples](#examples) · [CLI](docs/cli.md)

</div>

ISA-Archive generates a toolchain from a description of an instruction-set architecture (ISA).
You write YAML manifests with the same `apiVersion`, `kind`, `metadata`, and `spec` envelope that
Kubernetes uses. Each instruction gets an encoding and a short `behavior:`, often one line.

From those manifests, ISA-Archive generates:

- a **QEMU** system emulator, with a decoder, a CPU model, and a board
- an **LLVM** backend that you build into `clang` and `llc`
- a standalone **assembler** and a linker script
- **SystemVerilog** datapath skeletons, based on a micro-architecture manifest
- **C and Rust** inline-assembly intrinsics for your instructions
- **C++** headers that decode, encode, and describe your instructions
- **Markdown, HTML, and PDF** reference manuals

When you change an encoding, you edit the YAML and regenerate. You don't update seven codebases by
hand.

<div align="center">

<img src="chart_target.svg" alt="One ISA manifest is loaded and validated into an in-memory model, then lowered to QEMU, LLVM, an assembler and linker script, SystemVerilog, C and Rust intrinsics, C++ ISA headers, and reference manuals." width="100%">

</div>

> The bundled `pico32` ISA is tested from YAML to running program. A nightly CI job builds its
> generated `clang` and its generated `qemu-system-pico32`, compiles `fib.c`, and runs the result,
> which prints `fib(10) = 55`.

## Who it's for

| If you are | ISA-Archive gives you |
|---|---|
| A researcher or a solo engineer | A simulator, a C compiler, an RTL skeleton, and a manual from one YAML source. Change an encoding, regenerate, and rerun your benchmark. |
| A small hardware team | A simulator and an assembler before you have a compiler team, and a manual that matches the current encodings. |
| A larger hardware organization | One YAML source that the architecture team owns. The [`Project`](docs/yaml/project.md) manifest records what each team's output directory receives, and `--strict` fails CI when the compiler loses a required instruction. |
| A team with an existing C++ model | [Decoder and encoder headers](docs/targets/cpp-isa/README.md) that you can include without adopting the other targets. |
| A student or a teacher | A [tutorial](examples/tutorial/README.md) that starts with an empty directory and ends with C running on your own CPU. |

## Install

ISA-Archive needs Python 3.12 or later and [uv](https://github.com/astral-sh/uv).

```bash
git clone https://github.com/abduelturki/isa-archive.git
cd isa-archive
uv run isa-archive --help
```

## Quick start

```bash
# Check a manifest without generating anything
uv run isa-archive parse examples/tutorial/pico32-part4/isa.yaml

# Generate one target
uv run isa-archive generate -i examples/tutorial/pico32-part4/isa.yaml -t qemu -o build/qemu

# Generate part of a target
uv run isa-archive generate -i examples/tutorial/pico32-part4/isa.yaml -t llvm-tablegen -o build/td

# Generate the default set of targets
uv run isa-archive generate -i examples/tutorial/pico32-part4/isa.yaml -t all -o build/

# Generate everything that a Project manifest lists, each into its own directory
uv run isa-archive build examples/tutorial/pico32-part4/project.yaml

# Create a new ISA
uv run isa-archive init my-cpu --xlen 32 --output-dir .
```

If you're new here, follow the [pico32 tutorial](examples/tutorial/README.md). It builds a 32-bit
CPU in four parts: simulate it, write assembly loops, compile C, and add extensions.

### The smallest useful manifest

Three kinds of manifest are enough to generate a simulator, an assembler, C++ headers, and a manual:

```yaml
kind: ISA                                   # the root: name, data width, register files
metadata: { name: tiny }
spec:
  version: "1.0"
  xlen: 32
  state:
    registers:
      - { name: r, width: 32, count: 16 }   # at least one register file
---
kind: Schema                                # a bit layout, shared by many instructions
metadata: { name: RType }
spec:
  length: 32                                # instruction width in bits
  fields:
    - { name: opcode, start: 0,  width: 8, role: opcode }
    - { name: rd,     start: 8,  width: 4, role: register, type: r }
    - { name: rs1,    start: 12, width: 4, role: register, type: r }
    - { name: rs2,    start: 16, width: 4, role: register, type: r }
---
kind: Instruction                           # one operation: schema, fixed bits, behavior
metadata: { name: ADD }
spec:
  schema: RType
  opcode: 0x01
  behavior: "rd = rs1 + rs2"
```

Add more when you need it:

| To get | Add |
|---|---|
| A C compiler | An `abi:` block, register aliases, and [compiler roles](docs/targets/compiler/roles-and-coverage.md) |
| Your own memory map and devices in QEMU | A [`machine:`](docs/yaml/isa.md#machine) block |
| Names instead of numbers for opcodes and fields | [`Constant` and `Enum`](docs/yaml/types.md) manifests |
| Structured values and custom element types | [`Operand` and `ScalarType`](docs/yaml/types.md) manifests |
| Control registers and traps | [`state.csrs`](docs/yaml/isa.md#statecsrs) and a [`trap:`](docs/yaml/isa.md#trap) block |
| SystemVerilog modules | A [`uArch`](docs/yaml/uarch.md) manifest, passed with `--uarch` |

To split an ISA across files, use `includes:`. To build on another ISA, use `extends:`. The
[manifest reference](docs/yaml/README.md) describes every field.

## How it works

The `behavior:` field is a small language that uses Python syntax. ISA-Archive parses it once and
translates it for each target: C for the QEMU helpers, SystemVerilog for the datapath, and
instruction-selection patterns for LLVM. The field positions in the `Schema` drive the decoder, the
assembler, and the encoder.

```yaml
behavior: "rd = rs1 + rs2"                       # ALU operation
behavior: "rd = rs1 | (rs2 << shamt)"            # shift and OR
behavior: "rd = mem32[rs1 + imm]"                # load a word
behavior: "mem8[rs1 + imm] = rs2[0:8]"           # store a byte
behavior: |                                      # set to 1 or 0
  if signed(rs1) < signed(rs2):
      rd = 1
  else:
      rd = 0
behavior: |                                      # conditional branch
  if rs1 != rs2:
      pc = pc + sext({imm_12, imm_11, imm_10_5, imm_4_1, 0}, 13)
```

`{a, b}` joins bits, and `x[lo:hi]` takes a bit slice. The
[behavior language reference](docs/yaml/behavior.md) has the full grammar.

The loader checks manifests before any generator runs. It rejects overlapping bit fields, duplicate
encodings, unknown YAML keys, undeclared variables, and assignments whose widths don't match. Each
error names the manifest that caused it.

## Manifest kinds

| Kind | Declares | Reference |
|---|---|---|
| `ISA` | The root: data width, register files, CSRs, ABI, and machine layout | [isa.md](docs/yaml/isa.md) |
| `Schema` | One instruction bit layout | [schemas.md](docs/yaml/schemas.md) |
| `Instruction` | One operation: a schema, fixed field values, and a behavior | [instructions.md](docs/yaml/instructions.md) |
| `Operand` | A structured value with named bit fields | [types.md](docs/yaml/types.md) |
| `Enum` | Named values for a field, such as `F3_ALU.ADD_SUB` | [types.md](docs/yaml/types.md) |
| `Constant` | A named number, such as `opcode: OP` | [types.md](docs/yaml/types.md) |
| `ScalarType` | A custom element type, such as an 8-bit float | [types.md](docs/yaml/types.md) |
| `BehaviorFunc` | A function that you can call from any `behavior:` | [behavior.md](docs/yaml/behavior.md#reusable-functions) |
| `uArch` | A micro-architecture: functional blocks and their latencies | [uarch.md](docs/yaml/uarch.md) |
| `Project` | A build configuration: which targets to generate, and where | [project.md](docs/yaml/project.md) |

## Generation targets

| Target | `-t` | Output |
|---|---|---|
| QEMU system emulator | `qemu` | `target/{isa}/`, `hw/{isa}/`, `configs/`, `patch_qemu.sh`, `INTEGRATE.md` |
| LLVM backend | `llvm` | `llvm/lib/Target/{ISA}/` with `COMPILER_COVERAGE.md`, `patch_llvm.sh`, `INTEGRATE.md` |
| Assembler and linker script | `asm` | `{isa}_asm.py`, `linker.ld` |
| C or Rust intrinsics | `c`, `rust` | `{isa}_intrinsics`, `{isa}_structs`, and `{isa}_csrs` files |
| C++ ISA headers | `cpp-isa` | `{Isa}.h` and the headers that it includes |
| SystemVerilog | `verilog` | `{isa}_operands.sv`, one module per block, and a top module |
| Reference manual | `docs` | `{isa}_reference.md`, `.html`, or `.pdf` |
| Default set | `all` | `verilog`, `llvm`, `c`, `rust`, `docs`, and `qemu-isa` |

`qemu`, `llvm`, and `docs` also have sub-targets that generate part of the output, such as
`qemu-isa` and `llvm-tablegen`. The [CLI reference](docs/cli.md#targets) lists them all.

## Project builds

A `Project` manifest records which targets to generate and where each one goes, so one command
updates every output:

```yaml
kind: Project
metadata: { name: pico32-soc }
spec:
  isas:  [ isa.yaml ]
  uarch: [ uarch.yaml ]
  generate:
    - { target: qemu,          output: build/qemu }
    - { target: llvm-tablegen, output: build/llvm-td }
    - { target: cpp-isa,       output: build/model }
    - { target: qemu-machine,  output: build/board, on_exist: skip }
```

```bash
uv run isa-archive build project.yaml
uv run isa-archive build project.yaml --only qemu,llvm-tablegen
```

If you edited an output by hand, set `on_exist: skip` so that `build` leaves it alone. The
[Project reference](docs/yaml/project.md) describes every option.

## Examples

| Example | What it shows |
|---|---|
| [`examples/tutorial/`](examples/tutorial/README.md) | pico32, a 32-bit CPU built in four parts. Part 4 adds three extensions: multiply, floating point, and control registers. |
| [`examples/npu-probe/`](examples/npu-probe/README.md) | A big-endian accelerator with vector, tile, and 1-bit predicate registers, and no stack. |

## Documentation

| Page | Read it to |
|---|---|
| [Quickstart](docs/getting-started/quickstart.md) | Try the tool without building QEMU or LLVM |
| [Tutorial](examples/tutorial/README.md) | Build pico32 yourself |
| [Concepts](docs/getting-started/concepts.md) | Learn how manifests become a toolchain |
| [Manifest reference](docs/yaml/README.md) | Look up a YAML field |
| [CLI reference](docs/cli.md) | Look up a command or a flag |
| [Target guides](docs/targets/README.md) | Use a generated simulator, compiler, or other output |
| [Limitations](docs/limitations.md) | Check what isn't supported yet |
| [Developer docs](docs/development/README.md) | Change ISA-Archive itself |

## Project layout

```
docs/                 user documentation
examples/             the pico32 tutorial and the accelerator example
src/isa_archive/
  cli.py              the parse, generate, build, and init commands
  models/             one Pydantic model per manifest kind
  compiler/
    loader.py         loads and validates manifests
    behavior.py       parses and analyzes behaviors
    backends/         translates behaviors to C, TCG, SystemVerilog, and LLVM patterns
  generators/         one generator per target
    targets.py        the list of targets and sub-targets
    templates/        Jinja templates
tests/                the pytest suite
```

## Development

```bash
uv run pytest -q
```

[CONTRIBUTING.md](CONTRIBUTING.md) covers setup and the rules that every change follows.

## Status

ISA-Archive is alpha software, version 0.1.0. The manifest format, the CLI, and the generated output
may change between versions. [Limitations](docs/limitations.md) lists what each target can't do yet.

## License

- The tool is licensed under the GNU GPLv3. See [LICENSE](LICENSE).
- You own the generated output. It is provided "as is", without warranty of any kind.
