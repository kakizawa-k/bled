"""Simulate the emitted two-terminal component with OpenModelica."""
import argparse
import csv
from functools import lru_cache
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled import ingest
from bled.ingest.conductance_modelica import emit
from bled.ingest.observe import lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2_reference import ReferenceError, call, version


_RUN = """\
loadFile("BledConductance.mo"); getErrorString();
loadFile("ConductanceProbe.mo"); getErrorString();
simulate(ConductanceProbe, startTime=0.0, stopTime=0.01, numberOfIntervals=1, outputFormat="csv");
getErrorString();
"""


@lru_cache(maxsize=1)
def runtime(target):
    if target != "modelica":
        raise ValueError(f"unknown conductance target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _fixture(voltages):
    values = ", ".join(repr(float(voltage)) for voltage in voltages)
    return f"""\
model ConductanceProbe
  model FixedPotentials
    BledConductance.Pin p, n;
    parameter Real voltage(unit="V");
    parameter Real reference(unit="V") = 1.5;
  equation
    p.v = reference + voltage;
    n.v = reference;
  end FixedPotentials;

  parameter Integer count = {len(voltages)};
  parameter Real applied[count](each unit="V") = {{{values}}};
  BledConductance devices[count];
  FixedPotentials sources[count](voltage=applied);
  Real voltage[count](each unit="V");
  Real positive[count](each unit="A");
  Real negative[count](each unit="A");
equation
  for j in 1:count loop
    connect(sources[j].p, devices[j].p);
    connect(sources[j].n, devices[j].n);
    voltage[j] = sources[j].p.v - sources[j].n.v;
    positive[j] = -sources[j].p.i;
    negative[j] = -sources[j].n.i;
  end for;
end ConductanceProbe;
"""


def _observe(csv_path, inputs):
    if csv_path.stat().st_size > 131_072:
        raise ReferenceError("OpenModelica conductance output exceeded the CSV size cap")
    with csv_path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        result = None
        for row in reader:
            measured = []
            for index, expected in enumerate(inputs, 1):
                try:
                    voltage, positive, negative = (float(row[f"{key}[{index}]"])
                                                   for key in ("voltage", "positive", "negative"))
                except (KeyError, TypeError, ValueError) as exc:
                    raise ReferenceError("missing or malformed OpenModelica terminal observation") from exc
                if voltage != expected or not math.isfinite(positive) or negative != -positive:
                    raise ReferenceError("terminal observation violates applied voltage or current balance")
                measured.append(int(positive) if positive.is_integer() else positive)
            if result is not None and result != measured:
                raise ReferenceError("static conductance changed between simulation samples")
            result = measured
    if result is None:
        raise ReferenceError("OpenModelica returned no conductance samples")
    return result


def execute(target, text, kind, inputs):
    """Return signed current entering p for each applied differential voltage."""
    if target != "modelica" or kind != "current":
        raise ValueError(f"unsupported conductance observation {target}/{kind}")
    guard_input(text, 4096, "Modelica conductance")
    if len(inputs) > 32 or any(type(x) not in (int, float) or not -1024 <= x <= 1024
                               or x * 16 != int(x * 16) for x in inputs):
        raise ValueError("expected at most 32 voltages in sixteenths within +/-1024 V")
    if not inputs:
        return []
    fixture = _fixture(inputs)
    guard_input(fixture, 8192, "Modelica fixture")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "BledConductance.mo").write_bytes(text.encode("utf-8"))
        (work / "ConductanceProbe.mo").write_bytes(fixture.encode("ascii"))
        (work / "run.mos").write_bytes(_RUN.encode("ascii"))
        out, err = call(["omc", "run.mos"], work)
        data = work / "ConductanceProbe_res.csv"
        if not data.is_file():
            raise ReferenceError(f"OpenModelica produced no conductance CSV: {(out + err)[-1000:]}")
        return _observe(data, inputs)


def controls():
    """Use a third gain, fractional voltages and a planted polarity reversal."""
    unit = ingest.read("verilogams", "analog I(p,n) <+ 9 * V(p,n);")
    plan = lower(unit)
    voltages = [-2, -0.125, 0, 0.5, 3]
    expected = [-18, -1.125, 0, 4.5, 27]
    if [plan.execute(x) for x in voltages] != expected:
        raise ValueError("Bled changed the gain or polarity")
    generated = emit(plan, "modelica")
    if execute("modelica", generated, "current", voltages) != expected:
        raise ValueError("OpenModelica conductance disagreed with the source observation")
    reversed_source = generated.replace("voltage = p.v - n.v", "voltage = n.v - p.v")
    reversed_expected = [18, 1.125, 0, -4.5, -27]
    if reversed_source == generated or execute("modelica", reversed_source, "current", voltages) != reversed_expected:
        raise ValueError("the polarity mutation escaped detection")


def _main():
    from layer1 import cases
    from layer2 import same
    from layer2_inputs import vectors
    from layer2_reference import reference
    from layer3_evidence import digest, input_digest, variants

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-source", action="store_true", help="also rerun original OpenVAF/ngspice cases")
    args = parser.parse_args()
    row = next(row for row in cases() if row["id"] == "verilogams")
    sources = variants(row)
    inputs, expected = vectors("current")
    plans = [lower(ingest.read("verilogams", source)) for source in sources]
    bled = [[plan.execute(x) for x in inputs] for plan in plans]
    if not same(bled, expected) or same(*bled):
        raise ReferenceError("Bled conductance disagreed with the boundary oracle or lost the gain")
    if args.verify_source:
        original = [reference("verilogams", source, "current", inputs) for source in sources]
        if not same(original, expected):
            raise ReferenceError("OpenVAF/ngspice conductance disagreed with the boundary oracle")
    generated = [emit(plan, "modelica") for plan in plans]
    observed = [execute("modelica", source, "current", inputs) for source in generated]
    if not same(observed, expected):
        raise ReferenceError("OpenModelica conductance disagreed with the boundary oracle")
    controls()
    receipt = dict(family="conductance-modelica", kind="current", target="modelica", inputs_sha256=input_digest(inputs),
                   outputs=list(map(digest, generated)), runtime=runtime("modelica"), values=observed)
    args.out.write_text(json.dumps([receipt], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Verilog-AMS to Modelica matched both static conductance variants")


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
