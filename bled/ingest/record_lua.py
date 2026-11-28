"""Native Lua 5.4 table operations for bounded record and host observations."""

from .record_dynamic import KINDS, _valid


TARGETS = ("lua",)

# An empty Lua table carries no intrinsic list/map distinction. Return arrays
# with an explicit tag. A caller may represent a missing field as nil and a
# present JSON null as a table tagged bled_null.
ARRAY = 'local function array(values) return setmetatable(values, {__name = "bled_sequence"}) end\n'
MISSING = (
    "local function absent(value)\n"
    "    local meta = type(value) == \"table\" and getmetatable(value)\n"
    '    return value == nil or (meta and meta.__name == "bled_null")\n'
    "end\n"
)
ORDER = (
    "local function byte_order(a, b)\n"
    "    for i = 1, math.min(#a, #b) do\n"
    "        local x, y = a:byte(i), b:byte(i)\n"
    "        if x ~= y then return x < y end\n"
    "    end\n"
    "    return #a < #b\n"
    "end\n"
)


def _body(kind, args):
    if kind == "outdated":
        return f'local built = x.build\nreturn absent(built) or built < x["{args["prerequisite"]}"]'
    comparison = f"{args['op']} {args['n']}"
    if kind == "echo-if":
        return f'if x {comparison} then return array({{"free"}}) end\nreturn array({{}})'
    if kind == "bindings":
        return (
            "local seen, selected = {}, {}\n"
            "for _, triple in ipairs(x) do\n"
            "    local subject, predicate, amount = triple[1], triple[2], triple[3]\n"
            "    if not seen[subject] then seen[subject] = {} end\n"
            "    local predicates = seen[subject]\n"
            "    if not predicates[predicate] then predicates[predicate] = {} end\n"
            "    local amounts = predicates[predicate]\n"
            "    if not amounts[amount] then\n"
            "        amounts[amount] = true\n"
            f'        if predicate == "urn:amount" and amount {comparison} then\n'
            "            selected[#selected + 1] = subject\n"
            "        end\n"
            "    end\nend\n"
            "table.sort(selected, byte_order)\nreturn array(selected)"
        )
    if kind == "awk":
        return (
            "local selected = {}\n"
            "for _, line in ipairs(x) do\n"
            "    local fields = {}\n"
            '    for field in line:gmatch("[^ \\t]+") do fields[#fields + 1] = field end\n'
            f'    local sign, digits = (fields[{args["fieldno"]}] or ""):match("^([+-]?)([0-9]+)$")\n'
            '    if not digits then error("expected an integer field") end\n'
            '    digits = digits:gsub("^0+", "")\n'
            "    local amount = #digits > 10 and 2147483648 or tonumber(digits, 10) or 0\n"
            '    if sign == "-" then amount = -amount end\n'
            f"    if amount {comparison} then\n"
            f'        selected[#selected + 1] = assert(fields[{args["printno"]}], "missing projection field")\n'
            "    end\nend\nreturn array(selected)"
        )
    rows = f'x["{args["table"]}"]' if kind == "select" else "x"
    field = args["field"] if kind == "select" else "amount"
    projection = args["projection"] if kind == "select" else "id"
    value = "row" if kind == "filter-rows" else f'assert(row["{projection}"], "missing projection")'
    sort = "" if kind == "filter-rows" else "table.sort(selected, byte_order)\n"
    return (
        f"local selected = {{}}\nfor _, row in ipairs({rows}) do\n"
        f'    local amount = row["{field}"]\n'
        "    if not absent(amount) then\n"
        '        assert(math.type(amount) == "integer", "expected an integer amount")\n'
        f"        if amount {comparison} then selected[#selected + 1] = {value} end\n"
        "    end\nend\n" + sort + "return array(selected)"
    )


def emit(plan, target):
    """Return a Lua module whose callable entry receives native Lua values."""
    kind, args = plan.kind, plan.args
    if target not in TARGETS or kind not in KINDS or not _valid(kind, args):
        return None
    helpers = ARRAY if kind != "outdated" else ""
    if kind in ("select", "graph-nodes", "filter-rows", "outdated"):
        helpers += MISSING
    if kind in ("select", "graph-nodes", "bindings"):
        helpers += ORDER
    body = "\n".join("    " + line for line in _body(kind, args).splitlines())
    return helpers + f"\nreturn function(x)\n{body}\nend\n"
