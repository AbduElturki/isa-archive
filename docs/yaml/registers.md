# Register files

Declare register files under `state.registers` in the [ISA](isa.md) manifest. Each file has its own
width and count.

```yaml
state:
  registers:
    - name: gpr             # architectural name, used by schema fields
      width: 32             # bits per register
      count: 32
      zero_register: 0      # optional: this index always reads 0
      canonical_prefix: x   # registers named x0..x31 (default: first letter)
      type: i32             # element type (optional, see below)
      aliases:              # ABI names (optional)
        zero: 0
        ra: 1
        sp: 2
        a0: 10
```

| Field | Meaning |
|---|---|
| `name` | The name that schema fields refer to |
| `width` | Bits per register |
| `count` | Number of registers |
| `zero_register` | The index of a register that always reads 0 |
| `canonical_prefix` | The prefix for register names. The default is the first letter of `name`. |
| `type` | The element type |
| `shape` | The dimensions of a vector or a tile |
| `attributes` | Metadata stored beside each register |
| `aliases` | ABI names for registers |

## `aliases`

Names such as `sp`, `ra`, and `zero` come only from this field. If an ISA has no `sp` alias, its
generated code has no stack pointer, which suits many accelerators. To compile C, declare at least
`zero`, `ra`, and `sp`. The coverage report lists the ones you're missing.

## `type`

The type can be:

- a built-in scalar, such as `i32` or `f32`. A file typed `f32` or `f64` gets floating-point
  arithmetic, loads, and stores.
- a [`ScalarType`](types.md#scalartype) that you declared, such as an 8-bit float
- an [Operand](types.md#operand), if the registers hold structured values. The compiler treats these
  registers as plain bits.

If you leave it out, the registers hold integers of the declared width.

## `shape`

With a `shape`, each register is an array of `type` elements. `width` must equal the element width
multiplied by the number of elements.

```yaml
- { name: vec,  width: 128, count: 16, type: i32,      shape: [4] }     # 4-lane vector
- { name: tile, width: 512, count: 8,  type: fp8_e4m3, shape: [8, 8] }  # 8x8 tile
```

A behavior reads and writes elements as `vd[i]` or `td[i][j]`, usually in a loop:
`for i in range(4): vd[i] = vs1[i] + vs2[i]`.

QEMU stores the file as an array. The compiler supports one-dimensional files as vector types such as
`v4i32`. It recognizes two loops: element-by-element arithmetic, and a load or store of consecutive
elements. Tiles with two or more dimensions run only in the simulator.
[`npu-probe`](../../examples/npu-probe/README.md) has examples of both.

## `attributes`

An attribute stores extra state for each register, such as a tile's layout or a valid flag:

```yaml
- name: tile
  width: 512
  count: 8
  type: fp8_e4m3
  shape: [8, 8]
  attributes:
    - { name: layout, width: 3 }
    - { name: valid,  width: 1 }
```

```yaml
behavior: "td.valid = 1"            # write an attribute
behavior: "td.layout = ts.layout"  # read and write
```

QEMU keeps each attribute in an array indexed by register number. The compiler doesn't select
instructions that use attributes.

## Widths and targets

The simulator can hold a register of any width. Arithmetic in a behavior works on files up to 64 bits
wide and on files that are exactly 128 bits wide. See
[how QEMU stores register files](../targets/qemu/README.md#how-register-files-are-stored).

The compiler can use a file if it holds floats, matches `xlen`, or is a one-dimensional vector.
Instructions that use any other file run only in the simulator. See
[register files and the compiler](../targets/compiler/README.md#register-files-and-the-compiler).

These declarations come from the examples, shortened:

```yaml
# examples/tutorial/pico32-part4: one integer file with ABI aliases
- { name: gpr, width: 32, count: 32, zero_register: 0, canonical_prefix: r,
    aliases: { zero: 0, ra: 1, sp: 2, a0: 10, ... } }

# examples/tutorial/pico32-part4/fp: integer and single-precision float
- { name: gpr, width: 32, count: 32, zero_register: 0 }
- { name: fpr, width: 32, count: 32, type: f32 }

# examples/npu-probe: 128-bit vectors and 1-bit predicates
- { name: gpr,  width: 32,  count: 16 }
- { name: vreg, width: 128, count: 16 }
- { name: preg, width: 1,   count: 8 }
```

## Limitations

See [what register files can't do yet](../limitations.md#registers-and-state).
