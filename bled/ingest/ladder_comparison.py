"""PLCopen LD project with a rail-enabled DINT comparison and a result coil."""
import re

from . import PLC


KINDS = ("predicate", "bounded-predicate")
TARGETS = ("ladder",)
MAX_AMOUNT = 2**31 - 1


def _project(block, first, second):
    def input_variable(index, y, expression):
        return (f'          <inVariable localId="{index}" height="26" width="115">\n'
                f'            <position x="20" y="{y}"/>\n'
                '            <connectionPointOut><relPosition x="115" y="13"/></connectionPointOut>\n'
                f'            <expression>{expression}</expression>\n'
                '          </inVariable>\n')

    def pin(name, y, ref):
        source_x = 13 if ref == 1 else 135
        return (f'              <variable formalParameter="{name}"><connectionPointIn>'
                f'<relPosition x="0" y="{y}"/><connection refLocalId="{ref}">'
                f'<position x="160" y="{12 + y}"/><position x="{source_x}" y="{12 + y}"/></connection>'
                '</connectionPointIn></variable>\n')

    return (
        f'<project xmlns="{PLC}">\n'
        '  <fileHeader companyName="Bled" productName="Comparator" productVersion="1" creationDateTime="2020-01-01T00:00:00"/>\n'
        '  <contentHeader name="Comparator"><coordinateInfo>'
        '<fbd><scaling x="1" y="1"/></fbd><ld><scaling x="1" y="1"/></ld><sfc><scaling x="1" y="1"/></sfc>'
        '</coordinateInfo></contentHeader>\n'
        '  <types><dataTypes/><pous><pou name="FreeFee" pouType="function">\n'
        '    <interface><returnType><BOOL/></returnType><inputVars><variable name="Amount">'
        '<type><DINT/></type></variable></inputVars></interface>\n'
        '    <body><LD>\n'
        '          <leftPowerRail localId="1" width="3" height="25"><position x="10" y="12"/>'
        '<connectionPointOut formalParameter=""><relPosition x="3" y="13"/></connectionPointOut></leftPowerRail>\n'
        + input_variable(2, 42, first) + input_variable(3, 72, second)
        + f'          <block localId="4" typeName="{block}" width="70" height="85">\n'
        '            <position x="160" y="12"/>\n'
        '            <inputVariables>\n' + pin("EN", 13, 1) + pin("IN1", 43, 2) + pin("IN2", 73, 3)
        + '            </inputVariables><inOutVariables/>\n'
        '            <outputVariables><variable formalParameter="ENO"><connectionPointOut>'
        '<relPosition x="70" y="13"/></connectionPointOut></variable><variable formalParameter="OUT"><connectionPointOut>'
        '<relPosition x="70" y="43"/></connectionPointOut></variable></outputVariables>\n'
        '          </block>\n'
        '          <coil localId="5" width="30" height="26"><position x="270" y="42"/>'
        '<connectionPointIn><relPosition x="0" y="13"/><connection refLocalId="4" formalParameter="OUT">'
        '<position x="270" y="55"/><position x="230" y="55"/></connection>'
        '</connectionPointIn><connectionPointOut><relPosition x="30" y="13"/></connectionPointOut>'
        '<variable>FreeFee</variable></coil>\n'
        '    </LD></body></pou></pous></types>\n'
        '  <instances><configurations/></instances>\n'
        '</project>\n'
    )


def source(n):
    if type(n) is not int or not 0 <= n <= MAX_AMOUNT:
        raise ValueError("expected a nonnegative DINT threshold")
    return _project("LE", f"DINT#{n}", "Amount")


def emit(plan, target):
    if target not in TARGETS or plan.kind not in KINDS or plan.args.keys() != {"op", "n"}:
        return None
    op, n = plan.args["op"], plan.args["n"]
    low, high = (-16, 15) if plan.kind == "bounded-predicate" else (0, MAX_AMOUNT)
    if type(n) is not int or not low <= n <= high or op not in (">", ">="):
        return None
    return _project("GE" if op == ">=" else "GT", "Amount", f"DINT#{n}")


def operands(language, tree):
    """Match the declared widths, fixed wiring and the numeric operand in the project."""
    if language != "ladder":
        return None
    from .collection_profiles import _capture

    marker = "DINT#4711"
    for block, op, first, second in (("LE", ">=", marker, "Amount"), ("LT", ">", marker, "Amount"),
                                      ("GE", ">=", "Amount", marker), ("GT", ">", "Amount", marker)):
        literal = _capture(language, marker, _project(block, first, second), tree)
        if literal is not None and re.fullmatch(r"DINT#(?:0|[1-9][0-9]{0,9})", literal):
            n = int(literal[5:])
            if n <= MAX_AMOUNT:
                return "predicate", {"op": op, "n": n}
    return None
