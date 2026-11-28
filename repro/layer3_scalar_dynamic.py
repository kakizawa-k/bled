"""Run standalone Ruby, PHP, and Perl functions and verify their dynamic ABI."""

from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_dynamic import TARGETS, emit
from bled.measure.memcap import guard_input
from layer2 import same
from layer2_reference import ReferenceError, call, version
from layer3_scalar_compiled import INT_RANGES, REAL, _decode


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    with TemporaryDirectory() as directory:
        return version(target, Path(directory))


def _ruby(real, boolean):
    input_check = ("[Integer, Float].include?(x.class)" if real else "x.instance_of?(Integer)")
    observed_input = "x.to_f" if real else "x"
    output_check = ("value.equal?(true) || value.equal?(false)" if boolean else
                    "value.instance_of?(Float)" if real else "value.instance_of?(Integer)")
    return ('require "json"\nrequire_relative "unit"\n'
            'abort "expected binary64" unless Float::RADIX == 2 && Float::MANT_DIG == 53 && Float::MAX_EXP == 1024\n'
            'JSON.parse(STDIN.read).each do |x|\n'
            f'  abort "wrong input type" unless {input_check}\n'
            f'  value = observe({observed_input})\n'
            f'  abort "wrong result type" unless {output_check}\n'
            '  puts JSON.generate(value)\nend\n')


def _php(real, boolean):
    input_check = "is_int($x) || is_float($x)" if real else "is_int($x)"
    observed_input = "(float) $x" if real else "$x"
    result_check = "is_bool" if boolean else "is_float" if real else "is_int"
    return ('<?php\ndeclare(strict_types=1);\nrequire __DIR__ . "/unit.php";\n'
            'if (PHP_INT_SIZE !== 8 || PHP_FLOAT_EPSILON !== 2 ** -52) exit(1);\n'
            '$data = json_decode(stream_get_contents(STDIN), true, 512, JSON_THROW_ON_ERROR);\n'
            'foreach ($data as $x) {\n'
            f'    if (!({input_check})) throw new TypeError("wrong input type");\n'
            f'    $value = observe({observed_input});\n'
            f'    if (!{result_check}($value)) throw new TypeError("wrong result type");\n'
            '    echo json_encode($value, JSON_THROW_ON_ERROR | JSON_PRESERVE_ZERO_FRACTION), PHP_EOL;\n}\n')


def _perl(real, boolean):
    input_flags = "B::SVf_IOK() | B::SVf_NOK()" if real else "B::SVf_IOK()"
    observed_input = "unpack('d', pack('d', $x))" if real else "$x"
    if boolean:
        output = ('    die "wrong result type" unless JSON::PP::is_bool($value);\n'
                  '    print $value ? "true\\n" : "false\\n";\n')
    else:
        flag, fmt = ("SVf_NOK", "%.17g") if real else ("SVf_IOK", "%d")
        output = (f'    die "wrong result type" unless !ref($value) && (scalar_flags(\\$value) & B::{flag}());\n'
                  f'    printf "{fmt}\\n", $value;\n')
    return ('use strict;\nuse warnings;\nuse B ();\nuse Config;\nuse JSON::PP ();\nrequire "./unit.pl";\n'
            'die "expected int64 and binary64" unless $Config{ivsize} == 8 && $Config{nvtype} eq "double";\n'
            'sub scalar_flags { return B::svref_2object($_[0])->FLAGS; }\n'
            'my $wire = do { local $/; <STDIN> };\n'
            'for my $x (@{JSON::PP::decode_json($wire)}) {\n'
            f'    die "wrong input type" unless !ref($x) && (scalar_flags(\\$x) & ({input_flags}));\n'
            f'    my $value = observe({observed_input});\n' + output + '}\n')


DRIVERS = {"ruby": ("rb", _ruby, ()), "php": ("php", _php, ("-n", "-d", "serialize_precision=-1")),
           "perl": ("pl", _perl, ())}


def execute(target, code, kind, inputs):
    guard_input(code, 4096, "dynamic scalar source")
    if len(inputs) > 4096:
        raise ValueError("expected at most 4096 scalar inputs")
    real, boolean = kind in REAL, kind == "bounded-predicate"
    if real:
        valid = all(type(x) in (int, float) and abs(x) <= 2**31 for x in inputs)
    else:
        lo, hi = INT_RANGES[kind]
        valid = all(type(x) is int and lo <= x <= hi for x in inputs)
    if not valid:
        raise ValueError(f"expected in-range {kind} inputs")
    wire = json.dumps(inputs)
    guard_input(wire, 131072, "dynamic scalar inputs")
    ext, driver, flags = DRIVERS[target]
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / f"unit.{ext}").write_bytes(code.encode("utf8"))
        runner = f"driver.{ext}"
        (work / runner).write_text(driver(real, boolean), encoding="ascii")
        return _decode(call([target, *flags, runner], work, wire)[0], len(inputs), real, boolean)


def controls():
    """Check signed arithmetic, threshold changes, fractions and result types."""
    cap = 2**30
    cases = (
        ("subtract", {"n": 2**31 - 1}, [-cap, 0, cap], [1 - 3*cap, 1 - 2*cap, 1 - cap]),
        ("counter", {"n": 2**31 - 1}, [-cap, 0, cap], [cap - 1, 2*cap - 1, 3*cap - 1]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [0, 8, 9, 10, 2**31 - 1], [600, 600, 600, 2, 2]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 15], [False, False, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
        ("current", {"n": 9}, [-0.5, 0.125, 0, 0.5, cap], [-4.5, 1.125, 0, 4.5, 9*cap]),
        ("derivative", {"n": 3}, [-0.125, 0.1, 2.0], [-0.375, 0.30000000000000004, 6]),
    )
    wrong_real = {"ruby": "def observe(x)\n  1\nend\n", "perl": "sub observe { return 1; }\n1;\n",
                  "php": "<?php function observe(float $x): int { return 1; }\n"}
    for target in DRIVERS:
        for kind, args, inputs, expected in cases:
            code = emit(Plan(kind, args), target)
            if not same(execute(target, code, kind, inputs), expected):
                raise ValueError(f"{target}: incorrect {kind} boundary observations")

        threshold = emit(Plan("fee", {"n": 9, "op": ">=", "yes": 2, "no": 600}), target)
        if not same(execute(target, threshold, "fee", [8, 9, 10]), [600, 2, 2]):
            raise ValueError(f"{target}: incorrect changed fee comparison")
        changed = emit(Plan("current", {"n": 8}), target)
        if not same(execute(target, changed, "current", [-0.5, 0.125]), [-4, 1]):
            raise ValueError(f"{target}: incorrect changed current coefficient")
        wrong_bool = emit(Plan("counter", {"n": 0}), target)
        for code, kind in ((wrong_bool, "bounded-predicate"), (wrong_real[target], "current")):
            try:
                execute(target, code, kind, [1])
            except ReferenceError:
                continue
            raise ValueError(f"{target}: an integer result passed the {kind} ABI check")
