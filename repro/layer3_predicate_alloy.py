"""Evaluate closed Alloy Int comparisons with Alloy Analyzer and its 32-bit Kodkod evaluator."""
from functools import lru_cache
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.predicate_alloy import MAX_AMOUNT, emit
from bled.measure.memcap import guard_input
from layer2_reference import MissingReference, ReferenceError, call, version


DRIVER = """
import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.translator.A4Options;
import edu.mit.csail.sdg.translator.TranslateAlloyToKodkod;
import kodkod.ast.IntComparisonFormula;
import kodkod.ast.IntConstant;
import kodkod.engine.Evaluator;
import kodkod.engine.config.Options;
import kodkod.instance.Instance;
import kodkod.instance.Universe;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

class Probe {
  public static void main(String[] amounts) throws Exception {
    String source = Files.readString(Path.of("unit.als"));
    // A small empty solution provides the Analyzer's translation context.
    // Its bounded integers are never used to evaluate the input or threshold.
    var module = CompUtil.parseEverything_fromString(A4Reporter.NOP, source + "\\nrun {} for 5 Int");
    var frame = TranslateAlloyToKodkod.execute_command(A4Reporter.NOP, module.getAllReachableSigs(),
                                                        module.getAllCommands().get(0), new A4Options());
    if (!frame.satisfiable()) throw new IllegalStateException("no Alloy translation context");
    var options = new Options();
    options.setBitwidth(32);
    // The host supplies no integers or relations as atoms. Both integer operands
    // must come directly from Alloy's translation of the actual predicate call.
    var instance = new Instance(new Universe(List.of("unused")));
    var evaluator = new Evaluator(instance, options);
    for (String amount : amounts) {
      var expr = CompUtil.parseOneExpression_fromString(module, "matches[" + amount + "]");
      var node = TranslateAlloyToKodkod.alloy2kodkod(frame, expr);
      if (!(node instanceof IntComparisonFormula comparison)
          || !(comparison.left() instanceof IntConstant) || !(comparison.right() instanceof IntConstant)) {
        throw new IllegalArgumentException("expected a closed Alloy integer comparison");
      }
      System.out.println("MATCH=" + evaluator.evaluate(comparison));
    }
  }
}
"""


@lru_cache(maxsize=1)
def runtime(target):
    if target != "alloy":
        raise ValueError(target)
    with TemporaryDirectory() as temp:
        return version(target, Path(temp)) + " / Kodkod 32-bit closed integer evaluator"


def execute(target, source, kind, inputs):
    if (target != "alloy" or kind != "predicate" or len(inputs) > 128
            or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs)):
        raise ValueError("expected nonnegative int32 Alloy inputs")
    guard_input(source, 4096, "Alloy comparator")
    jar = os.environ.get("BLED_ALLOY_JAR")
    if not jar or not Path(jar).is_file():
        raise MissingReference("Alloy Analyzer jar (BLED_ALLOY_JAR)")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "Probe.java").write_text(DRIVER, encoding="utf-8")
        (work / "unit.als").write_text(source, encoding="utf-8")
        cmd = ["java", "-Xmx256m", "-XX:+UseSerialGC", "-XX:CompressedClassSpaceSize=32m",
               "-cp", str(Path(jar).resolve()), "Probe.java", *map(str, inputs)]
        output = call(cmd, work)[0].splitlines()
    if len(output) != len(inputs) or any(line not in ("MATCH=true", "MATCH=false") for line in output):
        raise ReferenceError("expected one native Alloy Boolean per input")
    return [line == "MATCH=true" for line in output]


def controls():
    for n in (0, 8, 2**30, MAX_AMOUNT - 1, MAX_AMOUNT):
        inputs = sorted({0, MAX_AMOUNT, *(x for x in (n - 1, n, n + 1) if 0 <= x <= MAX_AMOUNT)})
        for op in (">=", ">"):
            plan = Plan("predicate", {"op": op, "n": n})
            if execute("alloy", emit(plan, "alloy"), plan.kind, inputs) != [plan.execute(x) for x in inputs]:
                raise ValueError(f"Alloy {op} {n}: integer precision or equality lost")
    code = emit(Plan("predicate", {"op": ">=", "n": 8}), "alloy")
    if execute("alloy", code.replace(" >= ", " > "), "predicate", [7, 8, 9]) != [False, False, True]:
        raise ValueError("Alloy boundary mutant did not change the observation")
    try:
        execute("alloy", "pred matches[amount: Int] { some Int }", "predicate", [8])
    except ReferenceError as exc:
        if "expected a closed Alloy integer comparison" in str(exc):
            return
        raise
    raise ValueError("accepted an Alloy universe query in a closed arithmetic evaluator")
