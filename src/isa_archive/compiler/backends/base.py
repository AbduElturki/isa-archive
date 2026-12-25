import ast
from typing import Optional
from ..behavior import BehaviorIR


class _BackendBase(ast.NodeVisitor):
    """Lowers a behavior to a C-like target language, one `visit_<Node>` per AST
    node type. Forms that read the same in every target live here; anything a
    backend doesn't define is rejected by `generic_visit`."""

    BLOCK_OPEN = "{"
    BLOCK_CLOSE = "}"
    LOOP_VAR_TYPE = "int"

    def __init__(self, ir: BehaviorIR):
        self.ir = ir

    def generic_visit(self, node: ast.AST) -> str:
        raise ValueError(f"Unsupported syntax in behavior: '{ast.unparse(node)}'")

    @staticmethod
    def _mem_width(node: ast.AST) -> Optional[int]:
        """Access width if `node` is a memory access (`memNN[addr]`), else None."""
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            return BehaviorIR.MEM_KEYWORDS.get(node.value.id)
        return None

    def _slice_bounds(self, node: ast.Subscript) -> tuple[int, int]:
        """(low, high-exclusive) of a bit-slice `x[lo:hi]`."""
        s = node.slice
        return (s.lower.value if s.lower else 0,
                s.upper.value if s.upper else self.ir.get_width(node.value))

    # ── statements ───────────────────────────────────────────────────────────

    def _block(self, stmts: list) -> str:
        body = "\n".join(self.visit(s) for s in stmts)
        return f"{self.BLOCK_OPEN}\n{body}\n{self.BLOCK_CLOSE}"

    def _condition(self, test: ast.expr) -> str:
        return self.visit(test)

    def visit_Expr(self, node: ast.Expr) -> str:
        return self.visit(node.value)

    def visit_If(self, node: ast.If) -> str:
        res = f"if ({self._condition(node.test)}) {self._block(node.body)}"
        if node.orelse:
            res += f" else {self._block(node.orelse)}"
        return res

    def visit_For(self, node: ast.For) -> str:
        if not (isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name)
                and node.iter.func.id == "range"):
            raise ValueError("Only 'for i in range(...)' is supported")
        var = node.target.id
        args = node.iter.args
        start = "0" if len(args) == 1 else self.visit(args[0])
        end = self.visit(args[0] if len(args) == 1 else args[1])
        return (f"for ({self.LOOP_VAR_TYPE} {var} = {start}; {var} < {end}; {var}++) "
                f"{self._block(node.body)}")

    # ── expressions ──────────────────────────────────────────────────────────

    def visit_Compare(self, node: ast.Compare) -> str:
        # Chained comparisons (a < b < c) mean (a < b) && (b < c) in Python;
        # emitted pairwise so the target language doesn't reinterpret them.
        parts = []
        left = node.left
        for op_node, comp in zip(node.ops, node.comparators):
            op = BehaviorIR.CMP_OPS.get(type(op_node))
            parts.append(f"({self.visit(left)} {op} {self.visit(comp)})")
            left = comp
        return parts[0] if len(parts) == 1 else "(" + " && ".join(parts) + ")"

    def visit_BoolOp(self, node: ast.BoolOp) -> str:
        op = BehaviorIR.BOOL_OPS.get(type(node.op))
        return f"({f' {op} '.join(self.visit(v) for v in node.values)})"

    def visit_UnaryOp(self, node: ast.UnaryOp) -> str:
        op = {ast.Invert: "~", ast.Not: "!", ast.USub: "-"}.get(type(node.op))
        if op is None:
            return self.generic_visit(node)
        return f"({op}{self.visit(node.operand)})"

    def visit_BinOp(self, node: ast.BinOp) -> str:
        op = BehaviorIR.OPERATORS.get(type(node.op))
        return f"({self.visit(node.left)} {op} {self.visit(node.right)})"

    def visit_Attribute(self, node: ast.Attribute) -> str:
        return f"{self.visit(node.value)}.{node.attr}"

    def visit_Constant(self, node: ast.Constant) -> str:
        return str(node.value)
