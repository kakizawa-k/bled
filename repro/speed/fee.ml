@@SOURCE@@
let () =
  let f = open_in "inputs.txt" in
  let xs = Array.init 4096 (fun _ -> int_of_string (input_line f)) in
  close_in f;
  for r = 1 to 10 do
    let sum = ref 0 in
    let start = Unix.gettimeofday () in
    Array.iteri (fun i x -> if free x then sum := !sum + 1 + i mod 127) xs;
    Printf.printf "B %.0f %d\n" ((Unix.gettimeofday () -. start) *. 1e9) !sum
  done
