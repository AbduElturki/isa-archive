# The manifest format

You describe an ISA in YAML manifests. Every manifest has the same envelope:

```yaml
apiVersion: isa-archive/v1
kind: ISA | Schema | Instruction | Operand | Enum | Constant | ScalarType | BehaviorFunc | uArch
metadata:
  name: <unique name>
  description: <optional, shows up in generated manuals>
spec:
  # ...kind-specific fields...
```

One file can hold several manifests, separated by `---`.

## Kinds

| Kind | Declares | Reference |
|---|---|---|
| `ISA` | The root: data width, registers, CSRs, ABI, machine, and target identity | [isa.md](isa.md), [registers.md](registers.md) |
| `Schema` | One instruction bit layout, shared by many instructions | [schemas.md](schemas.md) |
| `Instruction` | One operation: a schema, fixed field values, and a behavior | [instructions.md](instructions.md), [behavior.md](behavior.md) |
| `Operand` | A structured value with named bit fields | [types.md](types.md) |
| `Enum` | Named values for a field, such as `F3_BRANCH.BEQ` | [types.md](types.md) |
| `Constant` | A named number, such as `opcode: STORE` | [types.md](types.md) |
| `ScalarType` | A custom element type for a register file, such as an 8-bit float | [types.md](types.md) |
| `BehaviorFunc` | A typed function that you can call from any `behavior:` | [behavior.md](behavior.md#reusable-functions) |
| `uArch` | A micro-architecture that implements the ISA, for `-t verilog` | [uarch.md](uarch.md) |
| `Project` | A build configuration for `isa-archive build` | [project.md](project.md) |

## Validation

An unknown key is an error, so a typo can't change your architecture without you noticing:

```
$ isa-archive parse bad.yaml
Error: 1 validation error for ISA
spec.byte_oder
  Extra inputs are not permitted [type=extra_forbidden, input_value='big', input_type=str]
```

`isa-archive parse` also checks these rules:

- Fields stay inside the schema's length and don't overlap.
- Register fields are wide enough to address every register in their file.
- No two instructions have the same fixed encoding.
- Every schema, enum, constant, and register file that you refer to exists.
- Both sides of an assignment in a behavior have compatible bit widths.

## Split an ISA across files with `includes:`

The ISA manifest lists the other files as glob patterns, relative to its own location:

```yaml
spec:
  includes:
    - "schemas.yaml"
    - "constants.yaml"
    - "instructions/*.yaml"
```

This is the layout of `examples/tutorial/pico32-part4/`, without its extension directories:

```
pico32-part4/
  isa.yaml              # the ISA root
  schemas.yaml          # all the bit layouts
  constants.yaml        # opcodes, enums
  instructions/
    alu.yaml
    memory.yaml
    control.yaml
```

## Build on another ISA with `extends:`

An ISA can inherit from a base and add to it:

```yaml
# examples/tutorial/pico32-part4/mul/isa.yaml: the MUL extension
spec:
  version: "0.4"
  extends: "../isa.yaml"
  includes:
    - "instructions.yaml"     # adds MUL
```

The extension gets the base's registers, schemas, constants, and instructions. If both define the
same name, the extension's definition wins, so an extension can also redefine a base instruction.
Generate from the extension's `isa.yaml` to get the combined ISA.

Register files are all or nothing. An extension that declares any register file replaces the base's
whole list, so it must repeat the files that it keeps.

[Part 4 of the tutorial](../../examples/tutorial/pico32-part4/README.md) builds an extension.
