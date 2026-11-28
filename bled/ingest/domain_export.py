"""Additional target representations for bounded, non-predicate observations."""
from xml.sax.saxutils import escape


ARITHMETIC = {"subtract": "-", "counter": "+", "current": "*", "derivative": "*"}
SCALAR_TARGETS = {"python", "javascript", "sql", "pascal", "ocaml", "fortran"}


def _scalar(kind, n, target):
    real = kind in ("current", "derivative")
    expression = f"x {ARITHMETIC[kind]} {n}"
    if target == "python":
        return f"def observe(x):\n    return {expression}\n"
    if target == "javascript":
        return f"export function observe(x) {{ return {expression}; }}\n"
    if target == "sql":
        return f"SELECT :x {ARITHMETIC[kind]} {n};\n"
    if target == "pascal":
        dtype = "Double" if real else "Int64"
        return f"function Observe(x: {dtype}): {dtype};\nbegin\n  Observe := {expression};\nend;\n"
    if target == "ocaml":
        return f"let observe x = x *. {n}.0\n" if real else f"let observe x = {expression}\n"
    dtype, precision = ("real", "real64") if real else ("integer", "int64")
    return (f"module observation\n  use iso_fortran_env, only: {precision}\n  implicit none\ncontains\n"
            f"  pure function observe(x) result(y)\n    {dtype}({precision}), intent(in) :: x\n"
            f"    {dtype}({precision}) :: y\n    y = {expression}{'.0' if real else ''}_{precision}\n  end function\nend module\n")


def _xml(plan, target):
    a = plan.args
    path = f"/{a['root']}/{a['child']}[@{a['field']} {a['op']} {a['n']}]"
    if plan.kind == "first-text" and target == "xpath":
        return f"string(({path})[1])"
    if plan.kind == "nodes" and target == "xslt":
        return ('<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">'
                '<xsl:template match="/"><items>'
                f'<xsl:for-each select="{escape(path)}"><item><xsl:value-of select="."/></item>'
                '</xsl:for-each></items></xsl:template></xsl:stylesheet>')
    return None


def _python(plan):
    a, kind = plan.args, plan.kind
    if kind == "rounded":
        return ("from decimal import Decimal, ROUND_HALF_UP\n\n"
                "def observe(amount):\n"
                f"    cents = Decimal(1).scaleb(-{a['scale']})\n"
                "    value = Decimal(amount).quantize(cents, rounding=ROUND_HALF_UP)\n"
                f"    return 'overflow' if value >= 10 ** {a['digits']} else format(value, 'f')\n")
    if kind == "add32":
        body = f"return (x[{a['source']!r}] + {a['n']}) & 0xffffffff"
    elif kind in ("variable", "attribute"):
        value = str(a["n"]) if kind == "variable" else a["n"]
        body = f"return {{{a['key']!r}: {value!r}}}.get(x)"
    elif kind == "edge":
        body = ("previous, q = 0, None\n    samples = []\n    for tick in x:\n"
                "        if tick['clk'] and not previous:\n"
                f"            q = tick[{a['wire']!r}]\n"
                "        if q is None:\n            raise ValueError('expected initial rising edge')\n"
                "        samples.append(q)\n        previous = tick['clk']\n    return samples")
    elif kind == "rung":
        body = f"return [{{{a['coil']!r}: scan[{a['contact']!r}]}} for scan in x]"
    elif kind == "move":
        body = (f"position = {a['n']} + (x['x'] if x['mode'] == 'G91' else 0)\n"
                f"    return [position, x['y'], {a['feed']}]")
    elif kind == "store":
        body = ("out = x['buffer'].copy()\n    start = x['offset']\n"
                f"    for i in range(start, start + x['count']):\n        out[i] = {a['n']}\n    return out")
    elif kind == "quantum":
        body = (f"register = [0] * {a['n']}\n"
                "    return [register[0], register[x] if 0 <= x < len(register) else 'out-of-range']")
    else:
        return None
    return "def observe(x):\n    " + body + "\n"


def _javascript(plan):
    a, kind = plan.args, plan.kind
    if kind == "add32":
        body = f"return (x.{a['source']} + {a['n']}) >>> 0;"
    elif kind in ("variable", "attribute"):
        value = repr(str(a["n"])) if kind == "variable" else str(a["n"])
        body = f"return x === '{a['key']}' ? {value} : null;"
    elif kind == "edge":
        body = ("let previous = 0, q;\n  return x.map(tick => {\n"
                f"    if (tick.clk && !previous) q = tick.{a['wire']};\n"
                "    if (q === undefined) throw new Error('expected initial rising edge');\n"
                "    previous = tick.clk;\n    return q;\n  });")
    elif kind == "rung":
        body = f"return x.map(scan => ({{{a['coil']}: scan.{a['contact']}}}));"
    elif kind == "move":
        body = f"return [{a['n']} + (x.mode === 'G91' ? x.x : 0), x.y, {a['feed']}];"
    elif kind == "store":
        body = f"return x.buffer.slice().fill({a['n']}, x.offset, x.offset + x.count);"
    else:
        return None
    return "export function observe(x) {\n  " + body + "\n}\n"


def emit_observation(plan, target):
    """Operands have already passed the source profile's field and value checks."""
    if plan.kind in ("position", "pixel", "invocations") and target in ("python", "javascript"):
        from .shader_scripts import emit
        return emit(plan, target)
    if plan.kind in ("echo-if", "awk", "outdated", "cell", "margin", "bounded-predicate"):
        from .host_scripts import emit
        return emit(plan, target)
    if plan.kind in ("select", "graph-nodes", "bindings", "filter-rows"):
        from .query_scripts import emit
        return emit(plan, target)
    if target == "st" and plan.kind == "rung":
        return ("FUNCTION Motor : BOOL\nVAR_INPUT Start, Enable : BOOL; END_VAR\n"
                f"{plan.args['coil']} := {plan.args['contact']};\nEND_FUNCTION\n")
    if target == "opencl" and plan.kind in ("grid-store", "block-store"):
        index = "get_global_id(0)" if plan.kind == "grid-store" else "get_local_id(0)"
        return ("__kernel void scale(__global int *out) {\n"
                f"    out[{index}] = {plan.args['n']};\n}}\n")
    if plan.kind in ARITHMETIC and target in SCALAR_TARGETS:
        return _scalar(plan.kind, plan.args["n"], target)
    if plan.kind in ("first-text", "nodes"):
        if target in ("python", "javascript"):
            from .xml_scripts import emit
            return emit(plan, target)
        return _xml(plan, target)
    if target == "python":
        return _python(plan)
    if target == "javascript":
        return _javascript(plan)
    return None
