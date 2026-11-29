"""Compile generated Structured Text with MatIEC and check its native ABI."""
import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_st import KINDS, TARGET, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import MissingReference, ReferenceError, call, version
from layer3_scalar_compiled import INT_RANGES, _decode


@lru_cache(maxsize=1)
def runtime(target):
    if target != TARGET:
        raise ValueError(f"unknown IEC target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _probe(boolean):
    expected = "BOOL" if boolean else "LINT"
    if boolean:
        report = ('    if (value != 0 && value != 1) return 2;\n'
                  '    puts(value ? "true" : "false");\n')
    else:
        report = '    printf("%" PRId64 "\\n", (int64_t)value);\n'
    return ('#include <inttypes.h>\n#include <limits.h>\n#include <stdio.h>\n'
            '#include "iec_std_lib.h"\n#include "accessor.h"\n#include "POUS.h"\n#include "POUS.c"\n'
            '_Static_assert(sizeof(LINT) * CHAR_BIT == 64 && (LINT)-1 < 0, "expected signed IEC LINT");\n'
            '_Static_assert(_Generic(___BLEDOBSERVE(1, NULL, (LINT)0), '
            f'{expected}: 1, default: 0), "wrong result type");\n'
            'int main(void) {\n  int status;\n  int64_t input;\n'
            '  while ((status = scanf("%" SCNd64, &input)) == 1) {\n'
            f'    {expected} value = ___BLEDOBSERVE(1, NULL, (LINT)input);\n'
            + report + '  }\n  return status == EOF ? 0 : 1;\n}\n')


def execute(target, text, kind, inputs):
    """Translate ST to C, then observe an actual signed LINT or canonical BOOL."""
    if target != TARGET or kind not in KINDS:
        raise ValueError(f"unsupported IEC observation {target}/{kind}")
    guard_input(text, 4096, "Structured Text scalar source")
    lo, hi = INT_RANGES[kind]
    if len(inputs) > 4096 or any(type(value) is not int or not lo <= value <= hi for value in inputs):
        raise ValueError(f"expected at most 4096 in-range {kind} inputs")
    wire = "".join(f"{value}\n" for value in inputs)
    guard_input(wire, 131_072, "Structured Text scalar inputs")
    library = os.environ.get("BLED_MATIEC_LIB")
    if not library or not (Path(library) / "C" / "iec_std_lib.h").is_file():
        raise MissingReference("MatIEC library path (BLED_MATIEC_LIB)")
    lib = Path(library).resolve()
    boolean = kind == "bounded-predicate"
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "observe.st").write_bytes(text.encode("utf-8"))
        call(["iec2c", "-I", lib, "observe.st"], work)
        (work / "probe.c").write_bytes(_probe(boolean).encode("ascii"))
        call(["gcc", "-std=gnu11", "-O2", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
              "-I", lib / "C", "probe.c", "-lm", "-o", "probe"], work)
        output, _ = call([work / "probe"], work, wire)
    return _decode(output, len(inputs), False, boolean)


def controls():
    """Challenge wide integers, changed branches and incompatible native result types."""
    maximum, cap = 2**31 - 1, 2**30
    probes = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [-cap - maximum, -maximum, cap - maximum]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [maximum - cap, maximum, maximum + cap]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [0, 8, 9, 10, maximum], [600, 600, 600, 2, 2]),
        ("fee", {"n": 9, "op": ">=", "yes": 2, "no": 600}, [8, 9, 10], [600, 2, 2]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 15], [False, False, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
    )
    for kind, args, inputs, expected in probes:
        if not same(execute(TARGET, emit(Plan(kind, args), TARGET), kind, inputs), expected):
            raise ValueError(f"Structured Text {kind} changed its boundary behavior")
    integer = emit(Plan("counter", {"n": 0}), TARGET)
    boolean = emit(Plan("bounded-predicate", {"n": 0, "op": ">="}), TARGET)
    for text, kind in ((integer, "bounded-predicate"), (boolean, "counter")):
        try:
            execute(TARGET, text, kind, [1])
        except ReferenceError as exc:
            if "wrong result type" not in str(exc):
                raise
        else:
            raise ValueError(f"Structured Text accepted the wrong native result type for {kind}")


def _main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    records = seed("scalar-st", KINDS, (TARGET,), emit, execute, runtime, controls)
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native MatIEC scalar program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        _main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        outcome = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                             4, 240, cwd=str(Path.cwd()))
        print(outcome.stdout, end="")
        print(outcome.stderr, end="", file=sys.stderr)
        sys.exit(outcome.returncode)
