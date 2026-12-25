# Generation targets

Every target reads the same manifests. Pick one with `-t <target>`:

| Target | `-t` | What you get | Guide |
|---|---|---|---|
| QEMU emulator | `qemu` | A `qemu-system-{isa}` that boots and runs your programs | [QEMU](qemu/README.md) |
| LLVM backend | `llvm` | A `clang` and an `llc` that compile C for your ISA | [LLVM](compiler/README.md) |
| Assembler | `asm` | A Python assembler with no dependencies, and a linker script | [Assembler](assembler/README.md) |
| C or Rust intrinsics | `c`, `rust` | Inline-assembly wrappers, operand structs, and CSR constants | [Intrinsics](intrinsics/README.md) |
| C++ ISA headers | `cpp-isa` | A decoder, an encoder, and instruction metadata for your own C++ code | [C++ ISA headers](cpp-isa/README.md) |
| SystemVerilog | `verilog` | Datapath skeletons based on a uArch manifest | [SystemVerilog](verilog/README.md) |
| Reference manual | `docs` | A Markdown, HTML, or PDF manual | [Reference manuals](reference-manuals/README.md) |

QEMU, LLVM, and the manual also have sub-targets that generate one part of the output. The
[CLI reference](../cli.md#targets) lists them.
