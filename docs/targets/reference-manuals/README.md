# Reference manuals

```sh
isa-archive generate --isa my-isa/isa.yaml -t docs -o build/manual            # Markdown
isa-archive generate --isa my-isa/isa.yaml -t docs -f html -o build/manual   # HTML
isa-archive generate --isa my-isa/isa.yaml -t docs -f pdf  -o build/manual   # PDF
isa-archive generate --isa my-isa/isa.yaml -t docs -f all  -o build/manual   # all three
```

| Format | File | Needs |
|---|---|---|
| `md` (the default) | `{isa}_reference.md` | |
| `html` | `{isa}_reference.html` | |
| `pdf` | `{isa}_reference.pdf` | The `pdf` extra: `uv sync --extra pdf` |
| `all` | All three | The `pdf` extra |

If the extra isn't installed, the PDF is skipped with a warning.

You can also name the format as a target: `-t docs-md`, `-t docs-html`, or `-t docs-pdf`. Use these
names in a [Project](../../yaml/project.md) manifest.

## Contents

- **Instructions:** the schema, fixed values, and behavior of each one
- **Schemas:** the bit range of each field
- **Operands:** the name, width, and description of each one
- **CSRs:** addresses, reset values, and fields with their access modes
- **Constants and enums:** names and values

Descriptions come from `metadata.description` in schemas and operands, and from `description` on CSR
fields. The manual doesn't show the descriptions of instructions or a table of register files.

## Preview the examples

```sh
bash examples/view-docs.sh
```

This script generates the HTML manuals for pico32 and npu-probe and serves them at
`http://localhost:8000`. To use another port, pass it as an argument.

## Limitations

See [the limits of the manuals](../../limitations.md#reference-manuals).
