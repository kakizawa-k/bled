"""Native Ruby, PHP, and Perl lookups for bounded named configuration."""

import re


TARGETS = ("ruby", "php", "perl")
KINDS = ("variable", "attribute")
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")


def emit(plan, target):
    """Look up the exact key and preserve the source's string or integer type."""
    if target not in TARGETS or plan.kind not in KINDS or plan.args.keys() != {"key", "n"}:
        return None
    key, n = plan.args["key"], plan.args["n"]
    if type(key) is not str or not IDENTIFIER.fullmatch(key) or type(n) is not int or not 0 <= n < 10**9:
        return None
    string = plan.kind == "variable"
    value = f'"{n}"' if string else str(n)
    if target == "ruby":
        return f'def observe(key)\n  values = {{ "{key}" => {value} }}\n  values[key]\nend\n'
    if target == "php":
        dtype = "string" if string else "int"
        return (
            '<?php\ndeclare(strict_types=1);\n\n'
            f'function observe(string $key): ?{dtype} {{\n'
            f'    $values = ["{key}" => {value}];\n'
            '    return $values[$key] ?? null;\n}\n'
        )
    return (
        'use strict;\nuse warnings;\n\nsub observe {\n'
        '    my ($key) = @_;\n'
        f'    my %values = ("{key}" => {value});\n'
        '    return $values{$key};\n}\n\n1;\n'
    )
