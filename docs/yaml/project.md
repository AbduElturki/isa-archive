# Project

A `Project` manifest lists your ISAs and the outputs to generate from them. `isa-archive build` reads
it and writes each output to its own path. You can send QEMU files to a QEMU fork and C++ headers to
a model's include directory with one command.

```yaml
apiVersion: isa-archive/v1
kind: Project
metadata:
  name: pico32-soc
spec:
  isas:  [ isa.yaml ]          # one or more ISA manifests (relative to this file)
  uarch: [ uarch.yaml ]        # optional uArch manifests
  generate:
    - { target: qemu,          output: build/qemu }     # full QEMU source tree
    - { target: llvm-tablegen, output: build/llvm-td }  # just the *.td files
    - { target: cpp-isa,       output: build/model, clang_format: true }
    - { target: docs-html,     output: build/docs }
    - { target: qemu-machine,  output: build/board, on_exist: skip }
```

## `spec` fields

| Field | Meaning |
|---|---|
| `isas` | Paths to ISA manifests, relative to the project file. If a listed ISA extends a base that isn't listed, only the listed ISA is generated. |
| `uarch` | Optional paths to uArch manifests |
| `generate` | The outputs to generate |

Each entry in `generate` has these keys:

| Key | Default | Meaning |
|---|---|---|
| `target` | Required | A target or sub-target name |
| `output` | Required | The output directory, relative to the project file |
| `on_exist` | `overwrite` | What to do if the directory already has files: `overwrite`, `skip`, or `error` |
| `clang_format` | `false` | Run `clang-format` on generated C and C++. It must be on your `PATH`. |
| `strict` | `false` | For LLVM, fail if a required compiler role is missing |
| `format` | `md` | For the `docs` target: `md`, `html`, `pdf`, or `all` |

## Targets and sub-targets

A parent target generates everything. A sub-target generates one part. `generate -t` accepts the same
names.

| Parent | Sub-targets |
|---|---|
| `qemu` | `qemu-isa`, `qemu-machine`, `qemu-build` |
| `llvm` | `llvm-tablegen`, `llvm-backend`, `llvm-mc` |
| `docs` | `docs-md`, `docs-html`, `docs-pdf` |
| `verilog`, `c`, `rust`, `asm`, `cpp-isa` | None |

The [CLI reference](../cli.md#targets) says what each one writes.

## Commands

```sh
isa-archive build project.yaml                  # generate everything configured
isa-archive build project.yaml --only qemu      # just one (repeatable / comma-list)
isa-archive parse project.yaml                  # validate the project + its manifests
```

[`examples/tutorial/pico32-part4/project.yaml`](../../examples/tutorial/pico32-part4/project.yaml) is
a project that you can run.
