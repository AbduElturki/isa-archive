# Part 3: Compile C

In this part, you generate a `clang` for pico32 and use it to compile a C program. You don't add any
instructions. You tell the compiler how to use the ones you have.

This directory has the finished files.

## What the compiler needs to know

- **Register names:** which registers hold arguments, return values, and the stack pointer
- **Roles:** which instruction adds, loads a word, or moves the stack pointer
- **An object format:** how to label its output, so that a linker accepts it

[Target profiles](../../../docs/targets/compiler/README.md#target-profiles) has the full list for C.

## 1. Name the registers

In `isa.yaml`, change `version` to `"0.3"`. Then add the target profile, the register aliases, and the
calling convention:

```yaml
spec:
  compiler:
    profile: c-baremetal      # our ambition, checked by the coverage report

  state:
    registers:
      - name: gpr
        width: 32
        count: 32
        zero_register: 0
        canonical_prefix: r
        aliases:
          zero: 0             # hardwired zero
          ra:   1             # return address
          sp:   2             # stack pointer
          t0:   5             # temporaries
          t1:   6
          t2:   7
          s0:   8             # saved / frame pointer
          s1:   9
          a0:   10            # arguments / return values
          a1:   11
          a2:   12
          a3:   13

  abi:
    stack_alignment: 16
    arg_registers: [a0, a1, a2, a3]
    ret_registers: [a0, a1]
    callee_saved: [ra, sp, s0, s1]
    frame_pointer: s0
```

The generated QEMU board also uses the `sp` alias. It sets that register to the top of memory at reset,
so a C program starts with a working stack. Rebuild the simulator now to get this change:

```sh
isa-archive generate --isa pico32/isa.yaml -t qemu -o build/qemu-gen
bash build/qemu-gen/patch_qemu.sh qemu-src
ninja -C qemu-build
```

## 2. Tag the roles

ISA-Archive infers most roles from your behaviors. `rd = rs1 + rs2` is an add, and `mem32[...]` is a
load or a store. Some jobs are your choice, so you tag them:

```yaml
# LUI: sets the top half of constants and addresses
  compiler:
    roles: [const.hi, global.hi]

# ADDI: sets the low half, and moves the stack pointer
  compiler:
    roles: [const.lo, global.lo, frame.sp_adjust]

# JAL and JALR: function calls and returns
  compiler:
    roles: [control.jump, control.call]          # on JAL
  compiler:
    roles: [control.call_indirect, control.ret]  # on JALR
```

In part 1, you built `0x5555` with `LUI` and `ADDI`. These tags tell the compiler to do the same. See
[how the compiler builds a constant](../../../docs/targets/compiler/roles-and-coverage.md#how-the-compiler-builds-a-constant).

## 3. Set the object format

```yaml
spec:
  triple_arch: riscv32        # register under this LLVM triple
  elf_machine: 243            # EM_RISCV
  nop_encoding: "00000013"    # our NOP: ADDI r0, r0, 0
```

pico32 uses RISC-V's field positions, so it can use RISC-V's label and linker. The
[tutorial overview](../README.md#why-pico32-borrows-risc-vs-field-positions) explains why.

## 4. Generate the backend

```sh
$ isa-archive generate --isa pico32/isa.yaml -t llvm -o build/llvm-gen --strict
PICO32: compiler backend COMPILER-COMPLETE for profile 'c-baremetal' (strategy=hi_lo_add)
Generated LLVM target (build/llvm-gen)
```

Open `build/llvm-gen/llvm/lib/Target/PICO32/COMPILER_COVERAGE.md`. These are some of its lines:

```markdown
- **ALU rr**: add ✓  sub ✓  and ✗  or ✓  xor ✗  shl ✗  srl ✗  sra ✗
- **Memory**: load8s ✗  load8u ✗  ...  load32 ✓  ...  store32 ✓
- **Branch**: eq ✓  ne ✓  lt ✓  ge ✗  ltu ✓  geu ✗
- **Control**: jump ✓  call ✓  call_indirect ✓  ret ✓
- **Frame**: sp_adjust ✓
- **Const strategy**: `hi_lo_add`

**STATUS: COMPILER-COMPLETE ✓** (profile `c-baremetal`)
```

The crosses are correct: pico32 has no AND, no shifts, and no byte loads. The backend is complete
because it has everything that the profile requires. With `--strict`, the command fails if something
required is missing. To read the whole report, see
[Read the coverage report](../../../docs/targets/compiler/roles-and-coverage.md#read-the-coverage-report).

## 5. Build LLVM

This takes 40 to 60 minutes and about 25 GB of disk. You do it once:

```sh
git clone --depth=1 --branch llvmorg-18.1.8 \
    https://github.com/llvm/llvm-project.git llvm-src
bash build/llvm-gen/patch_llvm.sh llvm-src
cmake -S llvm-src/llvm -B llvm-build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DLLVM_TARGETS_TO_BUILD=PICO32 \
    -DLLVM_ENABLE_PROJECTS="clang;lld" \
    -DLLVM_ENABLE_ASSERTIONS=OFF \
    -DLLVM_INCLUDE_TESTS=OFF -DLLVM_INCLUDE_EXAMPLES=OFF -DLLVM_INCLUDE_DOCS=OFF
ninja -C llvm-build clang llc lld
```

You can also run [`../scripts/02_build_llvm.sh`](../scripts/02_build_llvm.sh), which does the same for
the finished pico32.

## 6. Compile and run a program

Copy the `programs/` directory from here into your `pico32/`. It has three files:

- `start.c` calls `main`, then powers off.
- `fib.c` computes the tenth Fibonacci number and prints it.
- `link.ld` puts the code at the start of memory.

Compile them, and run the result on the simulator that you rebuilt in step 1:

```sh
$ llvm-build/bin/clang --target=riscv32-unknown-elf -march=rv32i -mabi=ilp32 \
      -nostdlib -ffreestanding -O1 -fuse-ld=lld \
      -T pico32/programs/link.ld pico32/programs/start.c pico32/programs/fib.c \
      -o fib.elf

$ qemu-build/qemu-system-pico32 -M pico32-virt -display none -serial stdio \
      -monitor none -bios none -kernel fib.elf
fib(10) = 55
$ echo $?
0
```

Your compiler and your simulator were generated from the same YAML, and they agree on the answer.

To see what the compiler wrote, add `-S`. It uses only your instructions and registers:

```asm
fib:
	addi	r3, r0, 2
	blt	r10, r3, .LBB0_3
	jal	r0, .LBB0_1
.LBB0_1:
	addi	r3, r10, -1
	addi	r4, r0, 0
	addi	r5, r0, 1
...
.LBB0_3:
	jalr	r0, r1, 0
```

## What this compiler can't do yet

- **Multiply and divide.** `*` and `/` become calls to library functions such as `__mulsi3`. This build
  has no such library, so linking fails. You add a multiply in part 4.
- **AND and shifts.** pico32 has no instructions for them, so C that needs them doesn't compile. The
  optimizer can also introduce a shift, for example for `x < 0` on a signed value.

These features work even though pico32 has no matching instruction:

- **Comparisons as values**, such as `int flag = (a < b);`. The backend uses branches.
- **Byte and halfword access.** The backend uses word loads and stores, which takes more
  instructions.

Next: [Part 4, Extend the ISA](../pico32-part4/README.md)
