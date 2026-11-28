$values = ConvertFrom-Json -InputObject (Get-Content -Raw -LiteralPath 'inputs.json')
$owned = $false
$book = $null
$excel = New-Object -ComObject Excel.Application
try {
    if ($excel.Workbooks.Count -ne 0) { throw 'expected an isolated Excel instance without open workbooks' }
    $owned = $true
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $book = $excel.Workbooks.Add()
    $sheet = $book.Worksheets.Item(1)
    $sheet.Cells.Item(1,1) = 'CaseIndex'
    $sheet.Cells.Item(1,2) = 'Amount'
    for ($i = 0; $i -lt $values.Count; $i++) {
        $sheet.Cells.Item($i + 2,1) = [double]$i
        $sheet.Cells.Item($i + 2,2) = [double]$values[$i]
    }
    $table = $sheet.ListObjects.Add(1, $sheet.Range('A1:B' + ($values.Count + 1)), $null, 1)
    $table.Name = 'PredicateInputs'
    $book.SaveAs((Join-Path (Get-Location) 'predicate.xlsx'), 51)
    $null = $book.Connections.Add2('PredicateModel', '', 'WORKSHEET;' + $book.FullName, 'PredicateInputs', 7, $true, $false)
    $model = $book.Model
    $model.Initialize()
    $connection = $model.DataModelConnection.ModelConnection.ADOConnection
    $query = Get-Content -Raw -LiteralPath 'predicate.dax'
    $rows = $connection.Execute($query)
    try {
        if ($rows.Fields.Count -ne 2) { throw 'expected two DAX observation columns' }
        $indexField = $rows.Fields.Item(0)
        $flagField = $rows.Fields.Item(1)
        if ($flagField.Type -ne 11) { throw "expected a native DAX Boolean field, got ADO type $($flagField.Type)" }
        $observed = [System.Collections.Generic.List[bool]]::new()
        while (!$rows.EOF) {
            $index = $indexField.Value
            if ($index -is [bool] -or $index -is [string] -or $null -eq $index -or $index -ne $observed.Count) {
                throw 'DAX rows did not preserve the expected case indices'
            }
            $flag = $flagField.Value
            if ($flag -isnot [bool]) { throw 'expected a native DAX Boolean row value' }
            $observed.Add($flag)
            $rows.MoveNext()
        }
        ConvertTo-Json -InputObject ($observed.ToArray()) -Compress
    } finally {
        $rows.Close()
    }
} finally {
    try {
        if ($book) { $book.Close($false) }
    } finally {
        if ($owned) { $excel.Quit() }
    }
}
