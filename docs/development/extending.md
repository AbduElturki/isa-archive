# Extend the tool

This page covers four common changes. Each section lists the files to edit and names existing code to
copy. Read [Architecture](architecture.md) first, and keep the
[core invariants](README.md#core-invariants).

Paths are relative to `src/isa_archive/`.

## Add a generation target

A target is a generator that you can run with `-t <name>`. Copy `generators/cpp_isa.py`, which is
self-contained.

1. Write `generate_foo(registry, output_dir, *, clang_format=False)` in `generators/foo.py`.
   - Loop over `registry.isas.values()`.
   - If you need instruction semantics, use a [language backend](#add-a-language-backend).
   - Write files with `make_renderer` and `write_generated` from `generators/base.py`.
2. Put the templates in `generators/templates/foo/`.
3. In `generators/targets.py`, import the function and add an entry to `_TARGETS`.
   - For sub-targets, give the generator a `components=` filter and list the names in `PARENTS`.
   - If `-t all` should run the target, add it to `ALL_TARGETS`.
4. Add tests in `tests/` and a page in [`docs/targets/`](../targets/README.md).

You don't need to edit the CLI. `generate -t` and `build` both read `TARGET_NAMES`.

## Add a manifest kind

Copy `Project` for a build setting, or `ScalarType` for something that backends use.

1. In `models/foo.py`, write a `ManifestBase` subclass with `kind: Literal["Foo"]` and a `StrictModel`
   spec. Export it from `models/__init__.py`.
2. In `compiler/loader.py`, add `"Foo": Foo` to the mapping in `load_manifest`.
3. Store it in `ISARegistry.add()`. If it isn't part of an ISA, give it its own loader, as
   `load_project` does.
4. Check it in `ISARegistry.validate()`. An error names the manifest and its file.
5. If an extension should inherit it, add it to the `extends` handling in `load_isa`.

## Add a behavior DSL construct

Use these steps for a new operator, built-in, or namespace. Read
[The behavior IR](behavior-ir.md) first. To see a complete example, search for `csr_ref`, `trap`, or
`reg_element_access`.

1. In `compiler/behavior.py`, add a method that recognizes the construct and a case in `get_width`.
   If the construct affects the whole instruction, set a flag such as `modifies_pc`.
2. In `compiler/backends/`, add or extend the `visit_<NodeType>` method in `qemu_c.py` and
   `verilog.py`. If the code is the same in both, put it in `base.py`.
3. In `llvm_dag.py`, return a pattern, or return `custom` if there isn't one.
4. If a backend needs more data, such as CSR fields, add a builder in `compiler/utils.py` and pass its
   result from the generator.
5. If a backend can't support the construct, make it check `uses_sys` or `uses_structured`. It must
   then emit a comment or a warning, not wrong code.
6. Test the analysis in `tests/test_behavior.py`, and test each backend's output.

## Add a language backend

A backend translates a `BehaviorIR` into one language. Copy `compiler/backends/verilog.py`.

1. In `compiler/backends/foo.py`, write a subclass of `_BackendBase`. Add a `visit_<NodeType>` method
   for each form that differs from the base class. A node with no method raises an error.
2. Call it from a generator: `FooBackend(isa_reg.behavior_ir(instr)).translate(...)`.
3. Test it with `BehaviorIR` objects that you build in the test.
