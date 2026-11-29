"""Standalone script backends for bounded table, node and RDF query plans.

The observation inputs carry string IDs or IRIs and JSON-safe integer amounts.
Table and node rows represent missing amounts with null. Cypher takes Order
nodes only, and SAS returns the whole selected row in input order.
"""
import json


KINDS = frozenset({"select", "graph-nodes", "bindings", "filter-rows"})

# The reference harnesses sort the bags with Python's code-point ordering.
# JavaScript's built-in sort uses UTF-16 order for supplementary characters.
_JS_CODE_POINT_ORDER = """\
function compareText(left, right) {
  const a = Array.from(left), b = Array.from(right);
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    const difference = a[i].codePointAt(0) - b[i].codePointAt(0);
    if (difference !== 0) return difference;
  }
  return a.length - b.length;
}

"""


def _python(kind, args):
    comparison = f"{args['op']} {args['n']}"
    if kind == "bindings":
        return ("def observe(x):\n"
                "    triples = {tuple(triple) for triple in x}\n"
                "    return sorted(subject for subject, predicate, value in triples\n"
                f"                  if predicate == 'urn:amount' and value {comparison})\n")
    if kind == "select":
        rows = f"x[{args['table']!r}]"
        amount = f"row[{args['field']!r}]"
        output = f"row[{args['projection']!r}]"
    else:
        rows, amount = "x", "row['amount']"
        output = "row['id']" if kind == "graph-nodes" else "row"
    selected = f"{output} for row in {rows} if {amount} is not None and {amount} {comparison}"
    expression = f"[{selected}]" if kind == "filter-rows" else f"sorted({selected})"
    return f"def observe(x):\n    return {expression}\n"


def _javascript(kind, args):
    comparison = f"{args['op']} {args['n']}"
    if kind == "bindings":
        # The JSON ABI carries IRI strings and integer amounts. Serializing the
        # triple gives a collision-free set key within that bounded domain.
        return (_JS_CODE_POINT_ORDER + "export function observe(x) {\n"
                "  const seen = new Set(), selected = [];\n"
                "  for (const triple of x) {\n"
                "    const [subject, predicate, value] = triple;\n"
                f"    if (predicate === 'urn:amount' && value {comparison}) {{\n"
                "      const key = JSON.stringify(triple);\n"
                "      if (!seen.has(key)) selected.push(subject);\n"
                "      seen.add(key);\n"
                "    }\n"
                "  }\n"
                "  return selected.sort(compareText);\n}\n")
    if kind == "select":
        rows = f"x[{json.dumps(args['table'])}]"
        amount = f"row[{json.dumps(args['field'])}]"
        output = f"row[{json.dumps(args['projection'])}]"
    else:
        rows, amount, output = "x", "row.amount", "row.id"
    filtered = f"{rows}.filter(row => {amount} !== null && {amount} {comparison})"
    if kind == "filter-rows":
        return f"export function observe(x) {{\n  return {filtered};\n}}\n"
    return (_JS_CODE_POINT_ORDER + "export function observe(x) {\n"
            f"  return {filtered}\n"
            f"    .map(row => {output}).sort(compareText);\n}}\n")


def emit(plan, target):
    """Render a validated query plan as a native observe(x) function."""
    if plan.kind not in KINDS:
        return None
    if target == "python":
        return _python(plan.kind, plan.args)
    if target == "javascript":
        return _javascript(plan.kind, plan.args)
    return None
