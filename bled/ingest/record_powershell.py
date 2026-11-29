"""PowerShell 7 row selection over JSON documents."""


def emit(plan, target):
    """Emit a function streaming complete selected rows in input order."""
    if target != "powershell" or plan.kind != "filter-rows" or plan.args.keys() != {"op", "n"}:
        return None
    operator = {">": "-gt", ">=": "-ge"}.get(plan.args["op"])
    threshold = plan.args["n"]
    if operator is None or type(threshold) is not int or not 0 <= threshold < 2**31:
        return None
    return (
        "function Select-BledRow([System.Text.Json.JsonElement] $Rows) {\n"
        "    foreach ($row in $Rows.EnumerateArray()) {\n"
        "        $amount = [System.Text.Json.JsonElement]::new()\n"
        "        if ($row.TryGetProperty('amount', [ref]$amount) -and\n"
        "            $amount.ValueKind -eq [System.Text.Json.JsonValueKind]::Number -and\n"
        f"            $amount.GetInt64() {operator} {threshold}) {{\n"
        "            $row\n"
        "        }\n"
        "    }\n"
        "}\n"
    )
