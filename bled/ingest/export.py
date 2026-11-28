"""Emit a target-language fragment from the operands of a bounded Bled unit."""
from . import collection_profiles, predicate_database, predicate_machine, predicate_queries, predicate_xml_rdf
from . import predicate_build, predicate_gpu, predicate_graphics, predicate_hdl, remaining_scripts, scalar_compiled, scalar_machine
from . import conductance_modelica, make_variable, record_dynamic, record_sql, scalar_dynamic, scalar_jvm, scalar_queries, scalar_xslt
from . import predicate_cobol_nix, predicate_hcl, predicate_windows, record_hcl, record_perl, scalar_science
from . import nix_observations, predicate_dax, predicate_vendor_gpu, scalar_fortran_csharp, scalar_windows
from . import ladder_comparison, gcode_flag, openqasm_comparison, analog_comparison, predicate_alloy, gcode_increment, predicate_css, html_number, scalar_swift_ts, scalar_build, scalar_modelica, make_comparison, record_lua, xml_dynamic
from . import config_scripts, decimal_dynamic, record_powershell, scalar_hdl, scalar_st
from . import sas_net_input, vendor_net_inputs
from ._target_syntax import TARGETS
from .observe import Unsupported, lower
from .domain_export import emit_observation


def export_unit(unit, target):
    """Emit one observation in the target's native calling or simulation context."""
    if target not in TARGETS:
        raise Unsupported(f"unknown output language: {target}")
    plan = lower(unit)
    if plan.kind == "subtract" and (target == "sas" or target in vendor_net_inputs.TARGETS):
        if plan.args.keys() != {"n"}:
            raise Unsupported("expected a single deduction operand")
        try:
            if target == "sas":
                return sas_net_input.source(plan.args["n"])
            return vendor_net_inputs.source(target, plan.args["n"])
        except ValueError as exc:
            raise Unsupported(str(exc)) from exc
    if plan.kind in collection_profiles.KINDS:
        output = collection_profiles.emit(plan.kind, plan.args, target)
        if output is None:
            raise Unsupported(f"{target} has no output for {plan.kind}")
        return output
    # Existing T-SQL assignments and M fee expressions retain their native calling conventions.
    if target in scalar_windows.TARGETS and plan.kind != TARGETS[target][0]:
        output = scalar_windows.emit(plan, target)
        if output is not None:
            return output
    for writer in (predicate_queries.emit, predicate_machine.emit, predicate_xml_rdf.emit,
                   predicate_database.emit, predicate_build.emit, predicate_gpu.emit,
                   predicate_graphics.emit, predicate_hdl.emit, remaining_scripts.emit,
                   scalar_machine.emit, scalar_compiled.emit, scalar_dynamic.emit,
                   scalar_jvm.emit, scalar_queries.emit, scalar_xslt.emit, make_variable.emit, record_sql.emit,
                   record_dynamic.emit, record_perl.emit, conductance_modelica.emit,
                   predicate_hcl.emit, predicate_windows.emit, scalar_science.emit,
                   record_hcl.emit, predicate_cobol_nix.emit, predicate_dax.emit,
                   predicate_vendor_gpu.emit, scalar_fortran_csharp.emit, nix_observations.emit,
                   scalar_hdl.emit, scalar_st.emit, config_scripts.emit, decimal_dynamic.emit, record_powershell.emit,
                   scalar_swift_ts.emit, scalar_build.emit, scalar_modelica.emit, make_comparison.emit,
                   record_lua.emit, xml_dynamic.emit, html_number.emit, predicate_css.emit, gcode_increment.emit, predicate_alloy.emit, analog_comparison.emit, openqasm_comparison.emit, gcode_flag.emit, ladder_comparison.emit):
        output = writer(plan, target)
        if output is not None:
            return output
    native_kind = TARGETS[target][0]
    profile = target if native_kind == plan.kind else unit["language"]
    # Alternate input examples can lower to an existing host or scan contract.
    if native_kind != plan.kind:
        profile = {"counter": "latex", "predicate": "c", "graph-nodes": "cypher", "nodes": "xpath", "cell": "html", "rung": "ladder", "subtract": "plsql", "move": "gcode",
                   "margin": "css", "current": "verilogams", "bounded-predicate": "alloy", "quantum": "openqasm"}.get(plan.kind, profile)
    _, operand, fixed, syntax = TARGETS[profile]
    args = dict(plan.args)
    value = args.pop(operand)
    if "op" in args:
        op = args.pop("op")
        if op not in (">", ">="):
            raise Unsupported("unsupported comparison")
        syntax = syntax.replace("{OP}", op).replace("{XML_OP}", "&gt;" + op[1:])
        syntax = syntax.replace("{SHELL_OP}", "-ge" if op == ">=" else "-gt")
    if args != fixed:
        raise Unsupported(f"{profile} requires fixed profile operands {fixed!r}")
    if operand in {"wire", "contact", "prerequisite"}:
        names = {"wire": ("d", "alt"), "contact": ("Start", "Enable"),
                 "prerequisite": ("input", "source")}
        allowed = value in names[operand]
    elif operand == "real":
        allowed = type(value) is float and 1.0 <= value <= 9.0
    else:
        allowed = type(value) is int and 1 <= value <= 9
    if not allowed:
        raise Unsupported(f"{operand} outside bounded target profile")
    if native_kind == plan.kind:
        return syntax.replace("{VALUE}", str(value))
    emitted = emit_observation(plan, target)
    if emitted is None:
        raise Unsupported(f"{target} has no output for {plan.kind}")
    return emitted
