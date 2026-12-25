# uArch

An ISA says what instructions do. A `uArch` manifest describes hardware that runs them: the
functional blocks, how many of each, and their latencies. It is a separate manifest, so one ISA can
have several.

The [Verilog target](../targets/verilog/README.md) generates modules from it, and the
[C++ headers](../targets/cpp-isa/README.md) include its latencies.

```yaml
apiVersion: isa-archive/v1
kind: uArch
metadata:
  name: pico32-tiny
  description: A single-issue in-order pipeline
spec:
  isa: pico32                 # the ISA this implements (by metadata.name)

  blocks:
    - name: IntegerALU
      count: 1                # how many of these units exist
      latency: 1              # cycles
      pipelined: true         # can accept a new op every cycle
      handles:                # the exec_type tags that run here
        - alu_int
        - alu_branch
        - alu_jump
    - name: LoadStoreUnit
      count: 1
      latency: 2
      pipelined: true
      handles: [mem_load, mem_store]

  state:                      # implementation-only CSRs (such as cycle counters)
    csrs:
      - name: mcycle_impl
        address: 0xB00
        width: 64
        fields:
          - { name: count, start: 0, end: 63, access: rw }
```

| Block field | Default | Meaning |
|---|---|---|
| `name` | Required | The block's name, which becomes part of its module name |
| `count` | Required | How many of these units exist |
| `latency` | 1 | Cycles from input to result |
| `pipelined` | `true` | Whether the unit accepts a new operation every cycle |
| `handles` | Empty | The `exec_type` tags that the block implements |

## How instructions reach blocks

A block implements every instruction whose `exec_type` is in its `handles` list:

```yaml
# in the ISA:           # in the uArch:
spec:                   blocks:
  exec_type: alu_int      - name: IntegerALU
  ...                       handles: [alu_int]
```

```mermaid
flowchart LR
    A["alu_int"] --> IALU["IntegerALU<br/><i>handles: alu_int, alu_branch, alu_jump</i>"]
    AB["alu_branch"] --> IALU
    AJ["alu_jump"] --> IALU
    ML["mem_load"] --> LSU["LoadStoreUnit<br/><i>handles: mem_load, mem_store</i>"]
    MS["mem_store"] --> LSU
```

## Several implementations of one ISA

To describe a second core, write another `uArch` manifest with the same `isa:` and different blocks.
One core might have a single ALU, and another might have `count: 2` and a multiplier with
`latency: 4`.

The tutorial includes
[`pico32-part4/uarch.yaml`](../../examples/tutorial/pico32-part4/uarch.yaml), a smaller version of the
manifest above. To generate SystemVerilog from it, run:

```sh
isa-archive generate --isa examples/tutorial/pico32-part4/isa.yaml \
    --uarch examples/tutorial/pico32-part4/uarch.yaml -t verilog -o build/rtl
```

## Limitations

See [the limits of the uArch model](../limitations.md#micro-architecture).
