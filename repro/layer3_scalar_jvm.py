"""Compile native JVM targets and verify their primitive method signatures."""

from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_jvm import TARGETS, emit
from bled.measure.memcap import guard_input
from layer2 import same
from layer2_reference import ReferenceError, call, version
from layer3_scalar_compiled import INT_RANGES, REAL, _decode


VM_OPTIONS = ("-XX:+UseSerialGC", "-XX:ActiveProcessorCount=2", "-XX:CompressedClassSpaceSize=48m",
              "-XX:ReservedCodeCacheSize=48m")
COMPILERS = {"java": ("javac", "java"), "kotlin": ("kotlinc", "kt"), "scala": ("scalac", "scala")}
DRIVER = """import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

public final class Driver {
    public static void main(String[] args) throws Exception {
        boolean real = args[0].equals("real");
        boolean predicate = args[0].equals("boolean");
        Class<?> input = real ? double.class : long.class;
        Class<?> result = predicate ? boolean.class : input;
        Method observe = Class.forName("Observation").getDeclaredMethod("observe", input);
        if (!Modifier.isStatic(observe.getModifiers()) || observe.getReturnType() != result) {
            throw new IllegalArgumentException("wrong observation ABI");
        }
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(System.in))) {
            String line;
            while ((line = reader.readLine()) != null) {
                Object value;
                if (real) {
                    value = Double.valueOf(line);
                } else {
                    value = Long.valueOf(line);
                }
                System.out.println(observe.invoke(null, value));
            }
        }
    }
}
"""


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    with TemporaryDirectory() as directory:
        work = Path(directory)
        engine = version("java", work)
        if target == "java":
            return engine
        tool = "kotlinc" if target == "kotlin" else "scala"
        out, err = call([tool, *_compiler_options(384), "-version"], work)
        compiler = next(line.strip() for line in (out + "\n" + err).splitlines() if tool in line.lower())
        return f"{compiler} / {engine}"


def _compiler_options(heap):
    return [f"-J{option}" for option in (f"-Xmx{heap}m", *VM_OPTIONS)]


@lru_cache(maxsize=1)
def _driver():
    with TemporaryDirectory() as directory:
        work = Path(directory)
        (work / "Driver.java").write_text(DRIVER, encoding="ascii")
        call(["javac", *_compiler_options(128), "--release", "17", "Driver.java"], work)
        return (work / "Driver.class").read_bytes()


def execute(target, code, kind, inputs):
    guard_input(code, 4096, "JVM scalar source")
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
    guard_input(wire, 131072, "JVM scalar inputs")
    compiler, extension = COMPILERS[target]
    variable_type = "real" if real else "boolean" if boolean else "integer"
    with TemporaryDirectory() as directory:
        work = Path(directory)
        file = f"Observation.{extension}"
        (work / file).write_bytes(code.encode("utf-8"))
        heap = 128 if target == "java" else 384
        release = ["--release", "17"] if target == "java" else []
        call([compiler, *_compiler_options(heap), *release, "-d", ".", file], work)
        (work / "Driver.class").write_bytes(_driver())
        out, _ = call(["java", "-Xmx96m", *VM_OPTIONS, "-cp", ".", "Driver", variable_type], work, wire)
        return _decode(out, len(inputs), real, boolean)


def controls():
    """Check overflow-sensitive arithmetic, binary64, and planted faults."""
    cap = 2**30
    cases = (
        ("subtract", {"n": 2**31 - 1}, [-cap, 0, cap], [1 - 3*cap, 1 - 2*cap, 1 - cap]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [8, 9, 10], [600, 600, 2]),
        ("fee", {"n": 9, "op": ">=", "yes": 2, "no": 600}, [8, 9, 10], [600, 2, 2]),
        ("current", {"n": 3}, [-0.125, 0.1, 2.0], [-0.375, 0.30000000000000004, 6]),
        ("current", {"n": 8}, [-0.125, 0.1, 2.0], [-1, 0.8, 16]),
    )
    for target in COMPILERS:
        for kind, args, inputs, expected in cases:
            if not same(execute(target, emit(Plan(kind, args), target), kind, inputs), expected):
                raise ValueError(f"{target}: incorrect {kind} boundary or mutation result")

        wrong_bool = emit(Plan("counter", {"n": 0}), target)
        try:
            execute(target, wrong_bool, "bounded-predicate", [0, 1])
        except ReferenceError as exc:
            if "wrong observation ABI" not in str(exc):
                raise
        else:
            raise ValueError(f"{target}: an integer result passed the Boolean ABI check")
