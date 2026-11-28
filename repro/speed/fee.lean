@@SOURCE@@
instance (x : Nat) : Decidable (free x) := by unfold free; infer_instance
def main : IO Unit := do
  let text ← IO.FS.readFile "inputs.txt"
  let xs := (text.splitOn "\n").filterMap String.toNat?
  for _ in [0:10] do
    let start ← IO.monoNanosNow
    let mut total := 0
    for (x, i) in xs.zipIdx do
      if free x then total := total + 1 + i % 127
    let stop ← IO.monoNanosNow
    IO.println s!"B {stop-start} {total}"
