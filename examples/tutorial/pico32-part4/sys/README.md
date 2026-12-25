# pico32sys: control registers, traps, and interrupts

This extension adds six control registers and five system instructions to pico32 with
`extends: ../isa.yaml`. It declares no register file, so it inherits pico32's registers, ABI, and
object format.

## Control registers

| CSR | Address | Purpose |
|---|---|---|
| `cycle` | 0xC00 | Cycle counter, read-only |
| `instret` | 0xC02 | Count of completed instructions, read-only |
| `mstatus` | 0x300 | Machine status, with fields `mie`, `mpie`, and `mpp` |
| `mtvec` | 0x305 | Address of the trap handler |
| `mepc` | 0x341 | Program counter saved by a trap |
| `mcause` | 0x342 | Cause of the trap, with fields `code` and `interrupt` |

They appear in the QEMU CPU state, the C and Rust headers, and the reference manual.

## Instructions

A `trap:` block in `isa.yaml` says which CSRs hold the handler's address, the saved program counter,
and the cause. The instructions share the opcode `SYSTEM` (0x73):

| Instruction | Behavior | Effect |
|---|---|---|
| `ECALL` | `trap(ecall_m)` | Enters the trap handler |
| `MRET` | `trap_return()` | Returns from it |
| `CSRW_TVEC` | `rd = csr.mtvec; csr.mtvec = rs1` | Sets the handler's address and returns the old one |
| `CSRR_CAUSE` | `rd = csr.mcause` | Reads the cause |
| `CSRR_MIE` | `rd = zext(csr.mstatus.mie)` | Reads one field of `mstatus` |

## Try it

Run these commands from this directory. The second one prints the C code for `ECALL`:

```sh
uv run isa-archive generate -i isa.yaml -t qemu-isa -o build/sys-qemu
grep -A6 'HELPER(ecall)' build/sys-qemu/pico32sys_helpers.c
uv run isa-archive generate -i isa.yaml -t docs     -o build/sys-docs
```

## Interrupts

Hardware interrupts use the same CSRs. The machine has an `irq_test` device that raises an interrupt
when a program writes to it.

[`programs/irq.c`](programs/irq.c) sets a handler, enables interrupts, and raises one. It exits with
status 0 if the handler ran. The comment at the top of the file has the commands to build and run it.

## Limitations

- `mtvec` works in direct mode only, so every trap goes to one handler. There are no interrupt
  priorities.
- Each instruction accesses a fixed CSR. You can't write a general `csrrw` that takes the CSR number
  as an operand.
- The compiler doesn't select these instructions. To use them from C, write inline assembly.
