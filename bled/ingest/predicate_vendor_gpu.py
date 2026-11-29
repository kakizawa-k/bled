"""Emit an in-place int32 predicate kernel for Metal or NVIDIA CUDA.

The buffer at binding 0 starts with the element count and one guard
word. The next count positions hold nonnegative int32 amounts and are
replaced, in order, by exactly 0 or 1. Padding and guards are preserved.
"""


TARGETS = ("metal", "cuda")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Return one bounded comparison kernel, or None for a different profile."""
    if target not in TARGETS or plan.kind != "predicate" or plan.args.keys() != {"n", "op"}:
        return None
    n, op = plan.args["n"], plan.args["op"]
    if type(n) is not int or not 0 <= n <= MAX_AMOUNT or op not in (">", ">="):
        return None
    if target == "metal":
        entry = "kernel void scale(device int *words [[buffer(0)]], uint i [[thread_position_in_grid]]) {\n"
        uint = "uint"
    else:
        entry = ("__global__ void scale(int *words) {\n"
                 "    const unsigned int i = blockIdx.x * blockDim.x + threadIdx.x;\n")
        uint = "unsigned int"
    return (entry + f"    const {uint} count = static_cast<{uint}>(words[0]);\n"
            "    if (i < count) {\n"
            f"        const {uint} slot = i + 2u;\n"
            f"        words[slot] = words[slot] {op} {n} ? 1 : 0;\n"
            "    }\n}\n")
