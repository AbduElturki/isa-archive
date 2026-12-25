# C++ ISA headers

```sh
isa-archive generate --isa my-isa/isa.yaml -t cpp-isa -o build/model
isa-archive generate --isa my-isa/isa.yaml -t cpp-isa -o build/model --clang-format
```

This target generates header-only C++17 that describes your ISA: a decoder, an encoder, and a table
of facts about each instruction. Use it to give an existing C++ simulator or performance model the
same definitions as your other tools.

The headers don't execute instructions. Each instruction's `behavior:` is included as a string for
reference. For a model that runs programs, generate [QEMU](../qemu/README.md).

`-t all` doesn't include this target.

## Use it

Include the umbrella header:

```cpp
#include "NpuProbe/NpuProbe.h"

npu_probe::Op op = npu_probe::decode(word);
const auto &i  = npu_probe::info(op);          // opcode, operands, category, latency, …
const char *m  = npu_probe::mnemonic(op);
```

- `decode(word)` returns the instruction.
- `info(op)` returns its opcode, operands, category, behavior string, and latency. The latency comes
  from the uArch manifest that you pass with `--uarch`. Without one, it is 1.
- `decode_imm(op, word)` returns the immediate, with split fields joined and signs extended.
- `encode_<OP>(operands...)` builds the instruction word.

The tests encode instructions, decode the result, and check that the two agree.

## Generated files

The files go in `<out>/<Isa>/`, where `<Isa>` is your ISA's name in PascalCase. `npu-probe` becomes
`NpuProbe`, and its C++ namespace is `npu_probe`.

| File | Contents |
|---|---|
| `<Isa>.h` | The umbrella header, which includes the four below |
| `<Isa>Enums.h` | Enums for instructions, register files, categories, and operand kinds, with functions that return their names |
| `<Isa>InstrInfo.h` | The `InstrInfo` and `OperandInfo` structs and the `info()` table |
| `<Isa>Decoder.h` | `decode()`, `decode_imm()`, `get_bits()`, and `sext()` |
| `<Isa>Encoder.h` | One `encode_<OP>()` function per instruction |
| `example_main.cpp` | A program that decodes a word and prints its fields |
| `INTEGRATE.md` | Instructions for adding the headers to your project |

A `.clang-format` file goes in `<out>/`. To format the headers as they are generated, pass
`--clang-format`.

## Instructions wider than 64 bits

For instructions up to 64 bits, `Word` is a `uint64_t`. For wider ones, up to 512 bits, it is a
`std::array<uint8_t, N>` in little-endian order. Two functions read fields from it:

- `get_bits(word, start, width)` reads up to 64 bits.
- `get_bits_wide(word, start, width, out)` reads a field of any width into a byte buffer. Use it for a
  wide structured operand.

`decode()` checks every bit of a wide fixed field, in pieces of up to 64 bits.

## Custom element types

If a register file uses a [`ScalarType`](../../yaml/types.md#scalartype) with a C++ type,
`<Isa>Enums.h` includes the type's header and declares an alias for it. For `npu-probe`, that gives
`using qreg_elem_t = fp8e4m3_t;`. You supply the header.

## Limitations

See [the limits of the C++ headers](../../limitations.md#c-isa-headers).
