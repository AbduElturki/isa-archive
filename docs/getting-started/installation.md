# Installation

ISA-Archive is a Python command-line tool. It needs Python 3.12 or later and
[uv](https://github.com/astral-sh/uv), which can download Python for you.

```sh
git clone https://github.com/abduelturki/isa-archive.git
cd isa-archive
uv run isa-archive --help
```

The first `uv run` installs the dependencies.

To check the installation, validate a bundled example:

```sh
$ uv run isa-archive parse examples/tutorial/pico32-part4/isa.yaml
Validated examples/tutorial/pico32-part4/isa.yaml
  [pico32]  pico32 v0.4  xlen=32  8 schemas  13 instructions  0 operands  0 CSRs
```

> These docs write commands as `isa-archive ...`. If the package isn't installed in your
> environment, run them from the repository root as `uv run isa-archive ...`.

## Optional tools

You can generate source code with the installation above. Some outputs need more:

| To | Install | Cost |
|---|---|---|
| Build the QEMU simulator | `git`, `meson`, `ninja` | About 15 minutes and 2 GB of disk |
| Build the LLVM compiler | `git`, `cmake`, `ninja` | About 40 to 60 minutes and 25 GB of disk |
| Generate PDF manuals | The `pdf` extra: `uv sync --extra pdf` | WeasyPrint and its native libraries |
| Use `--clang-format` | `clang-format` | |

On macOS, run `brew install meson ninja cmake`. On Debian or Ubuntu, run
`apt install meson ninja-build cmake build-essential`.

You don't need the build tools until the [tutorial](../../examples/tutorial/README.md) asks for them.
