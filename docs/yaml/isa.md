# ISA

The `ISA` manifest is the root of a project:

```yaml
apiVersion: isa-archive/v1
kind: ISA
metadata:
  name: my-isa
spec:
  version: "1.0"
  xlen: 32                  # data width: PC, pointers, primary registers
  byte_order: little        # or big
  extends: ../base/isa.yaml # optional: inherit another ISA
  includes: ["*.yaml"]      # globs for the other manifests

  state:
    registers: [...]        # register files
    csrs: [...]             # control/status registers

  abi: {...}                # calling convention (optional)
  machine: {...}            # QEMU machine layout (optional)
  compiler: {...}           # target profile (optional)

  # object-format identity (optional, for the LLVM backend)
  triple_arch: riscv32
  elf_machine: 243
  nop_encoding: "00000013"
  elf_relocations: {...}
```

Only `version` is required.

## `xlen` and `byte_order`

`xlen` is the data width in bits. It sets the width of the program counter, addresses, and the main
integer registers. It can be 8, 16, 32, 64, or 128, and the default is 32. The width of an
instruction is separate, and comes from the [schemas](schemas.md). An ISA with 16-bit data can have
32-bit instructions.

Some widths have extra rules in QEMU:

- **8 and 16.** QEMU emulates these over a 32-bit word and masks the program counter and addresses.
  Your `machine:` layout must fit in the small address space, or generation fails.
- **128.** Registers and arithmetic are 128 bits wide, but the program counter and addresses are
  64 bits.

`byte_order` is `little` (the default) or `big`. It applies to QEMU, the LLVM data layout, and the
encodings that the tools emit.

`asm_comment` sets the comment marker in the generated LLVM assembler. The default is `"#"`.

## `state.registers`

```yaml
state:
  registers:
    - name: gpr             # architectural name, used by schema fields
      width: 32             # bits per register
      count: 32
      zero_register: 0      # optional: this index always reads 0
      canonical_prefix: x   # registers named x0..x31 (default: first letter)
      type: i32             # element type (optional)
      aliases: { zero: 0, ra: 1, sp: 2, a0: 10 }   # ABI names
```

You can declare several register files, such as integer, floating point, vector, and predicate. The
[register file reference](registers.md) covers element types, vectors, tiles, and attributes.

`aliases` are the only source of names such as `sp`, `ra`, and `zero`. ISA-Archive doesn't guess them
from register numbers.

## `state.csrs`

```yaml
state:
  csrs:
    - name: mstatus
      address: 0x300
      width: 32
      reset_value: 0
      fields:
        - { name: mie, start: 3, end: 3, access: rw, description: "Interrupt enable" }
        - { name: mpp, start: 11, end: 12, access: ro }
```

`access` is `rw`, `ro`, or `wo`. Each CSR becomes state in the QEMU model, constants in the C and
Rust headers, and a table in the manual. Behaviors use CSRs through
[`csr.<name>`](behavior.md#csrs-and-traps).

## `trap`

A `trap:` block says which CSRs take part in a trap. You need it to use `trap()` and `trap_return()`
in a [behavior](behavior.md#csrs-and-traps).

```yaml
spec:
  trap:
    vector_csr: mtvec     # PC jumps here on a trap (direct mode: base & ~0x3)
    epc_csr:    mepc      # the trapping PC is saved here
    cause_csr:  mcause    # receives the cause code
    status_csr: mstatus   # optional; mie→mpie saved on trap, restored on return
    causes:               # named cause codes for trap(<name>)
      ecall_m: 11
      illegal: 2
```

On `trap(cause)`, the generated QEMU CPU does the following:

1. Saves the program counter in `epc_csr`.
2. Writes the cause to `cause_csr`.
3. If you set `status_csr`, copies its `mie` field to `mpie` and clears `mie`.
4. Jumps to the address in `vector_csr`.

`trap_return()` restores the program counter from `epc_csr`, and restores `mie` from `mpie`.

If the ISA has a `trap:` block, hardware interrupts and CPU exceptions use the same CSRs. For a
working example, see [`pico32-part4/sys`](../../examples/tutorial/pico32-part4/sys/README.md).

## `abi`

The calling convention for the LLVM backend:

```yaml
abi:
  stack_alignment: 16
  arg_registers:    [a0, a1, a2, a3]
  ret_registers:    [a0, a1]
  callee_saved:     [ra, sp, s0, s1]
  frame_pointer:    s0
  fp_arg_registers: [fa0, fa1]    # hard-float ABI, if you have a float file
  fp_ret_registers: [fa0]
```

Every name is an alias from a register file. If you leave out the block or part of it, ISA-Archive
infers the convention from alias names:

| Part | Inferred from |
|---|---|
| Argument registers | `a0`, `a1`, and so on |
| Return registers | The first two argument registers |
| Callee-saved registers | `s0`, `s1`, and so on, and `ra`, `sp`, `gp`, `tp` |
| Frame pointer | `s0` |

The floating-point lists are never inferred.

## `machine`

The board that QEMU emulates:

```yaml
machine:
  ram_base: 0x80000000
  ram_size: 0x08000000          # 128 MiB
  reset_vector: 0x80000000      # default: ram_base
  qemu:
    devices:
      - { name: uart,     type: ns16550,     base: 0x10000000, irq: 10 }
      - { name: poweroff, type: sifive_test, base: 0x00100000 }
```

This block becomes `hw/{isa}/virt.c`. Three device types are available:

| Type | What it does |
|---|---|
| `ns16550` | A UART. Store a byte at its base address to print it on the console. |
| `sifive_test` | A power switch. Store `0x5555` to exit with status 0, or `0x3333` to exit with a failure. |
| `irq_test` | An interrupt source. Store a nonzero value to raise the CPU's interrupt line, and 0 to lower it. |

[Part 1 of the tutorial](../../examples/tutorial/pico32-part1/README.md) uses the UART and the power
switch.

## `compiler`

The target profile says what the generated compiler is for. The coverage report uses it to decide
whether the backend is complete:

```yaml
compiler:
  profile: c-baremetal    # default
  # profile: kernel-only
  # profile: custom
  # requires: [alu_rr.add, mem.load32]   # only with custom
```

| Profile | Requires |
|---|---|
| `c-baremetal` (the default) | Everything that freestanding C needs, including the `zero`, `ra`, and `sp` aliases |
| `kernel-only` | Nothing. Use it for accelerators with no stack, such as `examples/npu-probe`. |
| `custom` | The roles that you list in `requires:` |

See [target profiles](../targets/compiler/README.md#target-profiles).

## Object format

These fields tell the LLVM backend how to label the object files that it writes:

```yaml
triple_arch: riscv32        # LLVM triple to register under
elf_machine: 243            # ELF e_machine (243 = EM_RISCV)
nop_encoding: "00000013"    # your NOP, as hex (emitted in your byte order)
elf_relocations:            # optional: fixup → relocation name overrides
  jal:    R_RISCV_JAL
  branch: R_RISCV_BRANCH
  hi20:   R_RISCV_HI20
  lo12_i: R_RISCV_LO12_I
```

A linker can only patch addresses into bit positions that it already knows. If your immediate fields
sit where an existing architecture puts them, you can register under that architecture's triple and
use its linker. The [tutorial's pico32](../../examples/tutorial/README.md) does this with `riscv32`.
Read [linking](../targets/compiler/build-and-use.md#linking) before you design your encodings.

## Limitations

See [the limits of the ISA and machine model](../limitations.md#isa-and-machine-model).
