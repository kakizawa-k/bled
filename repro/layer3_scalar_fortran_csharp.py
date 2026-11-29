"""Compile and execute the generated scalar functions using GFortran and Mono."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_fortran_csharp import KINDS, TARGETS, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import ReferenceError, call, version
from layer3_scalar_compiled import INT_RANGES, REAL, _decode


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    if target not in TARGETS:
        raise ValueError(f"unknown typed scalar target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _fortran(real, boolean):
    operand = "real(real64)" if real else "integer(int64)"
    if boolean:
        check = ("    type is (logical)\n      if (value) then\n        write(output_unit, '(a)') 'true'\n"
                 "      else\n        write(output_unit, '(a)') 'false'\n      end if\n")
    elif real:
        check = ("    type is (real(real64))\n"
                 "      if (.not. ieee_is_finite(value)) error stop 'nonfinite result'\n"
                 "      write(output_unit, '(es26.17e3)') value\n")
    else:
        check = "    type is (integer(int64))\n      write(output_unit, '(i0)') value\n"
    return ("program probe\n"
            "  use iso_fortran_env, only: int64, real64, input_unit, output_unit, iostat_end\n"
            "  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite\n"
            "  use observation, only: observe\n  implicit none\n"
            f"  {operand} :: x\n"
            "  integer :: status\n"
            "  if (radix(0.0_real64) /= 2 .or. digits(0.0_real64) /= 53 .or. &\n"
            "      maxexponent(0.0_real64) /= 1024) error stop 'expected binary64'\n"
            "  do\n    read(input_unit, *, iostat=status) x\n"
            "    if (status == iostat_end) exit\n"
            "    if (status /= 0) error stop 'wrong input type'\n"
            "    call report(observe(x))\n  end do\n"
            "contains\n  subroutine report(value)\n    class(*), intent(in) :: value\n"
            "    select type (value)\n" + check +
            "    class default\n      error stop 'wrong result type'\n"
            "    end select\n  end subroutine\nend program\n")


def _csharp(real, boolean):
    operand = "double" if real else "long"
    result = "bool" if boolean else operand
    style = "Float" if real else "Integer"
    if boolean:
        output = 'Console.WriteLine((bool)value ? "true" : "false");'
    elif real:
        output = ('var number = (double)value;\n'
                  '            if (double.IsInfinity(number) || double.IsNaN(number))\n'
                  '                throw new ArgumentException("nonfinite result");\n'
                  '            Console.WriteLine(number.ToString("G17", CultureInfo.InvariantCulture));')
    else:
        output = 'Console.WriteLine(((long)value).ToString(CultureInfo.InvariantCulture));'
    return ("using System;\nusing System.Globalization;\n"
            "public static class Probe\n{\n    public static void Main()\n    {\n"
            "        string line;\n        while ((line = Console.ReadLine()) != null)\n        {\n"
            f"            var x = {operand}.Parse(line, NumberStyles.{style}, CultureInfo.InvariantCulture);\n"
            "            object value = Observation.Observe(x);\n"
            f'            if (!(value is {result})) throw new ArgumentException("wrong result type");\n'
            f"            {output}\n"
            "        }\n    }\n}\n")


def execute(target, text, kind, inputs):
    """Compile the native function and check the actual result type before decoding."""
    if target not in TARGETS or kind not in KINDS:
        raise ValueError(f"unsupported typed scalar observation {target}/{kind}")
    guard_input(text, 4096, "typed scalar source")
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
    guard_input(wire, 131_072, "typed scalar inputs")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        if target == "fortran":
            (work / "observation.f90").write_bytes(text.encode("utf-8"))
            (work / "probe.f90").write_bytes(_fortran(real, boolean).encode("ascii"))
            call(["gfortran", "-std=f2008", "observation.f90", "probe.f90", "-o", "probe.exe"], work)
            command = [work / "probe.exe"]
        else:
            (work / "Observation.cs").write_bytes(text.encode("utf-8"))
            (work / "Probe.cs").write_bytes(_csharp(real, boolean).encode("ascii"))
            call(["mcs", "-nologo", "-out:probe.exe", "Observation.cs", "Probe.cs"], work)
            command = ["mono", "probe.exe"]
        output, _ = call(command, work, wire)
    return _decode(output, len(inputs), real, boolean)


def controls(targets=TARGETS):
    """Check signed arithmetic, changed comparisons, physical fractions and type faults."""
    cap, maximum = 2**30, 2**31 - 1
    probes = (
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
        for kind, args, inputs, expected in probes:
            text = emit(Plan(kind, args), target)
            if not same(execute(target, text, kind, inputs), expected):
                raise ValueError(f"{target}: incorrect {kind} boundary observations")
        integer = emit(Plan("counter", {"n": 0}), target)
        boolean = emit(Plan("bounded-predicate", {"n": 0, "op": ">="}), target)
        physical = emit(Plan("current", {"n": 0}), target)
        if target == "fortran":
            wrong_real = (physical.replace("only: real64", "only: real64, int64")
                          .replace("real(real64) :: y", "integer(int64) :: y")
                          .replace("y = x * 0.0_real64", "y = 0_int64"))
            if "integer(int64) :: y" not in wrong_real:
                raise ValueError("could not change the Fortran result declaration")
        else:
            wrong_real = physical.replace("double Observe", "long Observe").replace("return x * 0.0", "return 0L")
        for text, kind in ((integer, "bounded-predicate"), (boolean, "counter"), (wrong_real, "current")):
            try:
                execute(target, text, kind, [1])
            except ReferenceError as exc:
                if "wrong result type" not in str(exc):
                    raise
            else:
                raise ValueError(f"{target}: wrong result type escaped the {kind} check")


def _main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    targets = tuple(args.targets)
    if len(set(targets)) != len(targets):
        parser.error("select each target once")
    records = seed("scalar-fortran-csharp", KINDS, targets, emit, execute, runtime, lambda: controls(targets))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native Fortran and C# scalar program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        _main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 240, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
