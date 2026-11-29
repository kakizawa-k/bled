"""Execute standalone stylesheets using XML input and typed result elements."""
import re

from bled.ingest.observe import Plan
from bled.ingest.scalar_xslt import emit
from layer3_domains import runtime


def execute(target, source, kind, inputs):
    from lxml import etree
    if target != "xslt":
        raise ValueError(target)
    transform = etree.XSLT(etree.fromstring(source.encode()), access_control=etree.XSLTAccessControl.DENY_ALL)
    is_boolean = kind in ("predicate", "bounded-predicate")
    required = "boolean" if is_boolean else "integer"
    out = []
    for value in inputs:
        if type(value) is not int:
            raise ValueError("expected integer XML input")
        root = transform(etree.Element("request", amount=str(value))).getroot()
        if root is None or root.tag != "result" or root.attrib != {"type": required} or len(root):
            raise ValueError("invalid typed XSLT result")
        text = root.text or ""
        if is_boolean and text in ("true", "false"):
            out.append(text == "true")
        elif not is_boolean and re.fullmatch(r"-?(0|[1-9][0-9]*)", text):
            out.append(int(text))
        else:
            raise ValueError("invalid XSLT scalar value")
    return out


def controls():
    probes = [
        (Plan("predicate", {"n": 2**31 - 2, "op": ">"}), [0, 2**31-2, 2**31-1], [False, False, True]),
        (Plan("bounded-predicate", {"n": 9, "op": ">="}), [-16, 8, 9, 15], [False, False, True, True]),
        (Plan("fee", {"n": 9, "op": ">", "yes": 5, "no": 10}), [8, 9, 10], [10, 10, 5]),
        (Plan("subtract", {"n": 9}), [-2**30, 0, 9], [-1073741833, -9, 0]),
        (Plan("counter", {"n": 10}), [-10, 2**30], [0, 1073741834]),
        (Plan("invocations", {"n": 12}), [0, 1, 256], [0, 12, 3072]),
    ]
    for plan, inputs, expected in probes:
        source = emit(plan, "xslt")
        if execute("xslt", source, plan.kind, inputs) != expected:
            raise ValueError(f"XSLT boundary mismatch for {plan.kind}")
        wrong_field = source.replace("/request/@amount", "/request/@missing")
        try:
            observed = execute("xslt", wrong_field, plan.kind, inputs)
        except ValueError:
            continue
        if observed == expected:
            raise ValueError(f"ignored XSLT input mutation for {plan.kind}")
