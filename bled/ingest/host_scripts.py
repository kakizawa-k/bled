"""Standalone script backends for bounded shell, document and Alloy observations."""
import json


KINDS = frozenset({"echo-if", "awk", "outdated", "cell", "margin", "bounded-predicate"})


def _integer_domain(kind):
    if kind == "bounded-predicate":
        return -16, 15, "expected a signed 5-bit Alloy integer"
    return 0, 2**31 - 1, "expected a nonnegative int32"


def _python(kind, a):
    if kind in ("echo-if", "bounded-predicate"):
        lo, hi, message = _integer_domain(kind)
        test = f"x {a['op']} {a['n']}"
        value = f"['free'] if {test} else []" if kind == "echo-if" else test
        return ("def observe(x):\n"
                f"    if type(x) is not int or not {lo} <= x <= {hi}:\n"
                f"        raise ValueError({message!r})\n"
                f"    return {value}\n")
    if kind == "awk":
        return ("def observe(x):\n"
                "    rows = (line.split() for line in x)\n"
                f"    return [row[{a['printno'] - 1}] for row in rows\n"
                f"            if int(row[{a['fieldno'] - 1}]) {a['op']} {a['n']}]\n")
    if kind == "outdated":
        return ("def observe(x):\n"
                "    built = x.get('build')\n"
                f"    return built is None or built < x[{a['prerequisite']!r}]\n")
    if kind == "cell":
        return ("def observe(x):\n"
                "    if not isinstance(x, list) or len(x) != 2 or not all(type(i) is int and i >= 0 for i in x):\n"
                "        raise ValueError('expected [row index, cell index]')\n"
                f"    return [{a['span']}, {a['text']!r}] if x == [0, 0] else None\n")
    return ("def observe(x):\n"
            "    inline = x.get('inline')\n"
            "    if inline is not None:\n"
            "        return inline\n"
            f"    return {a['n']} if {a['class']!r} in x['classes'] else x['base']\n")


def _javascript(kind, a):
    if kind in ("echo-if", "bounded-predicate"):
        lo, hi, message = _integer_domain(kind)
        test = f"x {a['op']} {a['n']}"
        value = f"{test} ? ['free'] : []" if kind == "echo-if" else test
        body = (f"if (!Number.isInteger(x) || x < {lo} || x > {hi}) {{\n"
                f"    throw new RangeError({json.dumps(message)});\n"
                f"  }}\n  return {value};")
    elif kind == "awk":
        body = ("const rows = x.map(line => line.match(/[^ \\t]+/g));\n"
                f"  return rows.filter(row => Number(row[{a['fieldno'] - 1}]) {a['op']} {a['n']})\n"
                f"    .map(row => row[{a['printno'] - 1}]);")
    elif kind == "outdated":
        body = f"return x.build == null || x.build < x[{json.dumps(a['prerequisite'])}];"
    elif kind == "cell":
        body = ("if (!Array.isArray(x) || x.length !== 2 || !x.every(i => Number.isInteger(i) && i >= 0)) {\n"
                "    throw new RangeError('expected [row index, cell index]');\n"
                "  }\n"
                f"  return x[0] === 0 && x[1] === 0 ? [{a['span']}, {json.dumps(a['text'])}] : null;")
    else:
        body = f"return x.inline ?? (x.classes.includes({json.dumps(a['class'])}) ? {a['n']} : x.base);"
    return "export function observe(x) {\n  " + body + "\n}\n"


def emit(plan, target):
    """Render a validated host observation as a standalone observe(x) function."""
    if plan.kind not in KINDS:
        return None
    if target == "python":
        return _python(plan.kind, plan.args)
    if target == "javascript":
        return _javascript(plan.kind, plan.args)
    return None
