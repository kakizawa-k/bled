"""Execute generated predicates on SQL Server LocalDB and Microsoft PQTest."""

import argparse
from functools import lru_cache
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from bled.ingest import read
from bled.ingest.observe import Plan, lower
from bled.ingest.predicate_windows import MAX_AMOUNT, TARGETS, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import MissingReference, ReferenceError, call, version
from layer2_windows import CONNECT, powershell


SQL_DRIVER = CONNECT.replace("Database=master", "Database=tempdb") + r"""
try {
    $q.CommandText = Get-Content -Raw -LiteralPath 'predicate.sql'
    $q.CommandTimeout = 5
    $inputParameter = $q.Parameters.Add('@amount', [System.Data.SqlDbType]::Int)
    $transaction = $c.BeginTransaction()
    $q.Transaction = $transaction
    $results = [System.Collections.Generic.List[bool]]::new()
    $amounts = ConvertFrom-Json -InputObject (Get-Content -Raw -LiteralPath 'inputs.json')
    foreach ($amount in $amounts) {
        $inputParameter.Value = [int]$amount
        $reader = $q.ExecuteReader()
        try {
            if ($reader.FieldCount -ne 1 -or $reader.GetName(0) -cne 'matched' -or
                $reader.GetDataTypeName(0) -cne 'bit' -or $reader.GetFieldType(0) -ne [bool] -or
                !$reader.Read() -or $reader.IsDBNull(0)) {
                throw 'expected one nonnull SQL Server bit named matched'
            }
            $results.Add($reader.GetBoolean(0))
            if ($reader.Read() -or $reader.NextResult()) { throw 'expected exactly one predicate result' }
        } finally {
            $reader.Dispose()
        }
    }
    ConvertTo-Json -InputObject ($results.ToArray()) -Compress
} finally {
    try {
        if ($transaction) { $transaction.Rollback(); $transaction.Dispose() }
    } finally {
        $q.Dispose()
        $c.Dispose()
    }
}
"""


def _require(target):
    if target not in TARGETS:
        raise ValueError(f"unknown predicate target {target}")
    if sys.platform != "win32":
        raise MissingReference("Windows reference host")
    program = "SqlLocalDB.exe" if target == "tsql" else "PQTest.exe"
    if not shutil.which(program):
        raise MissingReference(program)


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    _require(target)
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _json(output, target):
    try:
        return json.loads(output)
    except ValueError as exc:
        raise ReferenceError(f"{target}: invalid native JSON results") from exc


def _booleans(values, count, target):
    if type(values) is not list or len(values) != count or any(type(x) is not bool for x in values):
        raise ReferenceError(f"{target}: expected {count} independently typed Boolean results")
    return values


def _sql(source, inputs, work):
    (work / "predicate.sql").write_bytes(source.encode("utf-8"))
    (work / "inputs.json").write_text(json.dumps(inputs), encoding="ascii")
    values = _json(powershell(SQL_DRIVER, work, call), "T-SQL")
    return _booleans(values, len(inputs), "T-SQL")


def _powerquery(source, inputs, work):
    encoded = ",".join(map(str, inputs))
    driver = f"let predicate = (\n{source}\n)\nin List.Transform({{{encoded}}}, predicate)\n"
    query = work / "predicate.query.pq"
    query.write_bytes(driver.encode("utf-8"))
    output, _ = call(["PQTest.exe", "run-test", "-q", query], work)
    records = _json(output, "Power Query M")
    if type(records) is not list or len(records) != 1 or type(records[0]) is not dict:
        raise ReferenceError("Power Query M: expected one PQTest result record")
    record = records[0]
    if record.get("Status") != "Passed":
        raise ReferenceError(f"Power Query M: query failed with status {record.get('Status')!r}")
    rows = record.get("Output")
    if type(rows) is not list or any(type(row) is not dict or "Value" not in row for row in rows):
        raise ReferenceError("Power Query M: expected a list of PQTest value records")
    return _booleans([row["Value"] for row in rows], len(inputs), "Power Query M")


def run(target, source, inputs):
    """Send typed input separately and observe the target's native Boolean values."""
    _require(target)
    guard_input(source, 4096, "Windows predicate source")
    if len(inputs) > 128 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 128 nonnegative Int32 amounts")
    if not inputs:
        return []
    with TemporaryDirectory() as temp:
        observe = _sql if target == "tsql" else _powerquery
        return observe(source, inputs, Path(temp))


def controls(targets=TARGETS):
    """Check threshold sensitivity, signed integer limits, and malformed results."""
    plan = lower(read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    amounts, expected = [0, 8, 9, 10, MAX_AMOUNT], [False, False, False, True, True]
    if not same([plan.execute(x) for x in amounts], expected):
        raise ValueError("Bled lost the independent predicate control")
    malformed = {
        "tsql": ("SELECT 1 AS matched;", "SELECT CONVERT(bit, NULL) AS matched;",
                 "SELECT CONVERT(bit, 1) AS matched UNION ALL SELECT CONVERT(bit, 0);"),
        "powerquery": ("(amount as number) as number => 1",
                       "(amount as number) as nullable logical => null",
                       "(amount as number) as list => {true, false}"),
    }
    for target in targets:
        source = emit(plan, target)
        if not same(run(target, source, amounts), expected):
            raise ValueError(f"{target}: incorrect strict comparison")
        for changed in (source.replace(" > 9", " >= 9"), source.replace(" > 9", " > 8")):
            if not same(run(target, changed, amounts), [False, False, True, True, True]):
                raise ValueError(f"{target}: comparison mutation escaped detection")
        for op, want in ((">", [False, False]), (">=", [False, True])):
            code = emit(Plan("predicate", {"n": MAX_AMOUNT, "op": op}), target)
            if not same(run(target, code, [MAX_AMOUNT - 1, MAX_AMOUNT]), want):
                raise ValueError(f"{target}: incorrect comparison at the Int32 maximum")
        for invalid in malformed[target]:
            try:
                run(target, invalid, [1])
            except ReferenceError:
                continue
            raise ValueError(f"{target}: malformed native result escaped detection")


def measure(targets):
    """Collect independent target receipts before the shared family is registered."""
    from layer3_patterns import seed

    return seed("predicate-windows", ("predicate",), targets, emit,
                lambda dest, code, kind, inputs: run(dest, code, inputs), runtime, lambda: controls(targets))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} Windows predicate target program pairs matched")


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
