@@SOURCE@@
local xs = {}
for line in io.lines("inputs.txt") do xs[#xs+1] = tonumber(line) end
for r=1,10 do
    local sum = 0
    local start = os.clock()
    for i,x in ipairs(xs) do if free(x) then sum=sum+1+(i-1)%127 end end
    print(string.format("B %.0f %d",(os.clock()-start)*1e9,sum))
end
