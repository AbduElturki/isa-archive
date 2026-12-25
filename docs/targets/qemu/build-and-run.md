# Build and run your simulator

This guide builds QEMU with your generated CPU and runs a program on it. For pico32,
`examples/tutorial/scripts/01_build_qemu.sh` runs the build steps for you.

Before you start:

- Install `git`, `meson`, and `ninja`. On macOS, run `brew install meson ninja`.
- Allow about 15 minutes and 2 GB of disk for the first build. Later builds take seconds.

```mermaid
flowchart LR
    G["generate -t qemu"] --> CL["clone QEMU v9.2.0"] --> P["patch_qemu.sh<br/><i>idempotent</i>"]
    P --> CF["configure --target-list"] --> N["ninja"] --> RUN["run -M {isa}-virt<br/>-kernel prog.elf"]
    E["edit your YAML"] -.->|"rebuild loop"| G
    RUN -.->|"iterate"| E
```

## 1. Generate the target

```sh
isa-archive generate --isa my-isa/isa.yaml -t qemu -o build/qemu-gen
```

`INTEGRATE.md` in the output lists the changes that the next step makes to the QEMU source.

## 2. Add it to QEMU

The generated code is written for QEMU 9.2.0:

```sh
git clone --depth=1 --branch v9.2.0 https://github.com/qemu/qemu.git qemu-src
bash build/qemu-gen/patch_qemu.sh qemu-src
```

`patch_qemu.sh` copies `target/{isa}/`, `hw/{isa}/`, and `configs/` into the source tree and adds the
lines that register them. You can run it again after each change to your ISA.

## 3. Configure and build

```sh
mkdir qemu-build && cd qemu-build
../qemu-src/configure --target-list={isa}-softmmu \
    --disable-docs --disable-werror \
    --extra-cflags="-Wno-unused-function -Wno-unused-variable"
ninja -j$(nproc)
```

On macOS, replace `$(nproc)` with `$(sysctl -n hw.ncpu)`. The result is
`qemu-build/qemu-system-{isa}`.

## 4. Run a program

```sh
qemu-system-pico32 -M pico32-virt -display none -serial stdio -monitor none \
    -bios none -kernel hello.elf
```

- `-M {isa}-virt` selects the machine from your [`machine:` block](../../yaml/isa.md#machine).
- `-serial stdio` prints what the program writes to the UART.
- `-kernel` takes an ELF file. Make one with the [assembler](../assembler/README.md) and `--elf`, or
  with [your generated clang](../compiler/build-and-use.md).

To exit QEMU, the program writes to the `sifive_test` device: `0x5555` for status 0, or `0x3333` for
a failure. Make this write the last thing that the program does, or follow it with an infinite loop.
[Part 1 of the tutorial](../../../examples/tutorial/pico32-part1/README.md#run-a-program) has an
example.

## Rebuild after a change

```sh
isa-archive generate --isa my-isa/isa.yaml -t qemu -o build/qemu-gen
bash build/qemu-gen/patch_qemu.sh qemu-src
ninja -C qemu-build          # incremental - seconds
```

## Debug your ISA

| Option | Use it to |
|---|---|
| `-d in_asm` | See each instruction as it is decoded, and check that it is the one you meant |
| `-d in_asm,op` | See the operations that each instruction became, and check its behavior |
| `-d guest_errors` | See illegal instructions, broken constraints, and unhandled exceptions |
| `-s -S` | Wait for `gdb` or `lldb` on port 1234, then step through the program |

## Troubleshooting

- **`configure` can't find the target.** Check that you ran `patch_qemu.sh` on this source tree. The
  value of `--target-list` is `{isa}-softmmu`, with the ISA name in lowercase.
- **The build fails in `target/{isa}/`.** Old and new generated files may be mixed. Generate again,
  then run `patch_qemu.sh` again.
- **The program prints nothing.** Check that you passed `-serial stdio`. Then check the UART address
  that the program builds against your `machine:` block.
- **The program prints nothing and stops.** It may have run past its last instruction. End it with a
  power-off or an infinite loop, and run QEMU with `-d guest_errors`.
- **You use another QEMU version.** You may need to adjust the generated files, because QEMU's
  internal functions change between versions.

## Limitations

See [the limits of the QEMU target](../../limitations.md#qemu-emulator).
