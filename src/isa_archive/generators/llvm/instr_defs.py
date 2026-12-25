"""Build the per-instruction definition records (operands, fixed fields, DAG
pattern, roles) the LLVM TableGen/C++ templates consume."""
import logging
import re
from dataclasses import replace
from typing import Optional

from ...compiler.backends import LLVMDagBackend
from ...compiler.backends.llvm_dag import DagPattern
from ...compiler.utils import compute_fixed_fields
from ...models.enums import FieldRole
from .encoding import _get_schema_combined_imm

logger = logging.getLogger("isa_archive.generators")


def _operand_info(schema, isa_reg, write_vars: set, cimm: Optional[dict]) -> dict:
    """Sort a schema's operand fields into outputs, register inputs and immediates.

    Each entry is ``(TableGen operand, structured operand)``; the structured dicts
    (name + width/signedness) are language-agnostic, for downstream generators
    (e.g. the C/Rust intrinsics) to map to concrete types.
    """
    regs = {r.name: r for r in isa_reg.registers}
    outs, reg_ins, imm_ins = [], [], []
    for field in schema.spec.fields:
        if field.is_fixed_value:
            continue
        if field.role == FieldRole.REGISTER:
            reg = regs.get(field.type or "")
            entry = (f"{reg.name.upper() if reg else 'GPR'}:${field.name}",
                     {"name": field.name, "width": reg.width if reg else isa_reg.xlen,
                      "is_float": reg.is_float if reg else False})
            (outs if field.name in write_vars else reg_ins).append(entry)
        elif field.role == FieldRole.IMMEDIATE:
            if not cimm:
                imm_ins.append((f"{_imm_type(field)}:${field.name}",
                                {"name": field.name, "width": field.width,
                                 "signed": field.is_signed}))
            elif not imm_ins:
                # Split immediates → a single combined operand (added once)
                imm_ins.append((f"{cimm['operand_name']}:$imm",
                                {"name": "imm", "width": cimm["width"], "signed": True}))
    return {"outs": outs, "reg_ins": reg_ins, "imm_ins": imm_ins}


def _imm_type(field) -> str:
    """TableGen operand type of an immediate field ("simm12", "uimm5", …)."""
    return f"{'s' if field.is_signed else 'u'}imm{field.width}"


def _infer_pattern(ir, instr_name: str, isa_reg, imm_types: dict, cimm: Optional[dict],
                   ops: dict, ISA_upper: str) -> tuple[DagPattern, Optional[str]]:
    """Infer the DAG pattern and brcond condition, dropping either when the
    instruction's operands don't have the shape TableGen would require."""
    backend = LLVMDagBackend(
        ir, xlen=isa_reg.xlen,
        reg_class_info={r.name: {"class": r.name.upper(), "is_float": r.is_float}
                        for r in isa_reg.registers},
        imm_operand_types=imm_types,
        combined_imm_type=cimm["operand_name"] if cimm else None,
    )
    try:
        result = backend.translate()
    except Exception as e:
        logger.warning("%s: instruction '%s': pattern inference failed (%s); using "
                       "custom lowering", ISA_upper, instr_name, e)
        return DagPattern(category="custom", notes=["pattern inference failed"]), None

    # Patterns like (brind …) and (ret) don't produce values, so they can't
    # appear alongside output operands in a TableGen pattern. Clear the pattern
    # for jump_ind/jump_abs instructions that write a link register, letting
    # ISelLowering handle them via custom code.
    if result.category in ("jump_ind", "jump_abs") and ops["outs"]:
        result = replace(result, dag=None)

    # A TableGen pattern must cover every non-fixed operand; an instruction
    # with extra operands the behavior never mentions (predicate/hint fields)
    # would otherwise be a hard TableGen build error. Demote to custom - the
    # category must drop too, or role inference would bind this instruction
    # to a role (spill, sp-adjust, …) whose expected operand shape it lacks.
    if result.dag:
        operand_names = {op["name"] for group in ops.values() for _, op in group}
        uncovered = ", ".join(
            f"${n}" for n in sorted(operand_names - set(re.findall(r"\$(\w+)", result.dag))))
        if uncovered:
            logger.warning(
                "%s: instruction '%s' has operand(s) %s not covered by its "
                "inferred pattern; using custom lowering",
                ISA_upper, instr_name, uncovered,
            )
            result = replace(
                result, dag=None, category="custom", op=None, load_width=None,
                notes=result.notes + [f"operands not covered by inferred pattern: {uncovered}"])

    branch_cond = backend.get_branch_condition() if result.category == "branch" else None
    # The generated brcond Pat<> assumes the canonical compare-branch shape
    # (two register sources + one target immediate, no outputs).
    if branch_cond and (len(ops["outs"]), len(ops["reg_ins"]), len(ops["imm_ins"])) != (0, 2, 1):
        logger.warning(
            "%s: branch '%s' does not have the 2-register + 1-immediate "
            "shape; no brcond pattern generated",
            ISA_upper, instr_name,
        )
        branch_cond = None
    return result, branch_cond


def _build_instr_defs(isa_reg, ISA_upper: str,
                      skip_regfiles: Optional[set] = None) -> list:
    """Return a list of (INSTR_NAME, instr_info_dict) for use in TableGen templates.

    Instructions whose schema references a register file in ``skip_regfiles``
    (files that don't form an LLVM register class) are omitted with a warning.
    """
    skip_regfiles = skip_regfiles or set()
    instr_defs = []
    for instr_name, instr in isa_reg.instructions.items():
        schema = isa_reg.schemas.get(instr.spec.schema_name)
        if schema is None:
            logger.warning("%s: instruction '%s' references unknown schema '%s'; "
                           "omitted from the LLVM backend",
                           ISA_upper, instr_name, instr.spec.schema_name)
            continue

        used_files = {f.maps_to_state for f in schema.spec.fields if f.maps_to_state}
        skipped = sorted(used_files & skip_regfiles)
        if skipped:
            logger.warning("%s: instruction '%s' uses register file(s) %s, which "
                           "have no LLVM register class; omitted from the LLVM "
                           "backend", ISA_upper, instr_name, ", ".join(skipped))
            continue

        # Immediate operand types from the schema, threaded into the DAG backend
        # so patterns carry the right TableGen operand type directly (no
        # post-hoc string patching). Split-immediate schemas reference the
        # combined operand as `$imm`.
        cimm = _get_schema_combined_imm(schema)
        imm_types = {field.name: _imm_type(field) for field in schema.spec.fields
                     if field.role == FieldRole.IMMEDIATE}
        ir = isa_reg.behavior_ir(instr)
        ops = _operand_info(schema, isa_reg, ir.write_vars, cimm)
        dag, branch_cond = _infer_pattern(ir, instr_name, isa_reg, imm_types, cimm,
                                          ops, ISA_upper)

        # Registers first, then immediates (matches LLVM convention and Pat<> result order).
        # The destination register(s) lead the assembly string: "add $rd, $rs1, $rs2".
        ins = ops["reg_ins"] + ops["imm_ins"]

        # Fixed fields (opcode / constant / reserved) as binary literals for TableGen.
        fixed_fields: dict[str, str] = {
            field.name: f"0b{val:0{field.width}b}"
            for field, val in compute_fixed_fields(instr, schema, isa_reg)
        }

        schema_roles = list(schema.spec.compiler.roles) if schema.spec.compiler else []
        instr_roles = list(instr.spec.compiler.roles) if instr.spec.compiler else []

        # Dedicated call/return instruction flags. Deliberately NOT derived from
        # control.call/control.ret roles: a role says the opcode can *serve* as
        # the call/return (the Pseudo defs carry the MI flags); these flags mark
        # instructions that are *always* a call/return, which only a dedicated
        # CALL/RET mnemonic conveys.
        lname = instr_name.lower()
        is_call = lname in ("call", "bl") or bool(re.search(r"(^|[._-])call", lname))
        is_return = lname in ("ret", "return") or bool(re.search(r"(^|[._-])ret(urn)?$", lname))

        instr_info = {
            "schema": instr.spec.schema_name,
            "dag_pattern": dag.dag,
            "dag_category": dag.category,
            "dag_load_width": dag.load_width,
            "dag_load_signed": dag.load_signed,
            "dag_op": dag.op,
            "dag_is_float": dag.is_float,
            "dag_addr_indexed": dag.addr_indexed,
            "dag_notes": dag.notes,
            "schema_roles": schema_roles,
            "instr_roles": instr_roles,
            "outs": ", ".join(td for td, _ in ops["outs"]),
            "ins": ", ".join(td for td, _ in ins),
            "asm_str": ", ".join(f"${op['name']}" for _, op in ops["outs"] + ins),
            "out_ops": [op for _, op in ops["outs"]],
            "in_reg_ops": [op for _, op in ops["reg_ins"]],
            "in_imm_ops": [op for _, op in ops["imm_ins"]],
            "is_terminator": dag.category in ("branch", "jump_ind", "jump_abs"),
            "is_branch": dag.category == "branch",
            "is_call": is_call,
            "is_return": is_return,
            "fixed_fields": fixed_fields,
            "branch_cond": branch_cond,
            "description": instr.metadata.description or "",
            # Provenance for generated comments: the source behavior and the
            # roles (schema-level + per-instruction) that shaped this def.
            "behavior": " ".join(instr.spec.behavior.split()),
            "roles": schema_roles + instr_roles,
        }
        instr_defs.append((instr_name.upper(), instr_info))

    return instr_defs
