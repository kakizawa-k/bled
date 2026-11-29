"""Compile the generated unit with a driver that reads only external inputs."""

from functools import lru_cache
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_compiled import emit
from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call


TOOL = {"c": "cc", "cpp": "c++", "rust": "rustc", "go": "go"}
INT_RANGES = {
    "subtract": (-2**30, 2**30), "counter": (-2**30, 2**30),
    "fee": (0, 2**31 - 1), "bounded-predicate": (-16, 15), "invocations": (0, 256),
}
REAL = {"current", "derivative"}


@lru_cache(maxsize=len(TOOL))
def runtime(target):
    with TemporaryDirectory() as directory:
        out, err = call([TOOL[target], "version" if target == "go" else "--version"], Path(directory))
    return (out.strip() or err.strip()).splitlines()[0]


def _c_driver(target, real, boolean):
    if target == "cpp":
        dtype = "double" if real else "std::int64_t"
        result = "bool" if boolean else dtype
        check = (f"static_assert(std::is_same_v<decltype(&observe), {result} (*)({dtype})>);\n")
        check += "static_assert(std::numeric_limits<double>::is_iec559 && std::numeric_limits<double>::digits == 53);\n" if real else ""
        return ('#include <cstdint>\n#include <iostream>\n#include <iomanip>\n#include <limits>\n#include <type_traits>\n'
                '#include "unit.cpp"\n' + check + f'int main() {{\n    {dtype} x;\n'
                '    std::cout << std::boolalpha << std::setprecision(17);\n'
                '    while (std::cin >> x) std::cout << observe(x) << \'\\n\';\n'
                '    return std::cin.eof() ? 0 : 1;\n}\n')

    dtype = "double" if real else "int64_t"
    result = "bool" if boolean else dtype
    check = f'_Static_assert(_Generic(&observe, {result} (*)({dtype}): 1, default: 0), "wrong observation ABI");\n'
    if real:
        check += '_Static_assert(FLT_RADIX == 2 && DBL_MANT_DIG == 53 && DBL_MAX_EXP == 1024, "expected binary64");\n'
    read = '"%lf"' if real else '"%" SCNd64'
    if boolean:
        report = 'puts(observe(x) ? "true" : "false")'
    else:
        fmt = '"%.17g\\n"' if real else '"%" PRId64 "\\n"'
        report = f"printf({fmt}, observe(x))"
    return ('#include <float.h>\n#include <inttypes.h>\n#include <stdbool.h>\n#include <stdio.h>\n#include "unit.c"\n'
            + check + f'int main(void) {{\n    {dtype} x;\n'
            f'    while (scanf({read}, &x) == 1) {report};\n'
            '    return feof(stdin) ? 0 : 1;\n}\n')


def _rust_driver(real, boolean):
    dtype = "f64" if real else "i64"
    result = "bool" if boolean else dtype
    fmt = "{:.17e}" if real else "{}"
    return ("use std::io::{self, BufRead};\nmod unit;\nfn main() {\n"
            f"    let observe: fn({dtype}) -> {result} = unit::observe;\n"
            "    for line in io::stdin().lock().lines() {\n"
            f"        let x = line.unwrap().parse::<{dtype}>().unwrap();\n"
            f'        println!("{fmt}", observe(x));\n    }}\n}}\n')


def _go_driver(real, boolean):
    dtype = "float64" if real else "int64"
    result = "bool" if boolean else dtype
    fmt = "%.17g" if real else "%v"
    return ('package main\n\nimport (\n\t"bufio"\n\t"fmt"\n\t"io"\n\t"log"\n\t"os"\n'
            '\t"runtime.test/scalarprobe/observation"\n)\n\nfunc main() {\n'
            f'\tvar observe func({dtype}) {result} = observation.Observe\n'
            '\tinput := bufio.NewReader(os.Stdin)\n\tfor {\n'
            f'\t\tvar x {dtype}\n\t\t_, err := fmt.Fscan(input, &x)\n'
            '\t\tif err == io.EOF {\n\t\t\treturn\n\t\t}\n'
            '\t\tif err != nil {\n\t\t\tlog.Fatal(err)\n\t\t}\n'
            f'\t\tfmt.Printf("{fmt}\\n", observe(x))\n\t}}\n}}\n')


def _compile(target, source, real, boolean, work, exe):
    if target in ("c", "cpp"):
        ext, std = ("c", "c17") if target == "c" else ("cpp", "c++17")
        (work / f"unit.{ext}").write_bytes(source.encode("utf-8"))
        driver = f"driver.{ext}"
        (work / driver).write_text(_c_driver(target, real, boolean), encoding="ascii")
        return [TOOL[target], f"-std={std}", "-Wall", "-Wextra", "-Werror", "-pedantic", "-O2", driver, "-o", exe]
    if target == "rust":
        (work / "unit.rs").write_bytes(source.encode("utf-8"))
        (work / "driver.rs").write_text(_rust_driver(real, boolean), encoding="ascii")
        return ["rustc", "--edition=2021", "-Dwarnings", "-O", "driver.rs", "-o", exe]
    unit = work / "observation"
    unit.mkdir()
    (unit / "unit.go").write_bytes(source.encode("utf-8"))
    (work / "driver.go").write_text(_go_driver(real, boolean), encoding="ascii")
    (work / "go.mod").write_text("module runtime.test/scalarprobe\n\ngo 1.20\n", encoding="ascii")
    return ["go", "build", "-p=1", "-mod=readonly", "-o", exe, "."]


def _decode(text, count, real, boolean):
    try:
        values = [json.loads(line) for line in text.splitlines()]
    except ValueError as exc:
        raise ReferenceError("invalid scalar observation output") from exc
    if len(values) != count:
        raise ReferenceError(f"expected {count} scalar observations, got {len(values)}")
    if real:
        if any(type(v) not in (float, int) or abs(v) > 2**62 or not math.isfinite(v) for v in values):
            raise ReferenceError("expected finite numeric observations")
        return [int(v) if type(v) is float and v.is_integer() else v for v in values]
    if boolean:
        if any(type(v) is not bool for v in values):
            raise ReferenceError("expected Boolean observations")
    elif any(type(v) is not int or not -(2**63) <= v < 2**63 for v in values):
        raise ReferenceError("expected signed int64 observations")
    return values


def execute(dest, source, kind, inputs):
    if dest not in TOOL:
        raise ValueError(f"unknown compiled target {dest}")
    guard_input(source, 4096, "compiled scalar source")
    if len(inputs) > 4096:
        raise ValueError(f"expected at most 4096 {kind} inputs")
    real = kind in REAL
    boolean = kind == "bounded-predicate"
    if real:
        valid = all(type(x) in (float, int) and abs(x) <= 2**31 for x in inputs)
    else:
        lo, hi = INT_RANGES[kind]
        valid = all(type(x) is int and lo <= x <= hi for x in inputs)
    if not valid:
        raise ValueError(f"expected in-range {kind} inputs")
    wire = "".join(f"{x}\n" for x in inputs)
    guard_input(wire, 131072, "compiled scalar inputs")
    with TemporaryDirectory() as directory:
        work = Path(directory)
        exe = work / "probe.exe"
        call(_compile(dest, source, real, boolean, work, exe), work)
        return _decode(call([exe], work, wire)[0], len(inputs), real, boolean)


def controls():
    """Check typed results, signed and fractional boundaries, and planted faults."""
    cap, maximum = 2**30, 2**31 - 1
    cases = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [-cap - maximum, -maximum, cap - maximum]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [maximum - cap, maximum, maximum + cap]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [0, 8, 9, 10, maximum], [600, 600, 600, 2, 2]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 1, 15], [False, False, True, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
        ("current", {"n": 9}, [-0.5, 0.125, 0, 0.5, 2**31], [-4.5, 1.125, 0, 4.5, 9 * 2**31]),
        ("derivative", {"n": 9}, [-0.125, 0.5, 1, 2], [-1.125, 4.5, 9, 18]),
    )
    for dest in TOOL:
        for kind, args, inputs, expected in cases:
            output = execute(dest, emit(Plan(kind, args), dest), kind, inputs)
            if output != expected or list(map(type, output)) != list(map(type, expected)):
                raise ValueError(f"{dest}: incorrect {kind} boundary observations")

        strict = cases[2]
        args = {**strict[1], "op": ">="}
        if execute(dest, emit(Plan("fee", args), dest), "fee", strict[2]) != [600, 600, 2, 2, 2]:
            raise ValueError(f"{dest}: escaped the planted comparison fault")
        if execute(dest, emit(Plan("current", {"n": 8}), dest), "current", [-0.5, 0.125]) != [-4, 1]:
            raise ValueError(f"{dest}: escaped the planted coefficient fault")

        wrong_type = emit(Plan("counter", {"n": 0}), dest)
        if execute(dest, wrong_type, "counter", [0, 1]) != [0, 1]:
            raise ValueError(f"{dest}: the wrong-type control itself did not return integers")
        try:
            execute(dest, wrong_type, "bounded-predicate", [0, 1])
        except ReferenceError:
            continue
        raise ValueError(f"{dest}: an integer result passed the Boolean ABI check")
