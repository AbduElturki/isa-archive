# SystemVerilog

```sh
isa-archive generate --isa examples/tutorial/pico32-part4/isa.yaml \
    --uarch examples/tutorial/pico32-part4/uarch.yaml -t verilog -o build/rtl
```

This target generates a hardware skeleton from your ISA and a [uArch manifest](../../yaml/uarch.md).
Each block becomes a module that decodes an instruction and computes its result. The logic comes from
the same `behavior:` lines as the simulator.

The output isn't a finished CPU. Use it to explore an architecture, to estimate area and timing, or
to start an implementation. You add the pipeline registers, hazard logic, and memory interface.

## Generated files

| File | Contents |
|---|---|
| `{isa}_operands.sv` | Packed structs for your [Operands](../../yaml/types.md#operand). You get this file even without `--uarch`. |
| `{uarch}_{block}.sv` | One combinational module per block |
| `{uarch}_top.sv` | A top module that instantiates the blocks |

## Block modules

This is part of the interface of the ALU in the example above:

```systemverilog
module pico32_tiny_IntegerALU #(
    parameter int XLEN = 32
) (
    input  logic [31:0] instruction,
    input  logic [31:0] rs1_val,
    input  logic [31:0] rs2_val,
    input  logic [31:0] pc,
    output logic [31:0] rd_val,
    output logic        pc_we,
    output logic [XLEN-1:0] pc_next,
    output logic        mem_req,
    ...
);
```

```mermaid
flowchart LR
    I["instruction word"] --> DEC["decode"]
    DEC --> R["route by exec_type to handles"]
    R --> M["{Block} module<br/><i>datapath from behavior:</i>"]
    M --> O["outputs<br/>rd_val · pc_we · pc_next · mem_req"]
```

A block implements every instruction whose `exec_type` is in its `handles` list. See
[how instructions reach blocks](../../yaml/uarch.md#how-instructions-reach-blocks).

## Limitations

See [the limits of the SystemVerilog target](../../limitations.md#systemverilog-rtl).
