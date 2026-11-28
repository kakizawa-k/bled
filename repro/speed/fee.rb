@@SOURCE@@
xs = File.readlines("inputs.txt").map(&:to_i)
10.times do
  total = 0
  start = Process.clock_gettime(Process::CLOCK_MONOTONIC, :nanosecond)
  xs.each_with_index { |x, i| total += 1 + i % 127 if free(x) }
  puts "B #{Process.clock_gettime(Process::CLOCK_MONOTONIC, :nanosecond) - start} #{total}"
end
