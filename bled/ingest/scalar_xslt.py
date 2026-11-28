"""XSLT 1.0 integer and Boolean results from <request amount="..."/>."""
from xml.etree import ElementTree as ET


def emit(plan, target):
    if target != "xslt":
        return None
    kind, args = plan.kind, plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    operators = {"counter": "+", "subtract": "-", "invocations": "*"}
    if kind in operators:
        if set(args) != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        expression = f"$x {operators[kind]} {n}"
    elif kind in ("predicate", "bounded-predicate", "fee"):
        fields = {"n", "op", "yes", "no"} if kind == "fee" else {"n", "op"}
        if set(args) != fields or args["op"] not in (">=", ">") or (kind == "bounded-predicate" and n > 15):
            return None
        expression = f"$x {args['op']} {n}"
    else:
        return None

    style = ET.Element("xsl:stylesheet", {"xmlns:xsl": "http://www.w3.org/1999/XSL/Transform", "version": "1.0"})
    template = ET.SubElement(style, "xsl:template", match="/")
    ET.SubElement(template, "xsl:variable", name="x", select="number(/request/@amount)")
    is_boolean = kind in ("predicate", "bounded-predicate")
    result = ET.SubElement(template, "result", type="boolean" if is_boolean else "integer")
    if kind == "fee":
        if any(type(args[k]) is not int or not 0 <= args[k] < 2**31 for k in ("yes", "no")):
            return None
        choose = ET.SubElement(result, "xsl:choose")
        ET.SubElement(choose, "xsl:when", test=expression).text = str(args["yes"])
        ET.SubElement(choose, "xsl:otherwise").text = str(args["no"])
    else:
        select = expression if is_boolean else f"format-number({expression}, '0')"
        ET.SubElement(result, "xsl:value-of", select=select)
    ET.indent(style)
    return ET.tostring(style, encoding="unicode") + "\n"
