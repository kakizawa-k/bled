"""Execute generated fixed-point checks with the Ruby and PHP runtimes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest import read
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from bled.measure.memcap import guard_input
from layer1 import cases
from layer2 import same
from layer2_reference import ReferenceError, call
from layer3_record_dynamic import runtime


RUBY_DRIVER = """require "json"
require_relative "unit"
results = JSON.parse(STDIN.read).map do |item|
  begin
    observe(item)
  rescue ArgumentError
    "invalid"
  end
end
puts JSON.generate(results)
"""
PHP_DRIVER = """<?php
declare(strict_types=1);
require __DIR__ . "/unit.php";
$inputs = json_decode(stream_get_contents(STDIN), false, 512, JSON_THROW_ON_ERROR);
$results = [];
foreach ($inputs as $item) {
    try {
        $results[] = observe($item);
    } catch (InvalidArgumentException $e) {
        $results[] = "invalid";
    }
}
echo json_encode($results, JSON_THROW_ON_ERROR);
"""


def _run(target, code, inputs):
    guard_input(code, 4096, "fixed-point source")
    wire = json.dumps(inputs, allow_nan=False)
    guard_input(wire, 131072, "fixed-point inputs")
    extension, driver, args = {
        "ruby": ("rb", RUBY_DRIVER, []),
        "php": ("php", PHP_DRIVER, ["-n"]),
    }[target]
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / f"unit.{extension}").write_bytes(code.encode("utf-8"))
        runner = f"driver.{extension}"
        (work / runner).write_text(driver, encoding="ascii")
        output, _ = call([target, *args, runner], work, wire)
    values = json.loads(output)
    if type(values) is not list or len(values) != len(inputs):
        raise ReferenceError("wrong number of fixed-point observations")
    return values


def execute(target, code, kind, inputs):
    if kind != "decimal-fit":
        raise ValueError(f"unsupported observation {kind}")
    values = _run(target, code, inputs)
    if any(type(value) is not bool for value in values):
        raise ReferenceError("expected Boolean fixed-point observations")
    return values


def controls():
    fixtures = {r["id"]: r["source"] for r in cases()}
    inputs = ["9999999999999999.99", "-9999999999999999.99", "10000000000000000",
              "0.0100", "0.0101", "-000.000000", "000000000000000001"]
    wanted = [True, True, False, True, False, True, True]
    invalid = ["0.00\n", "1e2", 12, "1.", ".1", "0.0000000", "1" * 19, "+1", True]
    for language in ("rpg", "pli"):
        unit = read(language, fixtures[language].replace("~", "18"))
        plan = lower(unit)
        if not same([plan.execute(x) for x in inputs], wanted):
            raise ValueError(f"{language}: changed precision disagrees with boundary expectations")
        for value in invalid:
            try:
                plan.execute(value)
            except ValueError:
                continue
            raise ValueError(f"{language}: Bled accepted malformed decimal input")
        for target in ("ruby", "php"):
            code = export_unit(unit, target)
            if not same(execute(target, code, plan.kind, inputs), wanted):
                raise ValueError(f"{target}: changed precision disagrees with boundary expectations")
            if _run(target, code, invalid) != ["invalid"] * len(invalid):
                raise ValueError(f"{target}: accepted malformed decimal input")
            mutant = code.replace("<= 16", "< 16")
            if mutant == code or same(execute(target, mutant, plan.kind, inputs), wanted):
                raise ValueError(f"{target}: precision-boundary fault escaped detection")

    # A declaration whose scale consumes every digit can still store zero and fractions.
    fractional = ["0", "-0.9990", "000.001", "0.0001", "1"]
    expected = [True, True, True, False, False]
    unit = read("rpg", "dcl-s amount packed(3:3);")
    plan = lower(unit)
    if not same([plan.execute(x) for x in fractional], expected):
        raise ValueError("changed scale disagrees with Bled boundary expectations")
    for target in ("ruby", "php"):
        if not same(execute(target, export_unit(unit, target), plan.kind, fractional), expected):
            raise ValueError(f"{target}: changed scale disagrees with boundary expectations")
