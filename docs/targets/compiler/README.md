# The LLVM backend

`-t llvm` generates a complete LLVM backend: register classes, instruction selection, calling
convention, stack frames, an encoder, and ELF output. After you build it into LLVM, you have a
`clang` and an `llc` for your ISA.

- To build and run it, follow [Build and use your clang](build-and-use.md).
- To learn how it knows what each instruction is for, read
  [Compiler roles and the coverage report](roles-and-coverage.md).

A nightly CI job builds the backend for the tutorial's pico32, compiles `fib.c` with it, and runs the
program on the generated QEMU.

## Target profiles

A simulator runs any set of instructions. A C compiler needs certain ones, and not every ISA is meant
to run C. The profile says what yours is for:

```yaml
spec:
  compiler:
    profile: c-baremetal      # the default
```

| Profile | For | A complete backend has |
|---|---|---|
| `c-baremetal` | Freestanding C | Add, subtract, and add-immediate; a word load and store; branches for equal, not equal, and ordering; jump and return; stack adjustment; a way to build constants; and the `zero`, `ra`, and `sp` aliases |
| `kernel-only` | Accelerators | No requirements |
| `custom` | Anything else | The roles in `requires: [...]` |

Every run writes `COMPILER_COVERAGE.md`, which compares your ISA with its profile. If you pass
`--strict`, generation fails when something is missing.

## Register files and the compiler

The compiler can use three kinds of register file:

- integer files that are as wide as `xlen`
- floating-point files
- one-dimensional vector files, declared with [`shape`](../../yaml/registers.md#shape)

Any other file, such as 1-bit predicates or tiles, still works in QEMU. The backend leaves out the
instructions that use it and prints a warning:

```
NPU_PROBE: instruction 'VADD' uses register file(s) vreg, which have no LLVM
register class; omitted from the LLVM backend
```

## Where the backend gets its information

The generator doesn't assume names or values. It takes them from your manifests:

- Each instruction's purpose comes from its [roles](roles-and-coverage.md).
- Argument and saved registers come from the [`abi:` block](../../yaml/isa.md#abi) and the register
  aliases.
- The method for building a large constant comes from the instructions that you tag for it. An ISA
  that tags `LUI` and `ORI` gets different code from one that tags `LUI` and `ADDI`.

[`npu-probe`](../../../examples/npu-probe/README.md) tests this with a big-endian ISA that has vector
registers and no stack.

## Generated files

`patch_llvm.sh` and `INTEGRATE.md` go in the output directory. Everything else goes in
`llvm/lib/Target/{ISA}/`, where `{ISA}` is the name of your ISA in capitals.

With every target or sub-target:

| File | Contents |
|---|---|
| `COMPILER_COVERAGE.md` | The roles that your ISA fills, and the ones it lacks. Read it before you build. |
| `.clang-format` | LLVM's formatting style |

With `llvm-tablegen`:

| File | Contents |
|---|---|
| `{ISA}.td` | The top-level file, which includes the others |
| `{ISA}RegisterInfo.td` | Register classes |
| `{ISA}InstrFormats.td`, `{ISA}InstrInfo.td` | Encoding formats, instructions, and selection patterns |
| `{ISA}CallingConv.td` | Argument and return registers |
| `{ISA}Schedule.td` | A fixed in-order scheduling model. It doesn't use uArch latencies yet. |

With `llvm-backend`:

| File | Contents |
|---|---|
| `{ISA}.h` | The backend's entry header |
| `{ISA}TargetMachine.{h,cpp}` | The code generation passes |
| `{ISA}Subtarget.{h,cpp}` | CPU features |
| `{ISA}RegisterInfo.{h,cpp}` | Reserved registers and stack access |
| `{ISA}InstrInfo.{h,cpp}` | Register copies, branches, and spills |
| `{ISA}ISelLowering.{h,cpp}` | Lowering for operations that need more than a pattern |
| `{ISA}ISelDAGToDAG.cpp` | Instruction selection |
| `{ISA}AsmPrinter.cpp` | Assembly output |
| `{ISA}FrameLowering.{h,cpp}` | Function prologues and epilogues |
| `CMakeLists.txt` | Build rules |
| `patch_llvm.sh` | A script that copies the backend into an LLVM checkout and registers it |
| `INTEGRATE.md` | The same steps, to do by hand |

With `llvm-mc`, in `MCTargetDesc/` and `TargetInfo/`:

| File | Contents |
|---|---|
| `{ISA}MCTargetDesc.{h,cpp}` | Registration of the classes below |
| `{ISA}MCAsmInfo.{h,cpp}` | Assembly syntax |
| `{ISA}FixupKinds.h` | The kinds of address that the linker patches |
| `{ISA}MCCodeEmitter.cpp` | The instruction encoder |
| `{ISA}InstPrinter.{h,cpp}` | Mnemonics and operands |
| `{ISA}AsmBackend.cpp` | Fixups and NOP padding |
| `{ISA}ELFObjectWriter.cpp` | ELF relocations |
| `{ISA}TargetInfo.{h,cpp}` | Target registration |
| `CMakeLists.txt`, one in each directory | Build rules |

## Limitations

See [the limits of the LLVM backend](../../limitations.md#llvm-compiler).
