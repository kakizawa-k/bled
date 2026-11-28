@@SOURCE@@
xs = File.stream!("inputs.txt") |> Enum.map(&(&1 |> String.trim() |> String.to_integer())) |> Enum.with_index()
for _ <- 1..10 do
  start = System.monotonic_time(:nanosecond)
  sum = Enum.reduce(xs, 0, fn {x,i}, a -> if Fee.free(x), do: a+1+rem(i,127), else: a end)
  IO.puts("B #{System.monotonic_time(:nanosecond)-start} #{sum}")
end
