# ISA-Archive documentation

ISA-Archive reads YAML manifests that describe an instruction set. From them, it generates a QEMU
emulator, an LLVM backend, an assembler, intrinsics, SystemVerilog, C++ headers, and a manual.

## Start here

| You want to | Go to |
|---|---|
| Try the tool without building a toolchain | [Quickstart](getting-started/quickstart.md) |
| Build your own ISA and run C on it | [The pico32 tutorial](../examples/tutorial/README.md) |
| Understand the parts first | [Concepts](getting-started/concepts.md) |
| Install the tool | [Installation](getting-started/installation.md) |

## Tutorial

| Part | What you do |
|---|---|
| [Overview](../examples/tutorial/README.md) | See the plan and the one design decision behind it |
| [Part 1](../examples/tutorial/pico32-part1/README.md) | Run a four-instruction CPU in QEMU |
| [Part 2](../examples/tutorial/pico32-part2/README.md) | Add branches, loads, and jumps, and write loops in assembly |
| [Part 3](../examples/tutorial/pico32-part3/README.md) | Generate a `clang` and compile C |
| [Part 4](../examples/tutorial/pico32-part4/README.md) | Add extensions, headers, a manual, and RTL |

## Manifest reference

| Page | Covers |
|---|---|
| [The manifest format](yaml/README.md) | The shared envelope, validation, and projects with several files |
| [ISA](yaml/isa.md) | The root manifest |
| [Register files](yaml/registers.md) | Register types, vectors, tiles, and attributes |
| [Schema](yaml/schemas.md) | Instruction bit layouts |
| [Instruction](yaml/instructions.md) | One operation |
| [Behavior language](yaml/behavior.md) | How to write what an instruction does |
| [Constant, Enum, Operand, and ScalarType](yaml/types.md) | Named values and types |
| [uArch](yaml/uarch.md) | Micro-architecture blocks |
| [Project](yaml/project.md) | Build configuration |

## Target guides

| Page | Covers |
|---|---|
| [All targets](targets/README.md) | What each target generates |
| [QEMU](targets/qemu/README.md) | The simulator, and [how to build and run it](targets/qemu/build-and-run.md) |
| [LLVM](targets/compiler/README.md) | The compiler, [roles and coverage](targets/compiler/roles-and-coverage.md), and [how to build and use it](targets/compiler/build-and-use.md) |
| [Assembler](targets/assembler/README.md) | The standalone assembler |
| [C and Rust intrinsics](targets/intrinsics/README.md) | Calling your instructions from software |
| [C++ ISA headers](targets/cpp-isa/README.md) | Decoding and encoding in your own C++ code |
| [SystemVerilog](targets/verilog/README.md) | Datapath skeletons |
| [Reference manuals](targets/reference-manuals/README.md) | Markdown, HTML, and PDF manuals |

## Other reference

| Page | Covers |
|---|---|
| [CLI](cli.md) | Every command, flag, and target |
| [Examples](examples.md) | What each example demonstrates |
| [Limitations](limitations.md) | What the tool and each target can't do yet |
| [Developer docs](development/README.md) | How the code works and how to extend it |
