"""Observe generated typed lookups on Ruby, PHP, and Perl."""

from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call, version


TARGETS = ("ruby", "php", "perl")
KINDS = ("variable", "attribute")


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    if target not in TARGETS:
        raise ValueError(f"unknown lookup target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _ruby(string):
    dtype = "String" if string else "Integer"
    return (
        'require "json"\nrequire_relative "unit"\n'
        'values = JSON.parse(STDIN.read).map do |key|\n'
        '  value = observe(key)\n'
        f'  abort "wrong native lookup type" unless value.nil? || value.instance_of?({dtype})\n'
        '  value\nend\nputs JSON.generate(values)\n'
    )


def _php(string):
    check = "is_string" if string else "is_int"
    return (
        '<?php\ndeclare(strict_types=1);\nrequire __DIR__ . "/unit.php";\n'
        '$keys = json_decode(stream_get_contents(STDIN), false, 512, JSON_THROW_ON_ERROR);\n'
        '$values = [];\nforeach ($keys as $key) {\n'
        '    $value = observe($key);\n'
        f'    if ($value !== null && !{check}($value)) throw new TypeError("wrong native lookup type");\n'
        '    $values[] = $value;\n}\n'
        'echo json_encode($values, JSON_THROW_ON_ERROR), PHP_EOL;\n'
    )


def _perl(string):
    expected = "SVf_POK" if string else "SVf_IOK"
    incompatible = "B::SVf_IOK() | B::SVf_NOK()" if string else "B::SVf_POK() | B::SVf_NOK()"
    return (
        'use strict;\nuse warnings FATAL => "all";\nuse JSON::PP ();\nuse B ();\n'
        'require "./unit.pl";\nbinmode STDIN, ":raw";\nbinmode STDOUT, ":raw";\n'
        'my $wire = do { local $/; <STDIN> };\n'
        'my @values;\nfor my $key (@{JSON::PP::decode_json($wire)}) {\n'
        '    my $value = observe($key);\n'
        '    if (defined($value)) {\n'
        '        my $flags = B::svref_2object(\\$value)->FLAGS;\n'
        f'        die "wrong native lookup type" if ref($value) || !($flags & B::{expected}())\n'
        f'            || ($flags & ({incompatible}));\n'
        '    }\n    push @values, $value;\n}\n'
        'print JSON::PP::encode_json(\\@values), "\\n";\n'
    )


DRIVERS = {
    "ruby": ("rb", _ruby, ()),
    "php": ("php", _php, ("-n",)),
    "perl": ("pl", _perl, ()),
}


def execute(target, source, kind, inputs):
    """Verify the target-native scalar type before decoding the result array."""
    if target not in DRIVERS or kind not in KINDS:
        raise ValueError(f"{target}: unsupported configuration lookup {kind}")
    guard_input(source, 4096, "configuration source")
    if len(inputs) > 128 or any(type(key) is not str for key in inputs):
        raise ValueError("expected at most 128 string keys")
    wire = json.dumps(inputs, separators=(",", ":"))
    guard_input(wire, 32768, "configuration keys")
    string = kind == "variable"
    extension, driver, flags = DRIVERS[target]
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / f"unit.{extension}").write_bytes(source.encode("utf-8"))
        runner = f"driver.{extension}"
        (work / runner).write_bytes(driver(string).encode("ascii"))
        output, _ = call([target, *flags, runner], work, wire)
    try:
        results = json.loads(output)
    except ValueError as exc:
        raise ReferenceError(f"{target}: expected a JSON result array") from exc
    dtype = str if string else int
    if (type(results) is not list or len(results) != len(inputs)
            or any(value is not None and type(value) is not dtype for value in results)):
        raise ReferenceError(f"{target}: invalid typed lookup result")
    return results


def controls():
    """Detect altered keys, values, null confusion, and runtime type faults."""
    from bled.ingest import read
    from bled.ingest.config_scripts import emit
    from bled.ingest.observe import lower
    from layer2 import same

    probes = (
        ("cmake", "set(REPLICAS 9)", ["REPLICAS", "replicas", "WORKERS", "", "REPLICAS "], ["9", None, None, None, None]),
        ("hcl", "workers = 0", ["workers", "WORKERS", "unknown", "", "workers"], [0, None, None, None, 0]),
        ("nix", "{ replicas = 999999999; }", ["replicas", "REPLICAS", "workers", ""], [999999999, None, None, None]),
    )
    for language, source, inputs, expected in probes:
        plan = lower(read(language, source))
        if not same([plan.execute(key) for key in inputs], expected):
            raise ValueError(f"{language}: Bled disagreed with configuration probe")
        for target in TARGETS:
            code = emit(plan, target)
            if not same(execute(target, code, plan.kind, inputs), expected):
                raise ValueError(f"{language} -> {target}: lost the key, value or type")
            wrong_key = code.replace(f'"{plan.args["key"]}"', '"wrong_key"')
            if execute(target, wrong_key, plan.kind, inputs) == expected:
                raise ValueError(f"{target}: altered lookup key escaped detection")

            wrong_kind = "attribute" if plan.kind == "variable" else "variable"
            try:
                execute(target, code, wrong_kind, inputs)
            except ReferenceError:
                continue
            raise ValueError(f"{target}: the opposite scalar type passed validation")

    plan = lower(read("cmake", "set(REPLICAS 9)"))
    probe = ["REPLICAS", "absent", "", "REPLICAS"]
    for target in TARGETS:
        original = emit(plan, target)
        for value in ("", "0"):
            code = original.replace('"9"', f'"{value}"')
            if execute(target, code, "variable", probe) != [value, None, None, value]:
                raise ValueError(f"{target}: conflated an empty/zero string value with an absent key")
