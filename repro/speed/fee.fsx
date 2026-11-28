open System.IO
open System.Diagnostics
@@SOURCE@@
let xs = File.ReadAllLines("inputs.txt") |> Array.map int
for _ in 1..10 do
    let mutable sum = 0
    let start = Stopwatch.GetTimestamp()
    for i in 0..xs.Length-1 do
        if free xs[i] then sum <- sum + 1 + i % 127
    let ns = (Stopwatch.GetTimestamp() - start) * 1000000000L / Stopwatch.Frequency
    printfn "B %d %d" ns sum
