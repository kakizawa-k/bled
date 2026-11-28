"""Emit exact representability checks for fixed-point decimal declarations."""


def emit(plan, target):
    if plan.kind != "decimal-fit" or target not in ("ruby", "php"):
        return None
    if plan.args.keys() != {"digits", "scale"}:
        return None
    digits, scale = plan.args["digits"], plan.args["scale"]
    if type(digits) is not int or type(scale) is not int or not 1 <= scale <= digits <= 18:
        return None

    # Treat the two fields as digit strings so the full 18-digit range is exact.
    pattern = r"\A-?([0-9]{1,18})(?:\.([0-9]{1,6}))?\z"
    if target == "ruby":
        return (
            "def observe(x)\n"
            f"  parts = /{pattern}/.match(x) if x.is_a?(String)\n"
            '  raise ArgumentError, "expected a bounded decimal string" unless parts\n'
            '  whole = parts[1].sub(/\\A0+/, "")\n'
            "  fraction = parts[2].to_s\n"
            f"  whole.length <= {digits - scale} && !fraction[{scale}..].to_s.match?(/[1-9]/)\n"
            "end\n"
        )
    return (
        "<?php\ndeclare(strict_types=1);\n\n"
        "function observe(mixed $x): bool {\n"
        f"    if (!is_string($x) || !preg_match('/{pattern}/', $x, $parts)) {{\n"
        '        throw new InvalidArgumentException("expected a bounded decimal string");\n'
        "    }\n"
        '    $whole = ltrim($parts[1], "0");\n'
        '    $fraction = $parts[2] ?? "";\n'
        f'    return strlen($whole) <= {digits - scale} && trim(substr($fraction, {scale}), "0") === "";\n'
        "}\n"
    )
