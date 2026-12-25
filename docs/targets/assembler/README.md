# The standalone assembler

```sh
isa-archive generate --isa my-isa/isa.yaml -t asm -o build/asm
```

The target writes two files:

| File | Contents |
|---|---|
| `{isa}_asm.py` | A Python assembler with no dependencies. It knows your mnemonics, register names, ABI aliases, and encodings. |
| `linker.ld` | A linker script for the memory map in your [`machine:`](../../yaml/isa.md#machine) block |

## When to use it

- **To run your first programs.** The assembler works as soon as your manifests parse, with nothing
  to build. [Part 1 of the tutorial](../../../examples/tutorial/pico32-part1/README.md) uses it.
- **When no linker supports your encodings.** The assembler places the whole program itself, so it
  doesn't need [relocations](../compiler/build-and-use.md#linking).
- **To check encodings.** Assemble one instruction and compare the bytes with the ones you expect.

## Run it

```sh
$ python3 build/asm/pico32_asm.py hello.s -o hello.bin        # raw binary
$ python3 build/asm/pico32_asm.py hello.s -o hello.elf --elf  # ELF (for QEMU -kernel)
Written 120 bytes → hello.elf
```

Without `-o`, the output takes the name of the input. Without `--elf`, the output is a raw binary.
The program starts at the reset vector unless you pass `--base` with another address.

## Syntax

```asm
.text                       # sections: .text .data .bss .rodata
    lui   r1, 0x10000       # operands in schema order: registers, then immediates
    addi  r2, r0, 72
loop:                       # labels; branch/jump targets are labels or integers
    sw    r1, r2, 0         # comments with # or //
    bne   r2, r3, loop      # branches take labels (PC-relative, computed for you)
.data
    .word 1, 2, 3           # data directives: .byte .half .word .align
```

Comments start with `#` or `//`. Labels end with a colon.

### Operands

Write the destination register first, then the source registers, then the immediate. Branches and
jumps take a label or an integer, and the assembler calculates the offset.

Loads and stores have a second form. If an instruction's
[`exec_type`](../../yaml/instructions.md#exec_type) contains `mem_load` or `mem_store`, write the
address as `offset(base)`:

```asm
    lw   a0, 8(sp)
    sw   a0, 8(sp)
```

The pico32 snapshots add these tags in part 4, so parts 1 to 3 use `sw r1, r2, 0` and part 4 uses
`sw r2, 0(r1)`.

### Directives

| Directive | Effect |
|---|---|
| `.text`, `.data`, `.bss`, `.rodata` | Accepted, but the output keeps the order of the source |
| `.byte`, `.half`, `.word` | Emit 8-bit, 16-bit, or 32-bit values |
| `.ascii`, `.string`, `.asciz` | Emit text. The last two add a zero byte. |
| `.align N` | Pads to a multiple of 2^N bytes |

## Limitations

See [what the assembler can't do](../../limitations.md#assembler).
