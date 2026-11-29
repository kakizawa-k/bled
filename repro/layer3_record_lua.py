"""Pass framed data to native Lua and verify the returned container/scalar types."""

from functools import lru_cache
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call, version
from layer3_record_dynamic import KINDS, _valid_input


TARGETS = ("lua",)
DRIVER = """
local observe = dofile("unit.lua")
local kind = assert(arg[1])
local wire, at = assert(io.read("a")), 1
local seq, map = {__name = "bled_sequence"}, {__name = "bled_map"}
local null = setmetatable({}, {__name = "bled_null"})
local function metaname(value)
    local mt = type(value) == "table" and getmetatable(value)
    return mt and mt.__name
end
local function field()
    local stop = assert(wire:find(":", at, true), "unterminated field")
    local text = wire:sub(at, stop - 1)
    at = stop + 1
    return text
end
local function decode()
    local tag = wire:sub(at, at)
    at = at + 1
    if tag == "n" then return null end
    if tag == "t" then return true end
    if tag == "f" then return false end
    if tag == "i" or tag == "d" then
        local value = tonumber(field())
        assert(math.type(value) == (tag == "i" and "integer" or "float"), "wrong numeric input type")
        return value
    end
    assert(tag == "s" or tag == "a" or tag == "o", "unknown type tag")
    local size = tonumber(field())
    assert(math.type(size) == "integer" and size >= 0, "invalid frame size")
    if tag == "s" then
        local value = wire:sub(at, at + size - 1)
        assert(#value == size, "truncated UTF-8 field")
        at = at + size
        return value
    end
    local data = setmetatable({}, tag == "a" and seq or map)
    for i = 1, size do
        local key = i
        if tag == "o" then
            key = decode()
            assert(type(key) == "string" and data[key] == nil, "invalid map key")
        end
        data[key] = decode()
    end
    return data
end
local function array_size(value)
    assert(metaname(value) == "bled_sequence", "expected a native array")
    local size, count = #value, 0
    for key in pairs(value) do
        assert(math.type(key) == "integer" and key >= 1 and key <= size, "non-array table key")
        count = count + 1
    end
    assert(count == size, "sparse array")
    return size
end
local function encode(value)
    local dtype, tag = type(value), metaname(value)
    if value == null then return "n" end
    if dtype == "boolean" then return value and "t" or "f" end
    if dtype == "number" then
        if math.type(value) == "integer" then return "i" .. tostring(value) .. ":" end
        return "d" .. string.format("%a", value) .. ":"
    end
    if dtype == "string" then return "s" .. #value .. ":" .. value end
    if tag == "bled_sequence" then
        local size = array_size(value)
        local parts = {"a" .. size .. ":"}
        for i = 1, size do parts[#parts + 1] = encode(value[i]) end
        return table.concat(parts)
    end
    assert(tag == "bled_map", "unsupported native output value")
    local parts, count = {}, 0
    for key, item in pairs(value) do
        assert(type(key) == "string", "invalid native map key")
        parts[#parts + 1] = encode(key)
        parts[#parts + 1] = encode(item)
        count = count + 1
    end
    return "o" .. count .. ":" .. table.concat(parts)
end
local inputs = decode()
assert(at == #wire + 1, "extra input bytes")
local results = setmetatable({}, seq)
for index = 1, array_size(inputs) do
    local value = observe(inputs[index])
    if kind == "outdated" then
        assert(type(value) == "boolean", "expected a native Boolean")
    else
        local size = array_size(value)
        for i = 1, size do
            if kind == "filter-rows" then
                assert(metaname(value[i]) == "bled_map", "expected a native record")
            else
                assert(type(value[i]) == "string", "expected a native string")
            end
        end
    end
    results[index] = value
end
io.write(encode(results))
"""


@lru_cache(maxsize=1)
def runtime(target):
    if target != "lua":
        raise ValueError(f"unknown Lua observation target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _pack(value, depth=0):
    if depth > 32:
        raise ValueError("Lua data exceeds the supported nesting")
    if value is None:
        return "n"
    dtype = type(value)
    if dtype is bool:
        return "t" if value else "f"
    if dtype is int and -(2**63) <= value < 2**63:
        return f"i{value}:"
    if dtype is float and math.isfinite(value):
        return f"d{value.hex()}:"
    if dtype is str:
        return f"s{len(value.encode('utf-8'))}:{value}"
    if dtype in (list, tuple):
        return f"a{len(value)}:" + "".join(_pack(item, depth + 1) for item in value)
    if dtype is dict and all(type(key) is str for key in value):
        return f"o{len(value)}:" + "".join(_pack(key, depth + 1) + _pack(item, depth + 1)
                                              for key, item in value.items())
    raise ValueError("Lua probe input is outside bounded typed data")


def _unpack(text):
    raw, at = text.encode("utf-8"), 0

    def value(depth=0):
        nonlocal at
        if depth > 32 or at == len(raw):
            raise ValueError("invalid output nesting or truncated frame")
        tag = raw[at:at + 1]
        at += 1
        if tag == b"t":
            return True
        if tag == b"f":
            return False
        if tag == b"n":
            return None
        end = raw.index(b":", at)
        field = raw[at:end]
        at = end + 1
        if tag == b"i":
            return int(field)
        if tag == b"d":
            number = float.fromhex(field.decode("ascii"))
            if not math.isfinite(number):
                raise ValueError("non-finite Lua output")
            return number
        size = int(field)
        if not 0 <= size <= len(raw) - at:
            raise ValueError("invalid output size")
        if tag == b"s":
            result = raw[at:at + size].decode("utf-8")
            at += size
            return result
        if tag == b"a":
            return [value(depth + 1) for _ in range(size)]
        if tag == b"o":
            result = {}
            for _ in range(size):
                key = value(depth + 1)
                if type(key) is not str or key in result:
                    raise ValueError("invalid output map key")
                result[key] = value(depth + 1)
            return result
        raise ValueError("unknown Lua output tag")

    try:
        observed = value()
        if at != len(raw):
            raise ValueError("unexpected output bytes")
        return observed
    except (ValueError, OverflowError) as exc:
        raise ReferenceError("malformed framed Lua observation") from exc


def execute(target, source, kind, inputs):
    """Run emitted source with framed external inputs and strict native output checks."""
    if target != "lua" or kind not in KINDS:
        raise ValueError(f"{target}: unsupported record observation {kind}")
    guard_input(source, 4096, "Lua record source")
    if len(inputs) > 128 or any(not _valid_input(kind, data) for data in inputs):
        raise ValueError(f"expected at most 128 valid {kind} inputs")
    wire = _pack(inputs)
    guard_input(wire, 131072, "Lua structured inputs")
    with TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "unit.lua").write_bytes(source.encode("utf-8"))
        (path / "driver.lua").write_bytes(DRIVER.encode("ascii"))
        output, _ = call(["lua5.4", "-E", "driver.lua", kind], path, wire)
    observed = _unpack(output)
    if type(observed) is not list or len(observed) != len(inputs):
        raise ReferenceError("incorrect number of Lua observations")
    return observed


def controls():
    """Detect comparator, row order, triple identity, and Lua type faults."""
    from bled.ingest import read
    from bled.ingest.observe import Plan, lower
    from bled.ingest.record_lua import emit
    from layer1 import cases
    from layer2 import same
    from layer3_host_scripts import _observations as host_cases
    from layer3_query_scripts import _observations as query_cases

    fixtures = {row["id"]: row["source"] for row in cases()}
    probes = []
    for language in ("sql", "cypher", "sparql", "sas"):
        inputs, expected = query_cases(language)
        probes.extend((language, operand, inputs, values)
                      for operand, values in zip(("7", "8", "9"), expected, strict=True))
    probes.extend(probe for probe in host_cases() if probe[0] in ("bash", "awk", "make"))
    for language, operand, inputs, expected in probes:
        plan = lower(read(language, fixtures[language].replace("~", operand)))
        code = emit(plan, "lua")
        if not same([plan.execute(data) for data in inputs], expected):
            raise ValueError(f"{language}: Bled disagreed with its Lua fixture")
        if not same(execute("lua", code, plan.kind, inputs), expected):
            raise ValueError(f"{language}: incorrect Lua result")
        before, after = (" < ", " <= ") if language == "make" else (f">= {operand}", f"> {operand}")
        mutant = code.replace(before, after)
        if mutant == code or same(execute("lua", mutant, plan.kind, inputs), expected):
            raise ValueError(f"{language}: comparison mutation escaped detection")

    metadata = {"map": {}, "array": [], "null": None, "string": "f:a: return os.exit()\x00\U0001f3c1",
                "mixed": [-0.0, 1.0, 0.1, True, None]}
    rows = [{"id": "2", "amount": 9, "metadata": metadata}, {"id": "2", "amount": 9, "metadata": metadata},
            {"id": "10", "amount": 8}, {"id": "absent"}, {"id": "null", "amount": None}]
    triples = [["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 8]]
    tests = (
        ("filter-rows", [[], rows], [[], rows[:3]],
         ("return array(selected)", "table.sort(selected, function(a,b) return a.id < b.id end)\n    return array(selected)")),
        ("bindings", [triples], [["urn:a", "urn:a"]], ("if not amounts[amount] then", "if true then")),
        ("graph-nodes", [rows], [["10", "2", "2"]], ("table.sort(selected, byte_order)", "")),
    )
    for kind, inputs, expected, mutation in tests:
        plan = Plan(kind, {"op": ">=", "n": 7})
        if not same([plan.execute(data) for data in inputs], expected):
            raise ValueError(f"{kind}: Bled lost record type, order, or duplicates")
        code = emit(plan, "lua")
        if not same(execute("lua", code, kind, inputs), expected):
            raise ValueError(f"{kind}: Lua lost record type, order, or duplicates")
        mutant = code.replace(*mutation)
        if mutant == code or same(execute("lua", mutant, kind, inputs), expected):
            raise ValueError(f"{kind}: record mutation escaped detection")

    build = emit(Plan("outdated", {"prerequisite": "input"}), "lua")
    if execute("lua", build, "outdated", [{}, {"build": None}, {"build": 0, "input": 0}]) != [True, True, False]:
        raise ValueError("Lua conflated absent build state with zero")
    awk = emit(Plan("awk", {"op": ">=", "n": 0, "fieldno": 2, "printno": 1}), "lua")
    inputs = [["zero -000", "positive +009", "big 9999999999999999999999", "negative -9999999999999999999999"]]
    if execute("lua", awk, "awk", inputs) != [["zero", "positive", "big"]]:
        raise ValueError("Lua lost a signed textual comparison")

    malformed = (
        ("return function(x) return {} end", "echo-if", [0]),
        ('return function(x) return setmetatable({}, {__name = "bled_map"}) end', "echo-if", [0]),
        ('return function(x) return setmetatable({4}, {__name = "bled_sequence"}) end', "echo-if", [0]),
        ("return function(x) return 0 end", "outdated", [{}]),
    )
    for source, kind, inputs in malformed:
        try:
            execute("lua", source, kind, inputs)
        except ReferenceError:
            continue
        raise ValueError(f"{kind}: incorrect native Lua result type passed validation")
