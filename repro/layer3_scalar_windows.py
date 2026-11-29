"""Execute typed scalar output with SQL Server LocalDB and Microsoft PQTest."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_windows import KINDS, TARGETS, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import ReferenceError, call
from layer2_windows import CONNECT, powershell
from layer3_predicate_windows import _json, _require, runtime
from layer3_scalar_compiled import INT_RANGES, REAL, _decode


SQL_DRIVER = CONNECT.replace("Database=master", "Database=tempdb") + r"""
try {
    $q.CommandText = Get-Content -Raw -LiteralPath 'scalar.sql'
    $q.CommandTimeout = 5
    $mode = (Get-Content -Raw -LiteralPath 'mode.txt').Trim()
    $culture = [System.Globalization.CultureInfo]::InvariantCulture
    $binding = [System.Data.SqlDbType]::BigInt
    switch ($mode) {
        'integer' { $dbType = 'bigint'; $clrType = [long] }
        'boolean' { $dbType = 'bit'; $clrType = [bool] }
        'real' { $dbType = 'float'; $clrType = [double]; $binding = [System.Data.SqlDbType]::Float }
        default { throw 'unknown scalar result mode' }
    }
    $parameter = $q.Parameters.Add('@amount', $binding)
    $transaction = $c.BeginTransaction()
    $q.Transaction = $transaction
    foreach ($line in (Get-Content -LiteralPath 'inputs.txt')) {
        if ($mode -eq 'real') { $parameter.Value = [double]::Parse($line, $culture) }
        else { $parameter.Value = [long]::Parse($line, $culture) }
        $reader = $q.ExecuteReader()
        try {
            if ($reader.FieldCount -ne 1 -or $reader.GetName(0) -cne 'observed' -or
                $reader.GetDataTypeName(0) -cne $dbType -or $reader.GetFieldType(0) -ne $clrType -or
                !$reader.Read() -or $reader.IsDBNull(0)) {
                throw "expected one nonnull SQL Server $dbType named observed"
            }
            $value = $reader.GetValue(0)
            if ($reader.Read() -or $reader.NextResult()) { throw 'expected exactly one scalar result' }
            if ($mode -eq 'boolean') { if ($value) { 'true' } else { 'false' } }
            elseif ($mode -eq 'real') { $value.ToString('G17', $culture) }
            else { $value.ToString($culture) }
        } finally {
            $reader.Dispose()
        }
    }
} finally {
    try {
        if ($transaction) { $transaction.Rollback(); $transaction.Dispose() }
    } finally {
        $q.Dispose()
        $c.Dispose()
    }
}
"""


def _sql(source, inputs, real, boolean, work):
    (work / "scalar.sql").write_bytes(source.encode("utf-8"))
    (work / "mode.txt").write_text("real" if real else "boolean" if boolean else "integer", encoding="ascii")
    (work / "inputs.txt").write_text("".join(f"{x}\n" for x in inputs), encoding="ascii")
    return _decode(powershell(SQL_DRIVER, work, call), len(inputs), real, boolean)


def _powerquery(source, inputs, real, boolean, work):
    raw_inputs = ",".join(f"{'Double.From' if real else 'Int64.From'}({x})" for x in inputs)
    query = work / "scalar.query.pq"
    query.write_bytes(f"let observe = (\n{source}\n)\nin List.Transform({{{raw_inputs}}}, observe)\n".encode("utf-8"))
    out, _ = call(["PQTest.exe", "run-test", "-q", query], work)
    records = _json(out, "Power Query M")
    if type(records) is not list or len(records) != 1 or type(records[0]) is not dict:
        raise ReferenceError("Power Query M: expected one PQTest result record")
    result = records[0]
    if result.get("Status") != "Passed":
        raise ReferenceError(f"Power Query M: query failed with status {result.get('Status')!r}")
    rows = result.get("Output")
    if type(rows) is not list or any(type(row) is not dict or "Value" not in row for row in rows):
        raise ReferenceError("Power Query M: expected PQTest value records")
    # PQTest encodes integral doubles as JSON integers. Fractional probes
    # check real precision, and neither numeric mode accepts JSON Booleans.
    values = "\n".join(json.dumps(row["Value"]) for row in rows)
    return _decode(values, len(inputs), real, boolean)


def execute(target, source, kind, inputs):
    """Run standalone native output with unchanged bounded scalar inputs."""
    _require(target)
    guard_input(source, 4096, "Windows scalar source")
    if len(inputs) > 128:
        raise ValueError("expected at most 128 scalar amounts")
    real, boolean = kind in REAL, kind == "bounded-predicate"
    if real:
        valid = all(type(x) in (int, float) and abs(x) <= 2**31 for x in inputs)
    else:
        lo, hi = INT_RANGES[kind]
        valid = all(type(x) is int and lo <= x <= hi for x in inputs)
    if not valid:
        raise ValueError(f"expected in-range {kind} inputs")
    if not inputs:
        return []
    with TemporaryDirectory() as folder:
        run = _sql if target == "tsql" else _powerquery
        return run(source, inputs, real, boolean, Path(folder))


def controls(targets=TARGETS):
    """Exercise numeric boundaries, independent type checks, and planted faults."""
    cap = 2**30
    observations = (
        ("subtract", {"n": 2**31 - 1}, [-cap, 0, cap], [1 - 3 * cap, 1 - 2 * cap, 1 - cap]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [8, 9, 10], [600, 600, 2]),
        ("fee", {"n": 9, "op": ">=", "yes": 2, "no": 600}, [8, 9, 10], [600, 2, 2]),
        ("current", {"n": 3}, [-0.125, 0.1, 2.0], [-0.375, 0.30000000000000004, 6]),
        ("current", {"n": 8}, [-0.125, 0.1, 2.0], [-1, 0.8, 16]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 15], [False, False, True, True]),
    )
    malformed = {
        "tsql": (("counter", "SELECT 1 AS observed;"),
                 ("current", "SELECT CONVERT(bigint, 1) AS observed;"),
                 ("bounded-predicate", "SELECT CONVERT(bigint, 1) AS observed;"),
                 ("counter", "SELECT CONVERT(bigint, NULL) AS observed;"),
                 ("counter", "SELECT CONVERT(bigint, 1) AS observed UNION ALL SELECT CONVERT(bigint, 2);")),
        "powerquery": (("counter", "(x as number) as number => 1.5"),
                       ("current", "(x as number) as logical => true"),
                       ("bounded-predicate", "(x as number) as number => 1"),
                       ("counter", "(x as number) as nullable number => null"),
                       ("counter", "(x as number) as list => {1, 2}")),
    }
    for target in targets:
        for kind, args, inputs, expected in observations:
            code = emit(Plan(kind, args), target)
            if not same(execute(target, code, kind, inputs), expected):
                raise ValueError(f"{target}: incorrect {kind} boundary or mutation result")
        for kind, source in malformed[target]:
            try:
                execute(target, source, kind, [1])
            except ReferenceError:
                continue
            raise ValueError(f"{target}: malformed {kind} result escaped detection")


def main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    targets = tuple(dict.fromkeys(args.targets))
    records = seed("scalar-windows", KINDS, targets, emit, execute, runtime, lambda: controls(targets))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} distinct Windows scalar target program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 240, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
