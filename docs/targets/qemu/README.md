# The QEMU simulator

`-t qemu` generates a QEMU system emulator for your ISA. After you build it, `qemu-system-{isa}`
boots your machine and runs your programs. To build one, follow
[Build and run your simulator](build-and-run.md).

## How instructions run

QEMU translates your instructions into host code as it runs. The generator chooses one of two methods
for each instruction:

```mermaid
flowchart TD
    I["each instruction"] --> Q{"simple ALU on<br/>full-width registers?"}
    Q -->|"yes"| F["JIT fast path<br/><i>direct TCG op, no call</i>"]
    Q -->|"no"| H["generated C helper<br/><i>behavior translated to C</i>"]
```

- A simple ALU operation on registers as wide as `xlen` becomes host code with no function call.
- Every other instruction calls a generated C function that contains your behavior. Memory access goes
  through QEMU's own functions, so `gdb` and watchpoints work.

Writes to the `zero_register` have no effect. An instruction that breaks one of its
[`constraints:`](../../yaml/schemas.md#constraints) is treated as illegal, and QEMU logs your message.

## How register files are stored

| Width of the file | Storage | Arithmetic in behaviors |
|---|---|---|
| Same as `xlen` | Machine words | Yes, with the fast method |
| Any other width up to 64 bits | The next larger C type. Writes are masked to the declared width. | Yes |
| Exactly 128 bits | 128-bit integers | Yes |
| Any other width above 64 bits | Byte arrays | No. Generation fails with an error. |

[Vector and tile files](../../yaml/registers.md#shape) are stored as arrays of elements, and
behaviors work on the elements.

## Data widths

QEMU has 32-bit and 64-bit machine words. Your `xlen` maps onto one of them:

| `xlen` | How it runs |
|---|---|
| 8, 16 | On a 32-bit word. The program counter, branch targets, and addresses are masked, and your `machine:` layout must fit in `2^xlen` bytes. |
| 32, 64 | Directly |
| 128 | Registers and arithmetic use 128 bits. The program counter and addresses use 64. |

With `byte_order: big`, the whole target is big-endian. Register files typed `f32` or `f64` use the
host's floating-point arithmetic.

## Traps and interrupts

What happens on an exception depends on whether your ISA has a [`trap:` block](../../yaml/isa.md#trap):

- **With a `trap:` block**, `trap()` in a behavior, CPU exceptions, and hardware interrupts all save
  the program counter, set the cause, and jump to the trap vector. An
  [`irq_test`](../../yaml/isa.md#machine) device lets a program raise an interrupt.
- **Without one**, an exception such as an illegal instruction halts the CPU. If you run QEMU with
  `-d guest_errors`, it logs `unhandled exception` with the program counter.

## Generated files

The output follows the layout of the QEMU source tree.

Instruction semantics, in `target/{isa}/`. `-t qemu-isa` writes them to one flat directory:

| File | Contents |
|---|---|
| `{isa}.decode` | Decoder patterns, for instructions up to 64 bits |
| `decode-{isa}.c.inc` | A decoder in C, which replaces `{isa}.decode` for wider instructions |
| `{isa}_helpers.c`, `{isa}_helper.h` | The C functions that run your behaviors |
| `{isa}_trans.c.inc` | The translation of each instruction |
| `{isa}_translate.c` | The loop that fetches, decodes, and translates |
| `{isa}_arch.h` | The CPU state: program counter, registers, and CSRs |
| `{isa}_cpu.c` | Reset, exceptions, and registration with QEMU |
| `{isa}_operands.h` | Operand structs, if the ISA has any |

CPU definitions and build rules, in `target/{isa}/`. Only `-t qemu` writes these:

| File | Contents |
|---|---|
| `cpu.h`, `cpu-qom.h`, `cpu-param.h` | The CPU class and its parameters |
| `helper.h` | Registration of the helper functions |
| `meson.build`, `Kconfig` | Build rules |

The machine, from `-t qemu-machine`:

| File | Contents |
|---|---|
| `hw/{isa}/virt.c` | A board with your RAM, reset vector, and devices |
| `hw/{isa}/meson.build`, `hw/{isa}/Kconfig` | Build rules |
| `configs/targets/{isa}-softmmu.mak` | The target configuration |
| `configs/devices/{isa}-softmmu/default.mak` | The device configuration |

Integration, from `-t qemu-build`:

| File | Contents |
|---|---|
| `patch_qemu.sh` | A script that copies the files into a QEMU checkout and registers them |
| `INTEGRATE.md` | The same steps, to do by hand |

A `.clang-format` file with QEMU's style goes in the output directory.

## Limitations

See [the limits of the QEMU target](../../limitations.md#qemu-emulator).
