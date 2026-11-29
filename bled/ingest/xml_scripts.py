"""Standalone XML element selection in Python and JavaScript."""
import json


def emit(plan, target):
    if plan.kind not in ("nodes", "first-text") or target not in ("python", "javascript"):
        return None
    args = plan.args
    root, child, field = (args[k] for k in ("root", "child", "field"))
    op, n = args["op"], args["n"]
    first = plan.kind == "first-text"
    if target == "python":
        match = "return text" if first else "values.append(text)"
        result = "''" if first else "values"
        return ("from xml.etree import ElementTree\n\n"
                "def observe(xml):\n"
                "    if '<!DOCTYPE' in xml:\n        raise ValueError('expected XML without a DTD')\n"
                "    parent = ElementTree.fromstring(xml)\n"
                + ("" if first else "    values = []\n")
                + f"    if parent.tag == {root!r}:\n        for node in parent:\n"
                  f"            amount = node.get({field!r})\n"
                  f"            if node.tag == {child!r} and amount is not None and int(amount) {op} {n}:\n"
                  f"                text = ''.join(node.itertext())\n                {match}\n    return {result}\n")
    match = "return node.textContent;" if first else "values.push(node.textContent);"
    result = "''" if first else "values"
    return ("export function observe(document) {\n"
            "  if (document.doctype) throw new Error('expected XML without a DTD');\n"
            "  const parent = document.documentElement;\n" + ("" if first else "  const values = [];\n")
            + f"  if (parent.namespaceURI === null && parent.localName === {json.dumps(root)}) {{\n"
              "    for (const node of parent.children) {\n"
              f"      if (node.namespaceURI !== null || node.localName !== {json.dumps(child)}) continue;\n"
              f"      const amount = node.getAttribute({json.dumps(field)});\n"
              f"      if (amount !== null && BigInt(amount) {op} {n}n) {{\n        {match}\n      }}\n"
              f"    }}\n  }}\n  return {result};\n}}\n")
