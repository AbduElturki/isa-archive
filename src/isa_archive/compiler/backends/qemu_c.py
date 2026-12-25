import ast
from typing import Optional
from ..behavior import BehaviorIR
from .base import _BackendBase
from ...models.scalar_types import ArithClass


def _indent(code: str) -> str:
    """Indent each non-blank line of a (possibly multi-line) statement block by
    four spaces, so generated `if`/`for` bodies are readable even without a
    post-generation clang-format pass."""
    return "\n".join("    " + ln if ln.strip() else ln for ln in code.split("\n"))


def _status_copy(trap_info: dict, csr_info: dict, src: str, dst: str) -> list[str]:
    """Copy status-CSR field `src` into `dst` (the mie/mpie save-restore dance);
    empty if the ISA declares no status CSR or not both fields."""
    sc = trap_info.get("status_csr")
    fields = csr_info.get(sc, {}).get("fields", {})
    if src not in fields or dst not in fields:
        return []
    ss, sw = fields[src]
    ds, dw = fields[dst]
    dmask = ((1 << dw) - 1) << ds
    return [f"env->{sc} = (env->{sc} & ~{hex(dmask)}) | "
            f"(((env->{sc} >> {ss}) & {hex((1 << sw) - 1)}) << {ds});"]


def _set_pc(value: str, pc_mask: Optional[str]) -> str:
    return f"env->pc = ({value}) & {pc_mask};" if pc_mask else f"env->pc = {value};"


def build_do_interrupt_body(trap_info, csr_info, pc_mask=None, cause="cause") -> Optional[str]:
    """C statements that enter a trap: save epc, set the cause CSR to the C
    expression `cause`, save mie to mpie and clear mie, then `pc = mtvec & ~3`.
    Used for both a software `trap()` and QEMU's `do_interrupt`, where `cause` is
    the variable the caller sets (interrupt marker or exception code). Returns None
    if the ISA declares no `trap:` block (the CPU keeps the halt-on-exception
    fallback).
    """
    if not trap_info:
        return None
    lines = [f"env->{trap_info['epc_csr']} = env->pc;",
             f"env->{trap_info['cause_csr']} = {cause};"]
    lines += _status_copy(trap_info, csr_info, "mie", "mpie")
    sc = trap_info.get("status_csr")
    fields = csr_info.get(sc, {}).get("fields", {})
    if "mie" in fields:
        start, width = fields["mie"]
        lines.append(f"env->{sc} = env->{sc} & ~{hex(((1 << width) - 1) << start)};")
    lines.append(_set_pc(f"env->{trap_info['vector_csr']} & ~0x3", pc_mask))
    return "\n".join(lines)


def _c_int_types(width: int) -> tuple[str, str, int]:
    """(unsigned C type, signed C type, storage bits) for a value width.

    Standard uintN_t up to 64; native __uint128_t up to 128 (available on
    every 64-bit host compiler QEMU supports). Wider has no C type.
    """
    if width <= 64:
        bits = next(b for b in (8, 16, 32, 64) if width <= b)
        return f"uint{bits}_t", f"int{bits}_t", bits
    if width <= 128:
        return "__uint128_t", "__int128_t", 128
    raise ValueError(
        f"no C integer type holds {width} bits (maximum is native 128-bit)"
    )


_LOAD_FN = {8: "cpu_ldub_data_ra", 16: "cpu_lduw_data_ra",
            32: "cpu_ldl_data_ra", 64: "cpu_ldq_data_ra"}
_STORE_FN = {8: "cpu_stb_data_ra", 16: "cpu_stw_data_ra",
             32: "cpu_stl_data_ra", 64: "cpu_stq_data_ra"}


class QemuCBackend(_BackendBase):
    """Lowers a behavior to the C body of a QEMU helper. Width mismatches are
    rejected earlier, by `behavior.validate_ir`."""

    LOOP_VAR_TYPE = "uint32_t"

    def translate(self,
                  pc_write_tracking: bool = False,
                  zero_register_map: Optional[dict] = None,
                  float_regs: Optional[dict] = None,
                  helper_only_regfiles: Optional[set] = None,
                  regfile_write_masks: Optional[dict] = None,
                  pc_mask: Optional[str] = None,
                  addr_mask: Optional[str] = None,
                  csr_info: Optional[dict] = None,
                  trap_info: Optional[dict] = None) -> str:
        # csr_info: {csr_name → {"width": int, "fields": {field → (start, width)}}}
        # trap_info: {"vector_csr","epc_csr","cause_csr","status_csr","causes"} or None
        self._csr_info = csr_info or {}
        self._trap_info = trap_info
        self._pc_write_tracking = pc_write_tracking
        self._zero_register_map = zero_register_map or {}
        # {register-file name → ScalarType} for floating-point files; arithmetic on
        # these is done in float space via bit-reinterpreting u2f/f2u helpers.
        self._float_regs = float_regs or {}
        # Register files with no TCG global (width ≠ xlen): helpers receive the
        # register *index* and read env-> state directly instead of a passed value.
        self._helper_only_regfiles = helper_only_regfiles or set()
        # {register-file name → hex mask} for files whose architectural width is
        # narrower than their C storage type; every write is masked.
        self._regfile_write_masks = regfile_write_masks or {}
        # Width of the value context (assignment target / comparison operands);
        # sext/zext/signed casts use it instead of assuming xlen, so arithmetic
        # on non-xlen register files extends to the right width.
        self._cast_width = None
        # When the architectural xlen is narrower than the QEMU guest word
        # (xlen 8/16 emulated over a 32-bit target), PC writes and memory
        # addresses are masked to the xlen address space.
        self._pc_mask = pc_mask
        self._addr_mask = addr_mask
        decls = []
        for name, (width, type_name) in self.ir.temporaries.items():
            if type_name == "_inline_": continue
            if type_name: decls.append(f"{type_name}_t {name};")
            else: decls.append(f"{_c_int_types(width)[0]} {name};")
        body = [self.visit(stmt) for stmt in self.ir.tree.body]
        return "\n".join(decls + body)

    # ── helpers ──────────────────────────────────────────────────────────────

    def _visit_as(self, node: ast.AST, cast_width: Optional[int]) -> str:
        """Lower `node` with sext/zext/signed casting to `cast_width`."""
        prev, self._cast_width = self._cast_width, cast_width
        code = self.visit(node)
        self._cast_width = prev
        return code

    def _csr_field(self, csr_name: str, field: str) -> tuple[int, int]:
        """(start, width) of a CSR field, from csr_info."""
        info = self._csr_info.get(csr_name)
        if not info or field not in info["fields"]:
            raise ValueError(f"CSR 'csr.{csr_name}' has no field '{field}'")
        return info["fields"][field]

    def _address(self, node: ast.expr) -> str:
        addr = self.visit(node)
        return f"({addr}) & {self._addr_mask}" if self._addr_mask else addr

    def _element(self, acc: tuple) -> str:
        """C lvalue of a fully-indexed shaped-register element."""
        name, regfile, _elem_st, _shape, indices = acc
        return f"env->{regfile}[{name}]" + "".join(f"[{self.visit(ix)}]" for ix in indices)

    def _float_binop(self, node: ast.BinOp, st) -> str:
        """Reinterpret both operands as float, operate, return the result's bits."""
        if st.c_type is None:
            raise ValueError(
                f"{st.width}-bit float arithmetic needs softfloat: no native "
                f"host C type for '{st.token}' (QEMU functional model).")
        w = st.width
        op = BehaviorIR.OPERATORS.get(type(node.op))
        return (f"f2u{w}(u2f{w}({self.visit(node.left)}) {op} "
                f"u2f{w}({self.visit(node.right)}))")

    # ── traps ────────────────────────────────────────────────────────────────

    def _emit_trap(self, node: ast.Call) -> str:
        if not self._trap_info:
            raise ValueError("trap() used but the ISA declares no `trap:` block")
        causes = self._trap_info["causes"]
        arg = node.args[0] if node.args else None
        if isinstance(arg, ast.Constant):
            cause = arg.value
        elif isinstance(arg, ast.Name) and arg.id in causes:
            cause = causes[arg.id]
        else:
            raise ValueError("trap() expects an integer or a declared cause name")
        return build_do_interrupt_body(self._trap_info, self._csr_info, self._pc_mask, cause)

    def _emit_trap_return(self) -> str:
        ti = self._trap_info
        if not ti:
            raise ValueError("trap_return() used but the ISA declares no `trap:` block")
        return "\n".join(_status_copy(ti, self._csr_info, "mpie", "mie")
                         + [_set_pc(f"env->{ti['epc_csr']}", self._pc_mask)])

    # ── statements ───────────────────────────────────────────────────────────

    def _block(self, stmts: list) -> str:
        body = "\n".join(self.visit(s) for s in stmts)
        return f"{{\n{_indent(body)}\n}}"

    def _condition(self, test: ast.expr) -> str:
        ir = self.ir
        reg_widths = [ir.var_widths[n.id] for n in ast.walk(test)
                      if isinstance(n, ast.Name) and n.id in ir.register_map
                      and n.id in ir.var_widths]
        return self._visit_as(test, max(reg_widths, default=self._cast_width))

    def visit_Assign(self, node: ast.Assign) -> str:
        target, value = node.targets[0], node.value
        attr = self.ir.reg_attr_access(target)
        if attr is not None:
            return self._assign_attr(attr, value)
        elem = self.ir.reg_element_access(target)
        if elem is not None:
            return self._assign_element(elem, value)
        csr = BehaviorIR.csr_ref(target)
        if csr is not None:
            return self._assign_csr(*csr, value)
        mem_width = self._mem_width(target)
        if mem_width is not None:
            return (f"{_STORE_FN[mem_width]}(env, {self._address(target.slice)}, "
                    f"{self.visit(value)}, GETPC());")
        return self._assign_variable(target, value)

    def _assign_attr(self, attr: tuple, value: ast.expr) -> str:
        """reg.attr = v → env->file_attr[reg] = (v) [& mask]"""
        reg, regfile, name, width = attr
        val = self.visit(value)
        if width not in (8, 16, 32, 64):
            val = f"({val}) & {hex((1 << width) - 1)}"
        return f"env->{regfile}_{name}[{reg}] = {val};"

    def _assign_element(self, elem: tuple, value: ast.expr) -> str:
        """vd[i] = v → env->file[vd][i] = (v) [& mask]"""
        _name, regfile, elem_st, shape, indices = elem
        if len(indices) < len(shape):
            return self._emit_subarray_copy(elem, value)
        lhs = self._element(elem)
        if elem_st.arith_class == ArithClass.IEEE_FLOAT and isinstance(value, ast.BinOp):
            return f"{lhs} = {self._float_binop(value, elem_st)};"
        val = self.visit(value)
        mask = self._regfile_write_masks.get(regfile)
        return f"{lhs} = ({val}) & {mask};" if mask else f"{lhs} = {val};"

    def _assign_csr(self, name: str, field: Optional[str], value: ast.expr) -> str:
        """csr.NAME = v (masked to the CSR width); csr.NAME.FIELD = v (RMW)"""
        val = self.visit(value)
        if field is None:
            width = self._csr_info.get(name, {}).get("width")
            mask = f" & {hex((1 << width) - 1)}" if width else ""
            return f"env->{name} = ({val}){mask};"
        start, width = self._csr_field(name, field)
        mask = (1 << width) - 1
        return (f"env->{name} = (env->{name} & ~{hex(mask << start)}) | "
                f"((({val}) & {hex(mask)}) << {start});")

    def _assign_variable(self, target: ast.expr, value: ast.expr) -> str:
        """Write a register, the PC, or a temporary."""
        lhs = self.visit(target)
        name = target.id if isinstance(target, ast.Name) else None
        regfile = self.ir.register_map.get(name)
        if regfile in self._float_regs and isinstance(value, ast.BinOp):
            return f"{lhs} = {self._float_binop(value, self._float_regs[regfile])};"
        val = self._visit_as(value, self.ir.get_width(target))
        if name == "pc":
            prefix = "_branch_taken = 1;\n" if self._pc_write_tracking else ""
            return prefix + _set_pc(val, self._pc_mask)
        mask = self._regfile_write_masks.get(regfile)
        if mask:
            val = f"({val}) & {mask}"
        zero_idx = self._zero_register_map.get(name) if regfile else None
        if zero_idx is not None:
            return f"if ({name} != {zero_idx}) {{\n    {lhs} = {val};\n}}"
        return f"{lhs} = {val};"

    def _emit_subarray_copy(self, lhs_acc, rhs_node) -> str:
        """Copy a partially-indexed sub-array (`td[i] = ts[i]` on a multi-dim file)
        via nested loops over the remaining dimensions. Only register→register
        sub-array moves are supported (partial indices can't be operated on)."""
        lname, lfile, lelem, lshape, lidx = lhs_acc
        remaining = lshape[len(lidx):]
        rhs_acc = self.ir.reg_element_access(rhs_node)
        if rhs_acc is None:
            raise ValueError(
                f"partially-indexed '{lname}' can only be assigned another sub-array "
                f"of matching shape (got '{ast.unparse(rhs_node)}')")
        rname, rfile, relem, rshape, ridx = rhs_acc
        if rshape[len(ridx):] != remaining or relem.width != lelem.width:
            raise ValueError(
                f"sub-array shape/element mismatch copying into '{lname}' "
                f"(remaining {remaining} vs {rshape[len(ridx):]})")
        pv = [f"_p{k}" for k in range(len(remaining))]
        lbase = f"env->{lfile}[{lname}]" + "".join(
            f"[{self.visit(ix)}]" for ix in lidx)
        rbase = f"env->{rfile}[{rname}]" + "".join(
            f"[{self.visit(ix)}]" for ix in ridx)
        body = (lbase + "".join(f"[{v}]" for v in pv) + " = "
                + rbase + "".join(f"[{v}]" for v in pv) + ";")
        for k in range(len(remaining) - 1, -1, -1):
            body = (f"for (uint32_t {pv[k]} = 0; {pv[k]} < {remaining[k]}; {pv[k]}++) "
                    f"{{\n{_indent(body)}\n}}")
        return body

    # ── expressions ──────────────────────────────────────────────────────────

    def visit_Attribute(self, node: ast.Attribute) -> str:
        attr = self.ir.reg_attr_access(node)
        if attr is not None:
            reg, regfile, name, _width = attr
            return f"env->{regfile}_{name}[{reg}]"
        csr = BehaviorIR.csr_ref(node)
        if csr is None:
            return super().visit_Attribute(node)
        name, field = csr
        if field is None:
            return f"env->{name}"
        start, width = self._csr_field(name, field)
        return f"((env->{name} >> {start}) & {hex((1 << width) - 1)})"

    def visit_Subscript(self, node: ast.Subscript) -> str:
        elem = self.ir.reg_element_access(node)
        if elem is not None:
            name, _regfile, _elem_st, shape, indices = elem
            if len(indices) != len(shape):
                raise ValueError(
                    f"'{name}' is a shaped register {shape}; index all {len(shape)} "
                    f"dimension(s) to reach an element")
            return self._element(elem)
        mem_width = self._mem_width(node)
        if mem_width is not None:
            return f"{_LOAD_FN[mem_width]}(env, {self._address(node.slice)}, GETPC())"
        if isinstance(node.slice, ast.Slice):
            lo, hi = self._slice_bounds(node)
            return f"(({self.visit(node.value)} >> {lo}) & {hex((1 << (hi - lo)) - 1)})"
        return self.generic_visit(node)

    def visit_Set(self, node: ast.Set) -> str:
        shift = 0
        terms = []
        for elt in reversed(node.elts):
            val = self.visit(elt)
            terms.append(val if shift == 0 else f"({val} << {shift})")
            shift += self.ir.get_width(elt)
        return "(" + " | ".join(terms) + ")"

    def visit_Call(self, node: ast.Call) -> str:
        func = node.func.id if isinstance(node.func, ast.Name) else None
        if func == "trap":
            return self._emit_trap(node)
        if func == "trap_return":
            return self._emit_trap_return()
        if func in BehaviorIR.KNOWN_BUILTINS:
            return self._emit_cast(func, node.args)
        if func in self.ir.operands:
            return f"{func}({', '.join(self.visit(arg) for arg in node.args)})"
        return self.generic_visit(node)

    def _emit_cast(self, func: str, args: list) -> str:
        """sext/zext/signed: extend to the width of the value context (assignment
        target / comparison operands), defaulting to the data width. Rounded up to a
        C type that exists (uintN_t, or __uint128_t at 128)."""
        width = self._cast_width or self.ir.var_widths.get("pc", 32)
        inner = self.visit(args[0])
        if func == "sext":
            n = args[1].value
            # isa_sextN() is a generated helper (defined in the helpers preamble), so
            # the call site stays readable. Extending to less than n bits makes no sense.
            _, _, bits = _c_int_types(max(width, n))
            return f"isa_sext{bits}({inner}, {n})"
        utype, stype, _ = _c_int_types(width)
        return f"({stype if func == 'signed' else utype})({inner})"

    def visit_Name(self, node: ast.Name) -> str:
        if node.id == "pc":
            return "env->pc"
        regfile = self.ir.register_map.get(node.id)
        if regfile is None:
            return node.id
        if regfile in self.ir.regfile_shapes:
            raise ValueError(
                f"shaped register '{node.id}' must be indexed to an element "
                f"(e.g. {node.id}[i]); whole-register ops aren't supported")
        if node.id in self.ir.write_vars or regfile in self._helper_only_regfiles:
            return f"env->{regfile}[{node.id}]"
        return f"{node.id}_val"
