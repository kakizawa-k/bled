"""Run the generated scalar functions in R, Julia and GNU Octave."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_science import KINDS, TARGETS, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import ReferenceError, call, version
from layer3_scalar_compiled import INT_RANGES, REAL, _decode


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    if target not in TARGETS:
        raise ValueError(f"unknown science target: {target}")
    with TemporaryDirectory() as tmp:
        return version(target, Path(tmp))


def _r(real, boolean):
    if boolean:
        check = "is.logical(value) && !is.na(value)"
        result = 'if (value) "true" else "false"'
    else:
        check = "is.double(value) && is.finite(value)"
        if not real:
            check += " && value == trunc(value) && abs(value) <= 9007199254740991"
        result = 'sprintf("%.17g", value)' if real else 'sprintf("%.0f", value)'
    return ('source("observe.R")\n'
            'stopifnot(.Machine$double.base == 2, .Machine$double.digits == 53, .Machine$double.max.exp == 1024)\n'
            'connection <- file("stdin", "r")\n'
            'for (line in readLines(connection, warn=FALSE)) {\n'
            '  value <- observe(as.double(line))\n'
            f'  if (!(length(value) == 1L && is.null(attributes(value)) && {check})) stop("wrong result type")\n'
            f'  cat({result}, "\\n", sep="")\n'
            '}\nclose(connection)\n')


def _julia(real, boolean):
    input_type = "Float64" if real else "Int64"
    result_type = "Bool" if boolean else input_type
    check = f"value isa {result_type}"
    if real:
        check += " && isfinite(value)"
    output = '@printf("%.17g\\n", value)' if real else "println(value)"
    return ('using Printf\ninclude("observe.jl")\n'
            'for line in eachline(stdin)\n'
            f'    value = observe(parse({input_type}, line))\n'
            f'    ({check}) || error("wrong result type")\n'
            f'    {output}\nend\n')


def _octave(real, boolean):
    if boolean:
        check = "islogical(value)"
        output = "if value\n    disp('true');\n  else\n    disp('false');\n  end"
    else:
        check = "isa(value, 'double') && isreal(value) && isfinite(value)"
        if not real:
            check += " && value == fix(value) && abs(value) <= 9007199254740991"
        fmt = "%.17g" if real else "%.0f"
        output = f"fprintf('{fmt}\\n', value);"
    return ('assert(eps(1.0) == 2^-52 && realmax() == (2 - 2^-52) * 2^1023);\n'
            'while true\n'
            '  line = fgetl(stdin);\n'
            '  if ~ischar(line), break; end\n'
            '  value = observe(str2double(line));\n'
            f"  if ~(isscalar(value) && {check}), error('wrong result type'); end\n"
            f"  {output}\nend\n")


_DRIVERS = {
    "r": ("R", _r, ("Rscript", "--vanilla")),
    "julia": ("jl", _julia, ("julia", "--startup-file=no", "--history-file=no", "--threads=1")),
    "matlab": ("m", _octave, ("octave-cli", "--quiet", "--no-init-file", "--no-site-file")),
}


def execute(target, text, kind, inputs):
    """Measure native Boolean, exactly representable whole-number or binary64 results."""
    if target not in _DRIVERS or kind not in KINDS:
        raise ValueError(f"unsupported science observation {target}/{kind}")
    guard_input(text, 4096, "science scalar source")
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
    wire = "".join(f"{x}\n" for x in inputs)
    guard_input(wire, 131_072, "science scalar inputs")
    suffix, driver, command = _DRIVERS[target]
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / f"observe.{suffix}").write_bytes(text.encode("utf-8"))
        script = f"probe.{suffix}"
        (work / script).write_bytes(driver(real, boolean).encode("ascii"))
        output, _ = call([*command, script], work, wire)
    return _decode(output, len(inputs), real, boolean)


def controls(targets=TARGETS):
    """Check fractions, wide whole results and strict native Boolean observations."""
    cap, maximum = 2**30, 2**31 - 1
    cases = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [-cap - maximum, -maximum, cap - maximum]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [maximum - cap, maximum, maximum + cap]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [0, 8, 9, 10, maximum], [600, 600, 600, 2, 2]),
        ("fee", {"n": 9, "op": ">=", "yes": 2, "no": 600}, [8, 9, 10], [600, 2, 2]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 15], [False, False, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
        ("current", {"n": 9}, [-0.5, 0.125, 0, 0.5, 2**31], [-4.5, 1.125, 0, 4.5, 9 * 2**31]),
        ("derivative", {"n": 3}, [-0.125, 0.1, 2.0], [-0.375, 0.30000000000000004, 6]),
    )
    for target in targets:
        for kind, args, inputs, expected in cases:
            text = emit(Plan(kind, args), target)
            if not same(execute(target, text, kind, inputs), expected):
                raise ValueError(f"{target}: incorrect {kind} boundary observations")
        integer = emit(Plan("counter", {"n": 0}), target)
        boolean = emit(Plan("bounded-predicate", {"n": 0, "op": ">="}), target)
        fraction = integer.replace("+ 0", "+ 0.5")
        for code, kind in ((integer, "bounded-predicate"), (boolean, "counter"), (fraction, "counter")):
            try:
                execute(target, code, kind, [1])
            except ReferenceError as exc:
                if "wrong result type" not in str(exc):
                    raise
            else:
                raise ValueError(f"{target}: wrong result type escaped the {kind} check")


def _main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", required=True, choices=TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    targets = tuple(args.targets)
    if len(set(targets)) != len(targets) or ("matlab" in targets and len(targets) != 1):
        parser.error("select r and/or julia, or select matlab alone")
    family = "scalar-matlab" if targets == ("matlab",) else "scalar-r-julia"
    receipts = seed(family, KINDS, targets, emit, execute, runtime, lambda: controls(targets))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} native {family} program pairs matched")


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
