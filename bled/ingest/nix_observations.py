"""Standalone Nix functions for bounded record and signed integer observations."""

from .record_dynamic import KINDS as RECORDS, _valid


INTEGERS = {
    "subtract": (-2**30, 2**30), "counter": (-2**30, 2**30), "fee": (0, 2**31 - 1),
    "bounded-predicate": (-16, 15), "invocations": (0, 256),
}
SCALARS = tuple(INTEGERS)
OPERATORS = {"subtract": "-", "counter": "+", "invocations": "*"}


def _record(kind, args):
    if kind == "outdated":
        return f'let built = x.build or null; in built == null || built < x."{args["prerequisite"]}"'
    comparison = f"{args['op']} {args['n']}"
    if kind == "echo-if":
        return (
            "if builtins.isInt x && x >= 0 && x <= 2147483647\n"
            f'then (if x {comparison} then [ "free" ] else [ ])\n'
            'else throw "expected a nonnegative int32"'
        )
    if kind == "bindings":
        return (
            "let\n"
            "  triples = builtins.attrValues (builtins.foldl' (seen: triple:\n"
            "    seen // { ${builtins.toJSON triple} = triple; }) { } x);\n"
            "  selected = builtins.filter (triple:\n"
            '    builtins.elemAt triple 1 == "urn:amount"\n'
            f"    && builtins.elemAt triple 2 {comparison}) triples;\n"
            "in builtins.sort builtins.lessThan (builtins.map (triple: builtins.elemAt triple 0) selected)"
        )
    if kind == "awk":
        return (
            "builtins.concatMap (line:\n"
            "  let\n"
            '    fields = builtins.filter (field: builtins.isString field && field != "")\n'
            '      (builtins.split "[ \\t]+" line);\n'
            '    matched = builtins.match "([+-]?)0*([1-9][0-9]*|0)"\n'
            f"      (builtins.elemAt fields {args['fieldno'] - 1});\n"
            "    digits = builtins.elemAt matched 1;\n"
            "    magnitude = if builtins.stringLength digits > 10 then 2147483648\n"
            "      else builtins.fromJSON digits;\n"
            '    amount = if builtins.elemAt matched 0 == "-" then 0 - magnitude else magnitude;\n'
            '  in if matched == null then throw "expected an integer field"\n'
            f"     else if amount {comparison} then [ (builtins.elemAt fields {args['printno'] - 1}) ]\n"
            "     else [ ]) x"
        )
    rows = f'x."{args["table"]}"' if kind == "select" else "x"
    field = args["field"] if kind == "select" else "amount"
    projection = args["projection"] if kind == "select" else "id"
    result = "selected" if kind == "filter-rows" else (
        f'builtins.sort builtins.lessThan (builtins.map (row: row."{projection}") selected)'
    )
    return (
        "let selected = builtins.filter (row:\n"
        f'      let amount = row."{field}" or null;\n'
        f"      in if amount == null then false else if builtins.isInt amount then amount {comparison}\n"
        f'         else throw "expected an integer amount") {rows};\n'
        f"in {result}"
    )


def _scalar(kind, args):
    constant = args.get("n")
    lo, hi = {"bounded-predicate": (-16, 15), "invocations": (1, 256)}.get(kind, (0, 2**31 - 1))
    if type(constant) is not int or not lo <= constant <= hi:
        return None
    if kind in OPERATORS:
        expression = f"x {OPERATORS[kind]} {constant}" if args.keys() == {"n"} else None
    elif kind == "bounded-predicate":
        operator = args.get("op")
        expression = f"x {operator} {constant}" if args.keys() == {"n", "op"} and operator in (">", ">=") else None
    elif args.keys() == {"n", "op", "yes", "no"} and args["op"] in (">", ">="):
        yes, no = args.get("yes"), args.get("no")
        if any(type(fee) is not int or not 0 <= fee < 2**31 for fee in (yes, no)):
            return None
        expression = f"if x {args['op']} {constant} then {yes} else {no}"
    else:
        return None
    if expression is None:
        return None
    lo, hi = INTEGERS[kind]
    return (
        f"if builtins.isInt x && x >= {lo} && x <= {hi}\n"
        f"then {expression}\n"
        'else throw "expected an in-range integer"'
    )


def emit(plan, target):
    """Return a native Nix function or None outside the record and integer profiles."""
    if target != "nix":
        return None
    kind, args = plan.kind, plan.args
    if kind in RECORDS and _valid(kind, args):
        body = _record(kind, args)
    elif kind in SCALARS:
        body = _scalar(kind, args)
    else:
        return None
    return "x:\n" + "".join("  " + line + "\n" for line in body.splitlines()) if body is not None else None
