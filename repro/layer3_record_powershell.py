"""Observe filtered, ordered JSON rows from the standalone PowerShell 7 function."""

from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2 import same
from layer2_reference import ReferenceError, call, version


DRIVER = """\
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/unit.ps1"
$document = [System.Text.Json.JsonDocument]::Parse([Console]::In.ReadToEnd())
$writer = [System.Text.Json.Utf8JsonWriter]::new([Console]::OpenStandardOutput())
try {
    $writer.WriteStartArray()
    foreach ($dataset in $document.RootElement.EnumerateArray()) {
        $writer.WriteStartArray()
        foreach ($row in (Select-BledRow $dataset)) {
            if ($row -isnot [System.Text.Json.JsonElement] -or
                $row.ValueKind -ne [System.Text.Json.JsonValueKind]::Object) {
                throw 'Expected a JSON object for each selected row'
            }
            $row.WriteTo($writer)
        }
        $writer.WriteEndArray()
    }
    $writer.WriteEndArray()
    $writer.Flush()
} finally {
    $writer.Dispose()
    $document.Dispose()
}
"""


@lru_cache(maxsize=1)
def runtime(target):
    if target != "powershell":
        raise ValueError(f"unexpected target {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def execute(target, source, kind, inputs):
    if (target, kind) != ("powershell", "filter-rows"):
        raise ValueError(f"unexpected observation {target}/{kind}")
    guard_input(source, 4096, "PowerShell row filter")
    if len(inputs) > 128:
        raise ValueError("expected at most 128 datasets")
    for rows in inputs:
        if type(rows) is not list or len(rows) > 256:
            raise ValueError("expected at most 256 rows per dataset")
        for row in rows:
            if type(row) is not dict:
                raise ValueError("expected a JSON record")
            amount = row.get("amount")
            if amount is not None and (type(amount) is not int or not -2**53 < amount < 2**53):
                raise ValueError("expected a missing, null, or JSON-safe integer amount")
    wire = json.dumps(inputs, allow_nan=False)
    guard_input(wire, 131072, "PowerShell row datasets")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "unit.ps1").write_bytes(source.encode("utf-8"))
        (work / "observe.ps1").write_text(DRIVER, encoding="ascii")
        output, _ = call(["pwsh", "-NoProfile", "-NonInteractive", "-File", "observe.ps1"], work, wire)
    values = json.loads(output)
    if (type(values) is not list or len(values) != len(inputs)
            or any(type(rows) is not list or any(type(row) is not dict for row in rows) for rows in values)):
        raise ReferenceError("expected one array of selected objects per input dataset")
    return values


def controls():
    """Check a third threshold, the whole selected row, order and multiplicity."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.record_powershell import emit

    plan = lower(read("sas", "data big; set orders; where amount >= 9; run;"))
    high = {"id": "Z", "amount": 11, "tag": ["大小", None]}
    ten = {"id": "A", "amount": 10, "date": "2001-01-01T00:00:00Z"}
    equal = {"id": "B", "amount": 9}
    inputs = [[], [equal], [high, {"amount": None}, equal, ten, high, {"Amount": 20}, {"amount": -1}]]
    expected = [[], [equal], [high, equal, ten, high]]
    code = emit(plan, "powershell")
    if (not same([plan.execute(rows) for rows in inputs], expected)
            or not same(execute("powershell", code, "filter-rows", inputs), expected)):
        raise ValueError("PowerShell row filter lost the boundary, a field or input order")
    changed = code.replace("-ge 9", "-gt 9")
    if not same(execute("powershell", changed, "filter-rows", inputs), [[], [], [high, ten, high]]):
        raise ValueError("PowerShell comparison mutation escaped detection")
