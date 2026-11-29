"""Emit the bounded Verilog-AMS conductance as a two-terminal Modelica component."""


def emit(plan, target):
    if target != "modelica" or plan.kind != "current" or plan.args.keys() != {"n"}:
        return None
    gain = plan.args["n"]
    if type(gain) is not int or not 1 <= gain <= 9:
        return None
    return ("model BledConductance\n"
            "  connector Pin\n"
            '    Real v(unit="V");\n'
            '    flow Real i(unit="A");\n'
            "  end Pin;\n"
            "  Pin p, n;\n"
            f'  final parameter Real G(unit="S") = {gain}.0;\n'
            '  Real voltage(unit="V");\n'
            '  Real current(unit="A");\n'
            "equation\n"
            "  voltage = p.v - n.v;\n"
            "  current = G * voltage;\n"
            "  p.i = current;\n"
            "  n.i = -current;\n"
            "end BledConductance;\n")
