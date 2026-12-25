# Contributing to ISA-Archive

If the code is new to you, read [the architecture page](docs/development/architecture.md) first.
[Extending the tool](docs/development/extending.md) then shows which files to touch to add a target,
a manifest kind, a behavior construct, or a backend.

## Set up

The project uses [uv](https://github.com/astral-sh/uv).

```bash
uv sync                     # install dependencies
uv run isa-archive --help   # run the CLI
uv run pytest               # run the tests
```

## Rules for every change

1. **Don't hardcode register names.** `rd`, `rs1`, and `sp` are names that a manifest chooses.
   Resolve them through the `ISARegistry` and its `register_map`.
2. **Derive semantics from `behavior:`.** Get the parsed form from `ISARegistry.behavior_ir()` and
   translate it with a backend in `src/isa_archive/compiler/backends/`. Don't write an
   instruction's semantics by hand for one target.
3. **Keep widths strict.** `validate_ir` rejects a mismatched assignment, such as a 64-bit value into
   a 32-bit register. Don't add a backend that truncates without an error.
4. **Read the schema.** Look up an instruction's `Schema` to find its opcode and operand fields.
   Don't assume a format.
5. **Test it.** Every feature and every fix adds or updates a test in `tests/`. If you add a
   validation rule, also test a manifest that breaks it. `tests/test_registry.py` has examples.
6. **Keep generated output stable.** If a change isn't meant to alter the output, prove it. Generate
   the examples before and after your change, then compare the two directories with `diff -rq`.

Run `uv run pytest` before you open a pull request.

## Change the documentation

Everything in `docs/` is for people who use the tool, except `docs/development/`, which is for
contributors.

- Run every command that you document, and paste its real output.
- Keep the tutorial and its snapshots in `examples/tutorial/pico32-part*/` in step. The tests parse
  the snapshots, but they don't compare them with the text.
- Describe what works today. Don't use internal plan names, "phase N", or "tier N". A test rejects
  them.
- Keep build commands the same as the scripts in `examples/tutorial/scripts/`.

## License

- The tool is licensed under the GNU GPLv3.
- Users own the output that they generate. It is provided "as is", without warranty of any kind.
