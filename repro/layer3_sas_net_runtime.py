"""Record independent Base SAS batch executions of the authored and exported net-amount steps."""

import argparse
import json
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile, TemporaryDirectory

from bled.ingest import read, sas_net_input
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, call
from layer3_evidence import digest, input_digest
from layer3_net_runtime import validate


def _read_file(path, limit):
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError(f"missing or oversized SAS batch output: {path.name}")
    return path.read_text(encoding="utf-8-sig")


def _release(log):
    if re.search(r"^\s*ERROR(?:\s+[0-9]+(?:-[0-9]+)?)?:", log, re.MULTILINE | re.IGNORECASE):
        raise ValueError("SAS reported an error in the batch log")
    releases = re.findall(r"^BLED_SAS_RELEASE=([A-Za-z0-9._+-]{1,80})$", log, re.MULTILINE)
    codes = re.findall(r"^BLED_SAS_END=(.*)$", log, re.MULTILINE)
    if len(releases) != 1 or not any(c.isdigit() for c in releases[0]) or codes != ["0"]:
        raise ValueError("expected one SAS release and a successful final SYSCC in the batch log")
    return "SAS " + releases[0]


def _net(shape, values):
    if not re.fullmatch(r"NET[ ]+1[ ]*", shape.rstrip("\n")) or len(shape.splitlines()) != 1:
        raise ValueError("expected exactly one numeric NET column in WORK.NET_ORDERS")
    rows = values.splitlines()
    if len(rows) != 1 or not re.fullmatch(r"[ ]*-?(?:0|[1-9][0-9]{0,9})[ ]*", rows[0]):
        raise ValueError("expected exactly one integer observation in WORK.NET_ORDERS")
    return int(rows[0])


def _driver(inputs):
    steps = ["options nosource nosource2;", "%put BLED_SAS_RELEASE=&sysvlong4;"]
    for index, amount in enumerate(inputs):
        if type(amount) is not int or abs(amount) > 2**30:
            raise ValueError("expected signed integer inputs within the subtraction profile")
        steps.append(f"""data work.orders;
  length amount 8;
  amount = {amount};
run;
%include 'unit.sas';
proc contents data=work.net_orders out=work.shape(keep=name type) noprint;
run;
data _null_;
  set work.shape;
  name=upcase(name);
  file 'shape{index}.txt';
  put name $32. type 2.;
run;
data _null_;
  set work.net_orders;
  file 'net{index}.txt';
  put net best32.;
run;
proc datasets library=work nolist;
  delete orders net_orders shape;
quit;""")
    steps.append("%put BLED_SAS_END=&syscc;")
    return "\n".join(steps) + "\n"


def _execute(sas, unit, inputs):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        library = work / "library"
        library.mkdir()
        (work / "unit.sas").write_bytes(unit.encode("utf-8"))
        (work / "driver.sas").write_text(_driver(inputs), encoding="ascii")
        call([sas, "-sysin", "driver.sas", "-work", str(library), "-log", "run.log",
              "-print", "out.lst", "-encoding", "utf-8", "-errorabend"], work)
        version = _release(_read_file(work / "run.log", 2**20))
        observations = [
            _net(_read_file(work / f"shape{i}.txt", 4096), _read_file(work / f"net{i}.txt", 4096))
            for i in range(len(inputs))
        ]
        return version, observations


def measure():
    sas = shutil.which("sas")
    if not sas:
        raise MissingReference("Base SAS batch executable 'sas' is unavailable; run on a licensed host with sas on PATH")
    inputs, expected = vectors("subtract")
    bounds = [-2**30, -1, 0, 8, 9, 10, 2**30]
    record = dict(id="sas", kind="subtract", method="separate-run", inputs_sha256=input_digest(inputs),
                  source=[], output=[], source_values=[], output_values=[])
    releases = set()
    for fee in (7, 8, 9):
        data = inputs if fee != 9 else bounds
        wanted = expected[fee - 7] if fee != 9 else [value - 9 for value in bounds]
        authored = sas_net_input.source(fee)
        original = read("sas", authored)
        plsql = read("plsql", f"BEGIN net := amount - {fee}; END;")
        generated = export_unit(plsql, "sas")
        for unit in (original, plsql, read("sas", generated)):
            plan = lower(unit)
            if plan.kind != "subtract" or plan.args != {"n": fee} or not same([plan.execute(x) for x in data], wanted):
                raise ValueError(f"unexpected Bled plan or results for deduction {fee}")
        source_version, source_values = _execute(sas, authored, data)
        output_version, output_values = _execute(sas, generated, data)
        releases.update((source_version, output_version))
        if not same(source_values, wanted) or not same(output_values, wanted):
            raise ValueError(f"SAS observations disagree with the boundary oracle for deduction {fee}")
        if fee == 9:
            record["control"] = dict(deduction=fee, source_sha256=digest(authored), output_sha256=digest(generated),
                                     inputs=data, source_values=source_values, output_values=output_values)
        else:
            record["source"].append(digest(authored))
            record["output"].append(digest(generated))
            record["source_values"].append(source_values)
            record["output_values"].append(output_values)
    if len(releases) != 1:
        raise ValueError("inconsistent SAS release across source and generated program runs")
    record["source_runtime"] = record["output_runtime"] = releases.pop()
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    temporary = None
    try:
        receipt = measure()
        validate(receipt)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.out.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(receipt, stream, indent=2)
            stream.write("\n")
        temporary.replace(args.out)
    except (MissingReference, ReferenceError, OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
