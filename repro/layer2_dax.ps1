$ErrorActionPreference = "Stop"
$excel = New-Object -ComObject Excel.Application
try {
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $book = $excel.Workbooks.Add()
    $sheet = $book.Worksheets.Item(1)
    $values = (Get-Content -Raw inputs.json | ConvertFrom-Json)
    $sheet.Cells.Item(1,1) = "Input"
    for ($i = 0; $i -lt $values.Count; $i++) {
        $sheet.Cells.Item($i + 2,1) = [double]$values[$i]
    }
    $table = $sheet.ListObjects.Add(1, $sheet.Range("A1:A" + ($values.Count + 1)), $null, 1)
    $table.Name = "Orders"
    $book.SaveAs((Join-Path (Get-Location) "orders.xlsx"), 51)
    $null = $book.Connections.Add2("OrdersModel", "", "WORKSHEET;" + $book.FullName, "Orders", 7, $true, $false)
    $model = $book.Model
    $model.Initialize()
    $connection = $model.DataModelConnection.ModelConnection.ADOConnection
    $source = (Get-Content -Raw fee.dax).Trim()
    $name, $formula = $source -split '=', 2
    $measures = "DEFINE MEASURE 'Orders'[Amount] = MAX('Orders'[Input]) MEASURE 'Orders'[" + $name.Trim() + "] = " + $formula
    foreach ($value in $values) {
        $query = $measures + " EVALUATE ROW(`"Observed`", CALCULATE([" + $name.Trim() + "], 'Orders'[Input] = " + $value + "))"
        $result = $connection.Execute($query)
        [int]$result.Fields.Item(0).Value
        $result.Close()
    }
} finally {
    if ($book) { $book.Close($false) }
    $excel.Quit()
}
