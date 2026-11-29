"""Run generated record observations on native Ruby or PHP data structures."""

from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call, version


TARGETS = ("ruby", "php")
KINDS = ("select", "graph-nodes", "bindings", "filter-rows", "echo-if", "awk", "outdated")
MAX_SAFE = 2**53 - 1


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    if target not in TARGETS:
        raise ValueError(f"unknown dynamic record target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _integer(value):
    return type(value) is int and -MAX_SAFE <= value <= MAX_SAFE


def _records(rows, kind):
    if type(rows) is not list or len(rows) > 256 or any(type(row) is not dict for row in rows):
        return False
    if kind == "select":
        return True
    return all(type(row.get("id")) is str and (row.get("amount") is None or _integer(row["amount"]))
               for row in rows)


def _valid_input(kind, data):
    if kind == "echo-if":
        return type(data) is int and 0 <= data < 2**31
    if kind == "outdated":
        return (type(data) is dict
                and all(type(key) is str and (key == "build" and val is None or _integer(val))
                        for key, val in data.items()))
    if kind == "select":
        return (type(data) is dict and bool(data)
                and all(type(key) is str and _records(rows, kind) for key, rows in data.items()))
    if kind == "bindings":
        return (type(data) is list and len(data) <= 256
                and all(type(t) in (list, tuple) and len(t) == 3
                        and type(t[0]) is str and type(t[1]) is str and _integer(t[2]) for t in data))
    if kind == "awk":
        return (type(data) is list and len(data) <= 256
                and all(type(line) is str and len(line) <= 4096 and "\n" not in line and "\r" not in line
                        for line in data))
    return _records(data, kind)


def _ruby_driver(kind):
    if kind == "outdated":
        check = "value.equal?(true) || value.equal?(false)"
    elif kind == "filter-rows":
        check = "value.instance_of?(Array) && value.all? { |row| row.instance_of?(Hash) }"
    else:
        check = "value.instance_of?(Array) && value.all? { |row| row.instance_of?(String) }"
    return ('require "json"\nrequire_relative "unit"\n'
            'inputs = JSON.parse(STDIN.read)\n'
            'result = inputs.map do |input|\n'
            '  value = observe(input)\n'
            f'  abort "wrong native result type" unless {check}\n'
            '  value\nend\nputs JSON.generate(result)\n')


def _php_driver(kind):
    if kind == "outdated":
        check = '    if (!is_bool($value)) throw new TypeError("wrong native result type");\n'
    else:
        member = "$row instanceof stdClass" if kind == "filter-rows" else "is_string($row)"
        check = ('    if (!is_array($value) || !array_is_list($value)) {\n'
                 '        throw new TypeError("expected a native list");\n    }\n'
                 '    foreach ($value as $row) {\n'
                 f'        if (!({member})) throw new TypeError("wrong native list member");\n    }}\n')
    return ('<?php\ndeclare(strict_types=1);\nrequire __DIR__ . "/unit.php";\n'
            'if (PHP_INT_SIZE !== 8) throw new RuntimeException("expected native int64");\n'
            'set_error_handler(static function ($code, $message) {\n'
            '    throw new ErrorException($message, 0, $code);\n});\n'
            '$inputs = json_decode(stream_get_contents(STDIN), false, 512, JSON_THROW_ON_ERROR);\n'
            '$result = [];\nforeach ($inputs as $input) {\n'
            '    $value = observe($input);\n' + check +
            '    $result[] = $value;\n}\n'
            'echo json_encode($result, JSON_THROW_ON_ERROR | JSON_PRESERVE_ZERO_FRACTION), PHP_EOL;\n')


def _decode(text, kind, count):
    try:
        result = json.loads(text)
    except ValueError as exc:
        raise ReferenceError("expected one JSON observation array") from exc
    if type(result) is not list or len(result) != count:
        raise ReferenceError(f"expected {count} record observations")
    if kind == "outdated":
        valid = all(type(value) is bool for value in result)
    else:
        item_type = dict if kind == "filter-rows" else str
        valid = all(type(value) is list and all(type(row) is item_type for row in value) for value in result)
    if not valid:
        raise ReferenceError(f"wrong {kind} observation shape")
    return result


def execute(target, source, kind, inputs):
    """Supply JSON as typed native data and return observations in source order."""
    if target not in TARGETS or kind not in KINDS:
        raise ValueError(f"{target}: unsupported record observation {kind}")
    guard_input(source, 4096, "record script source")
    if len(inputs) > 128 or any(not _valid_input(kind, item) for item in inputs):
        raise ValueError(f"expected at most 128 valid {kind} inputs")
    wire = json.dumps(inputs, allow_nan=False, separators=(",", ":"))
    guard_input(wire, 131072, "record script inputs")
    if target == "php":
        extension, driver, flags = "php", _php_driver(kind), ("-n", "-d", "serialize_precision=-1")
    else:
        extension, driver, flags = "rb", _ruby_driver(kind), ()
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / f"unit.{extension}").write_bytes(source.encode("utf-8"))
        runner = f"driver.{extension}"
        (work / runner).write_text(driver, encoding="ascii")
        output, _ = call([target, *flags, runner], work, wire)
    return _decode(output, kind, len(inputs))


def controls(targets=TARGETS):
    """Check changed operands, source order, duplicate rules, and native types."""
    from bled.ingest import read
    from bled.ingest.observe import Plan, lower
    from bled.ingest.record_dynamic import emit
    from layer1 import cases
    from layer2 import same
    from layer3_host_scripts import _observations as host_cases
    from layer3_query_scripts import _observations as query_cases

    fixtures = {row["id"]: row["source"] for row in cases()}
    probes = []
    for language in ("sql", "cypher", "sparql", "sas"):
        inputs, expected = query_cases(language)
        for operand, wanted in zip(("7", "8", "9"), expected, strict=True):
            probes.append((language, operand, inputs, wanted))
    probes.extend(case for case in host_cases() if case[0] in ("bash", "awk", "make"))

    for language, operand, inputs, expected in probes:
        source = fixtures[language].replace("~", operand)
        plan = lower(read(language, source))
        if not same([plan.execute(item) for item in inputs], expected):
            raise ValueError(f"{language}: Bled disagreed with record fixture {operand}")
        for target in targets:
            code = emit(plan, target)
            if not same(execute(target, code, plan.kind, inputs), expected):
                raise ValueError(f"{language} -> {target}: wrong result for {operand}")
            before, after = (" < ", " <= ") if language == "make" else (f">= {operand}", f"> {operand}")
            changed = code.replace(before, after)
            if changed == code or same(execute(target, changed, plan.kind, inputs), expected):
                raise ValueError(f"{language} -> {target}: comparison fault escaped detection")

    details = {"empty-object": {}, "empty-array": [], "value": "x\u2028y"}
    rows = [{"id": "2", "amount": 9, "details": details}, {"id": "2", "amount": 9, "details": details},
            {"id": "10", "amount": 8}, {"id": "missing"}, {"id": "null", "amount": None}]
    triples = [["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 8]]
    extra = (
        ("filter-rows", [[], rows], [[], rows[:3]]),
        ("graph-nodes", [rows], [["10", "2", "2"]]),
        ("bindings", [triples], [["urn:a", "urn:a"]]),
    )
    mutants = {
        "ruby": {"filter-rows": ("  selected\n", "  selected.reverse\n"),
                 "bindings": ("x.uniq.filter_map", "x.filter_map")},
        "php": {"filter-rows": ("return $selected;", "return array_reverse($selected);"),
                "bindings": ("foreach ($triples as", "foreach ($x as")},
    }
    malformed = {
        "ruby": ("def observe(x)\n  {}\nend\n", "def observe(x)\n  0\nend\n"),
        "php": ("<?php function observe(int $x) { return (object) []; }",
                "<?php function observe(stdClass $x) { return 0; }"),
    }
    for target in targets:
        build = emit(Plan("outdated", {"prerequisite": "input"}), target)
        if execute(target, build, "outdated", [{}, {"build": None}, {"build": 0, "input": 0}]) != [True, True, False]:
            raise ValueError(f"{target}: incorrect null or missing build result")
        select = lower(read("sql", "SELECT sku FROM prices WHERE cents >= 9;"))
        custom_rows = [{"sku": "B", "cents": 9}, {"sku": "A", "cents": 11}, {"sku": "D"}]
        custom = [{"prices": custom_rows, "orders": [{"sku": "X", "cents": 99}]}]
        if execute(target, emit(select, target), "select", custom) != [["A", "B"]]:
            raise ValueError(f"{target}: lost the source table, field or projection")
        for kind, inputs, expected in extra:
            code = emit(Plan(kind, {"op": ">=", "n": 7}), target)
            if not same(execute(target, code, kind, inputs), expected):
                raise ValueError(f"{target}: lost row shape, order or duplicates")
            fault = mutants[target].get(kind)
            if fault:
                changed = code.replace(*fault)
                if changed == code or same(execute(target, changed, kind, inputs), expected):
                    raise ValueError(f"{target}: record fault escaped detection")
        bad_list, bad_bool = malformed[target]
        for code, kind, data in ((bad_list, "echo-if", [0]), (bad_bool, "outdated", [{"input": 1}])):
            try:
                execute(target, code, kind, data)
            except ReferenceError:
                continue
            raise ValueError(f"{target}: wrong native {kind} type passed validation")
