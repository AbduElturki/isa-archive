# Build and use your clang

This guide builds LLVM with your generated backend, then compiles and runs a C program. For pico32,
`examples/tutorial/scripts/02_build_llvm.sh` does the build for you, and `03_run_demo.sh` compiles
and runs the demo.

Before you start:

- Install `git`, `cmake`, and `ninja`.
- Allow 40 to 60 minutes and about 25 GB of disk for the first build. Later builds recompile only
  your backend and take a few minutes.
- Read [Linking](#linking) if you haven't fixed your encodings yet.

```mermaid
flowchart TB
    G["generate -t llvm --strict"] --> C{"coverage complete?"}
    C -->|"no"| F["fix roles / profile"] --> G
    C -->|"yes"| CL["clone LLVM 18.1.8"] --> P["patch_llvm.sh"] --> B["cmake + ninja<br/>clang / llc / lld"]
    B --> REL{"encoding<br/>relocations?"}
    REL -->|"reuse existing triple"| RUN["clang compiles + links,<br/>run on qemu-system-{isa}"]
    REL -->|"invent placements"| ASM["standalone assembler only<br/><i>no relocating linker</i>"]
```

## 1. Generate the backend

```sh
isa-archive generate --isa my-isa/isa.yaml -t llvm -o build/llvm-gen --strict
cat build/llvm-gen/llvm/lib/Target/{ISA}/COMPILER_COVERAGE.md
```

`--strict` fails if your ISA lacks something that its profile requires, so you find out before the
long build. To understand the report, see
[Read the coverage report](roles-and-coverage.md#read-the-coverage-report).

## 2. Add it to LLVM

The generated C++ is written for LLVM 18.1.8:

```sh
git clone --depth=1 --branch llvmorg-18.1.8 \
    https://github.com/llvm/llvm-project.git llvm-src
bash build/llvm-gen/patch_llvm.sh llvm-src
```

## 3. Configure and build

```sh
cmake -S llvm-src/llvm -B llvm-build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DLLVM_TARGETS_TO_BUILD={ISA} \
    -DLLVM_ENABLE_PROJECTS="clang;lld" \
    -DLLVM_ENABLE_ASSERTIONS=OFF \
    -DLLVM_INCLUDE_TESTS=OFF -DLLVM_INCLUDE_EXAMPLES=OFF -DLLVM_INCLUDE_DOCS=OFF
ninja -C llvm-build clang llc lld
```

Replace `{ISA}` with the name of your ISA in capitals, such as `PICO32`. This build includes `lld`,
so you don't need a separate linker.

## 4. Compile a program

```sh
llvm-build/bin/clang --target=riscv32-unknown-elf -march=rv32i -mabi=ilp32 \
    -nostdlib -ffreestanding -O1 -fuse-ld=lld \
    -T link.ld start.c main.c -o prog.elf
```

- `--target` is the triple that you set in `triple_arch`, under
  [Object format](../../yaml/isa.md#object-format). Yours is the only backend in this build, so that
  triple selects it.
- `-march` and `-mabi` satisfy clang's driver for the borrowed triple. They don't change which
  instructions your backend emits.
- `-nostdlib -ffreestanding` compiles without a C library.

The program needs an entry point that calls `main` and then powers off the machine, and a linker
script that puts `.text` at your `ram_base`. Copy `start.c` and `link.ld` from
[`pico32-part3/programs/`](../../../examples/tutorial/pico32-part3/programs/).

To see the assembly that the compiler writes, add `-S`.

## 5. Run it

```sh
qemu-system-{isa} -M {isa}-virt -display none -serial stdio -monitor none \
    -bios none -kernel prog.elf
```

If you don't have `qemu-system-{isa}` yet, follow
[Build and run your simulator](../qemu/build-and-run.md).

## Linking

A compiler leaves gaps in its output where addresses go. A relocation tells the linker which bits of
an instruction to fill. Linkers such as LLD and GNU ld support a fixed list of relocations for each
architecture, so your encodings decide whether you can link compiled C.

- **If you reuse an existing architecture's immediate positions**, set `triple_arch` and
  `elf_machine` to match it. Its linker then patches your instructions correctly. Your mnemonics,
  opcodes, register names, and ABI can all be different. pico32 does this with RISC-V.
- **If you invent your own positions**, `clang -c` still writes object files, but no existing linker
  can join them. You can use the simulator and the
  [standalone assembler](../assembler/README.md), which places a program without a linker. If you
  name a relocation that LLVM doesn't have, the LLVM build fails.

## Limitations

See [the limits of the LLVM backend](../../limitations.md#llvm-compiler).
