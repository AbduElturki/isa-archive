# Quickstart

You'll validate an ISA, generate a manual and an assembler for it, and then create your own. You
don't need to build QEMU or LLVM. Run the commands from the repository root.

## 1. Validate an ISA

```sh
$ isa-archive parse examples/tutorial/pico32-part4/isa.yaml
Validated examples/tutorial/pico32-part4/isa.yaml
  [pico32]  pico32 v0.4  xlen=32  8 schemas  13 instructions  0 operands  0 CSRs
```

The loader checks field positions, register widths, duplicate encodings, and unknown keys. If you
misspell a key, you get an error that names it:

```sh
$ isa-archive parse bad.yaml
Error: 1 validation error for ISA
spec.byte_oder
  Extra inputs are not permitted [type=extra_forbidden, input_value='big', input_type=str]
```

## 2. Generate a manual

```sh
isa-archive generate --isa examples/tutorial/pico32-part4/isa.yaml -t docs -f html -o build/manual
```

Open `build/manual/pico32_reference.html` in a browser. You'll see the encoding, fields, and behavior
of each instruction.

## 3. Assemble a program

Generate the assembler and write a two-instruction program:

```sh
$ isa-archive generate --isa examples/tutorial/pico32-part4/isa.yaml -t asm -o build/asm
$ cat > tiny.s <<'EOS'
.text
    addi a0, zero, 42
    add  a1, a0, a0
EOS
$ python3 build/asm/pico32_asm.py tiny.s -o tiny.bin
Written 8 bytes → tiny.bin
$ xxd tiny.bin
00000000: 1305 a002 b305 a500                      ........
```

The assembler got its mnemonics, register names, and encodings from the YAML.

## 4. Create your own ISA

```sh
isa-archive init my-isa --xlen 32 --output-dir .
isa-archive parse my-isa/isa.yaml
```

You now have three files with one `ADD` instruction, and `parse` reports `1 schemas  1 instructions`.

## Next steps

- To turn that project into a CPU that runs C, follow the
  [pico32 tutorial](../../examples/tutorial/README.md).
- To learn how the manifests fit together, read [Concepts](concepts.md).
- To look up a field, use the [manifest reference](../yaml/README.md).
