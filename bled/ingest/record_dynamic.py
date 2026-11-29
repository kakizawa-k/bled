"""Native Ruby and PHP functions for bounded record and host observations."""

import re


TARGETS = ("ruby", "php")
KINDS = ("select", "graph-nodes", "bindings", "filter-rows", "echo-if", "awk", "outdated")
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")


def _valid(kind, args):
    if kind == "outdated":
        key = args.get("prerequisite")
        return args.keys() == {"prerequisite"} and type(key) is str and bool(IDENTIFIER.fullmatch(key))
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31 or args.get("op") not in (">", ">="):
        return False
    if kind == "select":
        names = ("table", "field", "projection")
        return (args.keys() == {"op", "n", *names}
                and all(type(args[key]) is str and IDENTIFIER.fullmatch(args[key]) for key in names))
    if kind == "awk":
        return (args.keys() == {"op", "n", "fieldno", "printno"}
                and all(type(args[key]) is int and 1 <= args[key] <= 256 for key in ("fieldno", "printno")))
    return args.keys() == {"op", "n"}


def _ruby(kind, args):
    if kind == "outdated":
        return f'built = x["build"]\nbuilt.nil? || built < x.fetch("{args["prerequisite"]}")'
    comparison = f"{args['op']} {args['n']}"
    if kind == "echo-if":
        return f'x {comparison} ? ["free"] : []'
    if kind == "bindings":
        return ('x.uniq.filter_map do |subject, predicate, amount|\n'
                f'  subject if predicate == "urn:amount" && amount {comparison}\nend.sort')
    if kind == "awk":
        return ("x.filter_map do |line|\n"
                "  fields = line.scan(/[^ \\t]+/)\n"
                f"  fields.fetch({args['printno'] - 1}) if Integer(fields.fetch({args['fieldno'] - 1}), 10) {comparison}\nend")
    rows = f'x.fetch("{args["table"]}")' if kind == "select" else "x"
    field = args["field"] if kind == "select" else "amount"
    projection = args["projection"] if kind == "select" else "id"
    result = "selected" if kind == "filter-rows" else f'selected.map {{ |row| row.fetch("{projection}") }}.sort'
    return (f"selected = {rows}.select do |row|\n"
            f'  amount = row["{field}"]\n'
            "  next false if amount.nil?\n"
            '  raise TypeError, "expected an integer amount" unless amount.instance_of?(Integer)\n'
            f"  amount {comparison}\nend\n{result}")


def _php(kind, args):
    if kind == "outdated":
        return f'$built = $x->build ?? null;\nreturn $built === null || $built < $x->{{"{args["prerequisite"]}"}};'
    comparison = f"{args['op']} {args['n']}"
    if kind == "echo-if":
        return f'return $x {comparison} ? ["free"] : [];'
    if kind == "bindings":
        return ('$triples = [];\n'
                'foreach ($x as $triple) {\n'
                '    $triples[json_encode($triple, JSON_THROW_ON_ERROR)] = $triple;\n'
                '}\n$selected = [];\n'
                'foreach ($triples as [$subject, $predicate, $amount]) {\n'
                f'    if ($predicate === "urn:amount" && $amount {comparison}) {{\n'
                '        $selected[] = $subject;\n    }\n}\n'
                'sort($selected, SORT_STRING);\nreturn $selected;')
    if kind == "awk":
        return ('$selected = [];\nforeach ($x as $line) {\n'
                '    $fields = preg_split("/[ \\t]+/", trim($line, " \\t"), -1, PREG_SPLIT_NO_EMPTY);\n'
                f'    $field = $fields[{args["fieldno"] - 1}];\n'
                '    if (!preg_match("/^[+-]?[0-9]+$/D", $field)) {\n'
                '        throw new InvalidArgumentException("expected an integer field");\n    }\n'
                f'    if ((int) $field {comparison}) {{\n'
                f'        $selected[] = $fields[{args["printno"] - 1}];\n    }}\n}}\nreturn $selected;')
    rows = f'$x->{{"{args["table"]}"}}' if kind == "select" else "$x"
    field = args["field"] if kind == "select" else "amount"
    projection = args["projection"] if kind == "select" else "id"
    value = "$row" if kind == "filter-rows" else f'$row->{{"{projection}"}}'
    sort = "" if kind == "filter-rows" else "sort($selected, SORT_STRING);\n"
    return (f"$selected = [];\nforeach ({rows} as $row) {{\n"
            f'    $amount = $row->{{"{field}"}} ?? null;\n'
            "    if ($amount === null) continue;\n"
            '    if (!is_int($amount)) throw new TypeError("expected an integer amount");\n'
            f"    if ($amount {comparison}) {{\n"
            f"        $selected[] = {value};\n    }}\n}}\n" + sort + "return $selected;")


def emit(plan, target):
    """Emit a typed PHP function or a Ruby function on native arrays and maps."""
    if target not in TARGETS or plan.kind not in KINDS or not _valid(plan.kind, plan.args):
        return None
    kind = plan.kind
    if target == "ruby":
        body = "\n".join("  " + line for line in _ruby(kind, plan.args).splitlines())
        return f"def observe(x)\n{body}\nend\n"
    body = "\n".join("    " + line for line in _php(kind, plan.args).splitlines())
    argument = {"echo-if": "int", "select": "stdClass", "outdated": "stdClass"}.get(kind, "array")
    result = "bool" if kind == "outdated" else "array"
    return ("<?php\ndeclare(strict_types=1);\n\n"
            f"function observe({argument} $x): {result} {{\n{body}\n}}\n")
