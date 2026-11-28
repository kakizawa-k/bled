from time import perf_counter_ns
@@SOURCE@@
    return free

class Flow:
    def input(self, name):
        return {"amount": self.amount}[name]

flow = Flow()
with open("inputs.txt") as stream:
    xs = list(map(int, stream))
for r in range(10):
    total = 0
    start = perf_counter_ns()
    for i, flow.amount in enumerate(xs):
        if main():
            total += 1 + i % 127
    print("B", perf_counter_ns() - start, total)
