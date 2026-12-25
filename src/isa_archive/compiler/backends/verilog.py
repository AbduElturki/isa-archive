import ast
from typing import List
from .base import _BackendBase

_MEM_SIZE = {8: "3'b000", 16: "3'b001", 32: "3'b010", 64: "3'b011"}


class VerilogBackend(_BackendBase):
    BLOCK_OPEN = "begin"
    BLOCK_CLOSE = "end"

    def translate(self) -> str:
        # CSR / trap / attribute / shaped-register semantics aren't modeled in the
        # combinational RTL skeleton yet; emit a placeholder rather than failing.
        if self.ir.uses_structured:
            return "// CSR / trap / vector / attribute semantics not modeled in the RTL skeleton yet"
        self._mem_reads: List[str] = []
        decls = []
        for name, (width, type_name) in self.ir.temporaries.items():
            if type_name == "_inline_": continue
            if type_name: decls.append(f"{type_name}_t {name};")
            else: decls.append(f"logic [{width-1}:0] {name};")
        body = [self.visit(stmt) for stmt in self.ir.tree.body]
        return "\n".join(decls + self._mem_reads + body)

    def visit_Assign(self, node: ast.Assign) -> str:
        target = node.targets[0]
        mem_width = self._mem_width(target)
        if mem_width is not None:
            addr = self.visit(target.slice)
            val = self.visit(node.value)
            return (f"mem_req = 1'b1;\nmem_we = 1'b1;\nmem_addr = {addr};"
                    f"\nmem_wdata = {val};\nmem_size = {_MEM_SIZE[mem_width]};")
        name = self.visit(target)
        value = self.visit(node.value)
        if name == "pc":
            return f"pc_we = 1'b1;\npc_next = {value};"
        return f"{name} = {value};"

    def visit_Subscript(self, node: ast.Subscript) -> str:
        mem_width = self._mem_width(node)
        if mem_width is not None:
            self._mem_reads.append(
                f"mem_req = 1'b1;\nmem_we = 1'b0;\nmem_addr = {self.visit(node.slice)};"
                f"\nmem_size = {_MEM_SIZE[mem_width]};"
            )
            return "mem_rdata"
        if isinstance(node.slice, ast.Slice):
            lo, hi = self._slice_bounds(node)
            return f"{self.visit(node.value)}[{hi-1}:{lo}]"
        return self.generic_visit(node)

    def visit_Set(self, node: ast.Set) -> str:
        return "{" + ", ".join(self.visit(elt) for elt in node.elts) + "}"

    def visit_Call(self, node: ast.Call) -> str:
        func = node.func.id if isinstance(node.func, ast.Name) else None
        if func == "sext":
            return f"$signed({node.args[1].value}'({self.visit(node.args[0])}))"
        if func == "signed":
            return f"$signed({self.visit(node.args[0])})"
        if func == "zext":
            # Zero-extension is implicit in SystemVerilog width contexts;
            # $unsigned() marks the intent and neutralizes a $signed() inner.
            return f"$unsigned({self.visit(node.args[0])})"
        if func in self.ir.operands:
            args = [self.visit(arg) for arg in node.args]
            return "{" + ", ".join(reversed(args)) + "}"
        return self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> str:
        return f"{node.id}_val" if node.id in self.ir.register_map else node.id
