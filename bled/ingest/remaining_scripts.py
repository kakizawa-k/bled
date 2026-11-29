"""Emit standalone fee, buffer, decimal, and zero-state quantum observations."""

from textwrap import indent


TARGETS = ("python", "javascript")


def _integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def _function(target, body):
    if target == "python":
        return "def observe(x):\n" + indent(body, "    ") + "\n"
    return "export function observe(x) {\n" + indent(body, "  ") + "\n}\n"


def _fee(args, target):
    if args.keys() != {"n", "op", "yes", "no"} or args["op"] not in (">", ">="):
        return None
    n, yes, no = (args[k] for k in ("n", "yes", "no"))
    if not all(_integer(value, 0, 2**31 - 1) for value in (n, yes, no)):
        return None
    comparison = f"x {args['op']} {n}"
    if target == "python":
        return _function(target, "if type(x) is not int or not 0 <= x < 2**31:\n"
                         "    raise ValueError('expected a nonnegative int32 amount')\n"
                         f"return {yes} if {comparison} else {no}")
    return _function(target, 'if (!Number.isInteger(x) || x < 0 || x >= 2 ** 31) {\n'
                     '  throw new RangeError("expected a nonnegative int32 amount");\n}\n'
                     f"return {comparison} ? {yes} : {no};")


def _store(kind, n, target):
    if target == "python":
        groups = ("if groups != 1:\n"
                  "    raise ValueError('multiple blocks would write the same output positions')\n"
                  if kind == "block-store" else "")
        body = ("buffer, lanes, groups = x['buffer'], x['lanes'], x['groups']\n"
                "if type(buffer) is not list or any(\n"
                "    type(v) is not int or not -2**31 <= v < 2**31 for v in buffer\n):\n"
                "    raise ValueError('expected a signed int32 buffer')\n"
                "if any(type(v) is not int or v <= 0 for v in (lanes, groups)):\n"
                "    raise ValueError('invalid launch range')\n" + groups +
                "count = lanes * groups\n"
                "if count > len(buffer):\n    raise ValueError('invalid launch range')\n"
                f"return [{n}] * count + buffer[count:]")
        return _function(target, body)

    groups = ('if (groups !== 1) {\n'
              '  throw new RangeError("multiple blocks would write the same output positions");\n}\n'
              if kind == "block-store" else "")
    body = ('const {buffer, lanes, groups} = x;\n'
            'const result = Array.isArray(buffer) ? Array.from(buffer) : null;\n'
            'if (!result || result.some(v => !Number.isInteger(v) || v < -(2 ** 31) || v >= 2 ** 31)) {\n'
            '  throw new RangeError("expected a signed int32 buffer");\n}\n'
            'if (![lanes, groups].every(v => Number.isSafeInteger(v) && v > 0)) {\n'
            '  throw new RangeError("invalid launch range");\n}\n' + groups +
            'const count = lanes * groups;\n'
            'if (count > result.length) throw new RangeError("invalid launch range");\n'
            f'return result.fill({n}, 0, count);')
    return _function(target, body)


def _decimal_fit(digits, scale, target):
    if target == "python":
        return ("import re\n\n" + _function(
            target,
            "parts = re.fullmatch(r'-?([0-9]{1,18})(?:\\.([0-9]{1,6}))?', x) if isinstance(x, str) else None\n"
            "if parts is None:\n    raise ValueError('expected a bounded decimal string')\n"
            "whole, fraction = parts.groups(default='')\n"
            f"if fraction[{scale}:].strip('0'):\n    return False\n"
            f"scaled = int(whole + fraction[:{scale}].ljust({scale}, '0'))\n"
            f"return scaled < 10**{digits}"))

    body = (_parse_javascript_decimal(18, signed=True) +
            f'if (/[1-9]/u.test(fraction.slice({scale}))) return false;\n'
            f'const scaled = BigInt(whole + fraction.slice(0, {scale}).padEnd({scale}, "0"));\n'
            f'return scaled < 10n ** {digits}n;')
    return _function(target, body)


def _parse_javascript_decimal(maximum, *, signed):
    sign = "-?" if signed else ""
    pattern = rf"/^{sign}([0-9]{{1,{maximum}}})(?:\.([0-9]{{1,6}}))?$/u"
    return (f'const parts = typeof x === "string" ? {pattern}.exec(x) : null;\n'
            'if (!parts || parts[0] !== x) throw new TypeError("expected a bounded decimal string");\n'
            'const [, whole, fraction = ""] = parts;\n')


def _rounded(digits, scale):
    return _function("javascript", _parse_javascript_decimal(12, signed=False) +
                     f'let scaled = BigInt(whole + fraction.slice(0, {scale}).padEnd({scale}, "0"));\n'
                     f'if (fraction.length > {scale} && fraction[{scale}] >= "5") scaled += 1n;\n'
                     f'if (scaled >= 10n ** {digits + scale}n) return "overflow";\n'
                     f'const text = scaled.toString().padStart({scale + 1}, "0");\n'
                     f'return text.slice(0, -{scale}) + "." + text.slice(-{scale});')


def emit(plan, target):
    """Return source for a supported script observation, or None."""
    if target not in TARGETS:
        return None
    kind, args = plan.kind, plan.args
    if kind == "fee":
        return _fee(args, target)
    if kind in ("block-store", "grid-store") and args.keys() == {"n"} and _integer(args["n"], 0, 2**31 - 1):
        return _store(kind, args["n"], target)
    if kind == "quantum" and target == "javascript" and args.keys() == {"n"} and _integer(args["n"], 1, 256):
        return _function(target, 'if (!Number.isInteger(x) || x < 0 || x > 256) {\n'
                         '  throw new RangeError("expected a bounded observation count");\n}\n'
                         f'return [0, x < {args["n"]} ? 0 : "out-of-range"];')
    if kind in ("decimal-fit", "rounded") and args.keys() == {"digits", "scale"}:
        digits, scale = args["digits"], args["scale"]
        if kind == "decimal-fit" and _integer(digits, 1, 18) and _integer(scale, 1, digits):
            return _decimal_fit(digits, scale, target)
        if kind == "rounded" and target == "javascript" and _integer(digits, 1, 9) and _integer(scale, 1, 6):
            return _rounded(digits, scale)
    return None
