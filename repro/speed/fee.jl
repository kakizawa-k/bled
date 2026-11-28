@@SOURCE@@
function sample(xs)
    total = 0
    start = time_ns()
    for (i,x) in enumerate(xs)
        if free(x); total += 1 + (i-1)%127; end
    end
    println("B ", time_ns()-start, " ", total)
end
xs = parse.(Int, readlines("inputs.txt"))
for r in 1:10; sample(xs); end
