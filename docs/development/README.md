# Developer docs

These pages are for people who change ISA-Archive itself. If you're writing an ISA, use the
[manifest reference](../yaml/README.md).

- [Architecture](architecture.md) follows a manifest from YAML to generated files.
- [The behavior IR](behavior-ir.md) explains how a `behavior:` string is parsed and translated.
- [Extend the tool](extending.md) shows how to add a target, a manifest kind, a behavior construct, or
  a backend.

## Set up

```bash
uv sync                       # install deps + the package (editable)
uv run isa-archive --help     # the CLI
uv run pytest -q              # the full test suite
```

## Core invariants

Every change keeps these rules. [CONTRIBUTING.md](../../CONTRIBUTING.md) says how to check them.

- **Semantics have one source.** Every backend translates the `behavior:` string through
  [`BehaviorIR`](behavior-ir.md). No target has its own handwritten semantics.
- **Names come from manifests.** Don't hardcode register names, opcodes, or ABI registers.
- **The schema defines the encoding.** Look up an instruction's `Schema` to find its fields.
- **Models reject unknown keys.** Every manifest model derives from `StrictModel`, which sets
  `extra="forbid"`.
- **Every feature and fix has a test.**
- **Generated output is stable.** If a change isn't meant to alter the output, the examples must
  generate byte-identical files before and after it.
