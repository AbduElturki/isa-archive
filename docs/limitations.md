# Limitations

This page lists what you can't express yet, and what each target can't generate.

If a manifest asks for something that a target can't model, you get an error, a warning, or an entry
in `COMPILER_COVERAGE.md`. An instruction that the compiler can't select still runs in the simulator.

## What is tested

- On every pull request, CI builds the generated QEMU for pico32 and runs `fib(10)` on it.
- Every night, CI builds the generated `clang` for pico32, compiles the same program, and runs it.
- For other targets and ISAs, the tests check the generated source but don't build a toolchain.

## The tool

### Behavior language

- The only control flow is `if`, `elif`, `else`, and `for ... in range(...)`. There is no `while`.
- A [`BehaviorFunc`](yaml/behavior.md#reusable-functions) that returns a value has one `return`, at the
  end. You can't call it inside a larger expression, such as `f(a) + 1` or `f(g(a))`, and it can't be
  recursive.
- You can't choose a floating-point rounding mode or write atomic memory operations.
- One memory access is 8, 16, 32, or 64 bits. For a wider value, use several accesses.

An unsupported statement stops generation with an error that names the instruction:

  ```
  Error: pico32: QEMU generation failed for 1 instruction(s):
    - instruction 'WEIRD': Unsupported syntax in behavior: 'while x: ...'
  ```

### Instruction encodings

- All instructions in an ISA have the same length. A mix of 16-bit and 32-bit instructions fails
  with `mixed instruction widths [16, 32] are not supported`.
- An instruction can have up to 512 bits.
- A behavior can use a field of up to 64 bits as a value.
- The loader doesn't check that the width of a [split immediate](yaml/schemas.md#split-immediates)
  matches its name.

### Registers and state

- **Vector operations.** The compiler doesn't generate reductions, shuffles, lane inserts or
  extracts, masked operations, or a broadcast of one value to every lane.
- **Small floats.** Elements such as an 8-bit float can be loaded, stored, and copied, but not used in
  arithmetic.
- **Variable-length vectors.** A register's shape is fixed, so you can't describe ISAs such as Arm SVE
  or RISC-V V, or tiles whose size changes at run time.
- **Overlapping registers.** You can't describe register pairs or views of part of a register, such
  as `AL` within `EAX` on x86.
- **Banked registers.** You can't give a processor mode its own copy of a register.
- **Register subsets.** You can't restrict an instruction to some of the registers in a file.
- **Vectors in function calls.** The calling convention doesn't pass vectors in registers.
- **Special registers.** The only kind is a register that always reads 0.

### ISA and machine model

- `xlen` is 8, 16, 32, 64, or 128.
- Addresses in QEMU have at most 64 bits, even when `xlen` is 128.
- The machine has three device types: a UART, a power switch, and an interrupt source. To add another
  device, edit the generated `virt.c`.
- There is no interrupt controller and there are no interrupt priorities.

### Compiler roles and coverage

- ISA-Archive infers roles from behaviors with a single ALU operation, load, store, comparison,
  branch, or jump. Other behaviors are listed as custom-lowered.
- If two instructions claim one role, the first one gets it, and the report lists the conflict.

### Micro-architecture

- Of the block fields, only `count` changes the generated SystemVerilog. `latency` and `pipelined`
  don't.
- CSRs that you declare in a uArch manifest are validated but not generated.
- QEMU and the compiler's scheduling model don't use the uArch manifest.

## Targets

### QEMU emulator

- Behaviors can do arithmetic on registers up to 64 bits wide and on registers of exactly 128 bits.
  Other wide registers can only hold state, unless you give them a [shape](yaml/registers.md#shape).
- There is no arithmetic on `f16`, `bf16`, or `f128`.
- `mem*[...]` always means system memory. You can't describe a separate scratchpad.
- The simulator doesn't model cycles, caches, or pipelines.

### LLVM compiler

- The C that you can compile depends on your instructions. Without a multiply, a shift, or a bitwise
  AND, C code that needs one fails to compile or link. See the
  [coverage report](targets/compiler/roles-and-coverage.md#read-the-coverage-report).
- Accumulator and stack machines don't fit LLVM's register allocation. Use `profile: kernel-only`.
- Floating point covers arithmetic, loads, stores, and function calls. It doesn't cover conversions,
  comparisons, or floating-point constants.
- Addresses other than `base + immediate` and `base + register` aren't selected.
- Instructions that use a register file with no register class are left out, with a warning.
- There is no LLVM disassembler. The [C++ ISA headers](#c-isa-headers) decode instructions instead.
- The generated C++ is written for LLVM 18.1.8. Other major versions probably need changes.
- Compiled programs link only if your immediates use
  [positions that a linker knows](targets/compiler/build-and-use.md#linking).

### Assembler

- It assembles one source file into one program. It has no object files, no symbols shared between
  files, and no libraries.
- It has no macros and no expressions.

### C++ ISA headers

- They describe instructions but don't execute them. A `behavior:` is included as a string.
- You supply the headers that your custom element types name.

### C and Rust intrinsics

- Instructions with floating-point or vector operands are skipped, and a message says so.
- Immediates for memory offsets and branch targets are plain integers. Check the inline assembly
  before you use those wrappers.
- A struct wider than the standard C types has a comment about its packing.

### SystemVerilog RTL

- Without `--uarch`, you get only `{isa}_operands.sv`.
- Memory instructions drive request and response signals. You connect them to a bus.
- Instructions that use CSRs, traps, vector elements, or register attributes get a placeholder
  comment instead of logic.

### Reference manuals

- A PDF of a large ISA takes noticeably longer to generate than HTML.
- The manual shows behaviors as you wrote them, and has no table of register files.
