$ErrorActionPreference = "Stop"
[int[]]$xs = Get-Content inputs.txt
foreach ($r in 1..10) {
    $sum = 0
    $watch = [Diagnostics.Stopwatch]::StartNew()
    for ($i=0; $i -lt $xs.Length; $i++) {
        $amount = $xs[$i]
        @@SOURCE@@
        if ($free) { $sum += 1+$i%127 }
    }
    $watch.Stop()
    "B " + [long]($watch.ElapsedTicks * (1e9 / [Diagnostics.Stopwatch]::Frequency)) + " " + $sum
}
