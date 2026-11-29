"""Reference observers for a disposable Windows CI runner."""

import json
from pathlib import Path
from importlib.util import find_spec
import shutil
import sys


def powershell(code, work, call):
    (work / "probe.ps1").write_text("$ErrorActionPreference='Stop'\n" + code, encoding="utf-8-sig")
    return call(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", work / "probe.ps1"], work)[
        0
    ].strip()


CONNECT = r"""
$c = New-Object System.Data.SqlClient.SqlConnection('Server=(localdb)\MSSQLLocalDB;Database=master;Integrated Security=true;Connect Timeout=25')
$c.Open()
$q=$c.CreateCommand()
"""


def version(lang, work, call, missing):
    if sys.platform != "win32":
        raise missing("Windows reference host")
    if lang == "powerquery":
        path = shutil.which("PQTest.exe")
        if not path:
            raise missing("Microsoft Power Query SDK PQTest.exe")
        return "Microsoft PQTest " + powershell(
            "(Get-Command PQTest.exe).FileVersionInfo.ProductVersion", work, call
        )
    if lang == "tsql":
        if not shutil.which("SqlLocalDB.exe"):
            raise missing("SQL Server Express LocalDB instance tools")
        return powershell(
            CONNECT
            + '\n$q.CommandText="select @@version"\n$q.ExecuteScalar().Split([char]10)[0]\n$c.Dispose()',
            work,
            call,
        )
    # Do not change the host's macro security or VB project access setting.
    if lang == "dax" or find_spec("pyopenvba") is not None:
        version = powershell("""
if (-not [Type]::GetTypeFromProgID('Excel.Application')) { 'NO_EXCEL'; exit }
$x=New-Object -ComObject Excel.Application
try { $x.Version + '.' + $x.Build } finally { $x.Quit() }
""", work, call)
        if version == "NO_EXCEL":
            raise missing(version)
        return ("Excel Data Model DAX " if lang == "dax" else "Excel VBA ") + version
    result = powershell(
        r"""
if (-not [Type]::GetTypeFromProgID('Excel.Application')) { 'NO_EXCEL'; exit }
$x=New-Object -ComObject Excel.Application
try {
    $x.Visible=$false
    $x.DisplayAlerts=$false
    $b=$x.Workbooks.Add()
    if (!$b.VBProject -or !$b.VBProject.VBComponents) { 'NO_VBPROJECT'; exit }
    "Excel VBA " + $x.Version
} finally {
    if ($b) { $b.Close($false) }
    $x.Quit()
}
""",
        work,
        call,
    )
    if result in ("NO_EXCEL", "NO_VBPROJECT"):
        raise missing(result)
    return result


def execute(lang, source, data, work, call):
    if lang == "powerquery":
        (work / "fee.query.pq").write_text(
            "List.Transform({" + ",".join(map(str, data)) + "}, (amount) => " + source + ")"
        )
        (row,) = json.loads(call(["PQTest.exe", "run-test", "-q", work / "fee.query.pq"], work)[0])
        if row["Status"] != "Passed":
            raise ValueError(str(row.get("Error", row["Status"])))
        return [r["Value"] for r in row["Output"]]
    if lang == "tsql":
        sql = "DECLARE @amount int, @net int; SET @amount=@input; " + source + " SELECT @net;"
        (work / "fee.sql").write_text(sql)
        script = (
            CONNECT
            + """
$q.CommandText=Get-Content -Raw fee.sql
$p=$q.Parameters.Add('@input',[System.Data.SqlDbType]::Int)
try { foreach ($v in @(%s)) { $p.Value=$v; $q.ExecuteScalar() } } finally { $c.Dispose() }
"""
            % ",".join(map(str, data))
        )
        return [int(x) for x in powershell(script, work, call).splitlines()]
    if lang == "dax":
        (work / "fee.dax").write_text(source, encoding="utf-8")
        (work / "inputs.json").write_text(json.dumps(data))
        script = Path(__file__).with_name("layer2_dax.ps1").read_text(encoding="utf-8")
        return [int(x) for x in powershell(script, work, call).splitlines()]
    if find_spec("pyopenvba") is not None:
        from pyopenvba import ExcelFile
        path = work / "fee.xlsm"
        with ExcelFile.create_new(path) as book:
            book.set_module("Module1", "Public Function freeFee(amount As Long) As Boolean\r\n"
                            + source + "\r\nEnd Function\r\n")
            book.save()
        with ExcelFile(path) as book:
            if source not in book.get_module("Module1").splitlines():
                raise ValueError("packaged VBA module did not retain the fixture")
        script = """
$x=New-Object -ComObject Excel.Application
try {
    $x.Visible=$false
    $x.DisplayAlerts=$false
    $x.AutomationSecurity=2 # apply the Office user's macro policy
    $b=$x.Workbooks.Open((Join-Path (Get-Location) 'fee.xlsm'),0,$true)
    if (!$b.HasVBProject) { throw "packaged workbook has no VBA project" }
    try {
        foreach ($v in @(%s)) { [int]$x.Run($b.Name + '!freeFee', [int]$v) }
    } catch {
        if ($_.Exception.Message -match 'Cannot run the macro|マクロ.*実行できません') { 'INVOCATION_DECLINED' }
        else { throw }
    }
} finally {
    if ($b) { $b.Close($false) }
    $x.Quit()
}
""" % ",".join(map(str, data))
        values = powershell(script, work, call).splitlines()
        if values == ["INVOCATION_DECLINED"]:
            from layer2_reference import ReferenceDeclined
            raise ReferenceDeclined("Excel opened the workbook but could not run its macro under current settings")
        return [bool(int(v)) for v in values]
    (work / "fee.bas").write_text(
        "Public Function freeFee(amount As Long) As Boolean\n" + source + "\nEnd Function"
    )
    script = """
$x=New-Object -ComObject Excel.Application
try {
    $x.Visible=$false
    $x.DisplayAlerts=$false
    $b=$x.Workbooks.Add()
    $module=$b.VBProject.VBComponents.Add(1)
    $module.CodeModule.AddFromString((Get-Content -Raw fee.bas))
    foreach ($v in @(%s)) { [int]$x.Run($b.Name + '!freeFee', [int]$v) }
} finally {
    if ($b) { $b.Close($false) }
    $x.Quit()
}
""" % ",".join(map(str, data))
    return [bool(int(v)) for v in powershell(script, work, call).splitlines()]
