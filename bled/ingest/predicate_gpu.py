"""Scalar integer predicates as OpenCL C and WGSL buffer kernels."""


TARGETS = ("opencl", "wgsl")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Compare int32 inputs and write uint32 results at indices 1 through count."""
    if plan.kind != "predicate" or target not in TARGETS:
        return None
    if plan.args.keys() != {"op", "n"}:
        return None
    operator, threshold = plan.args["op"], plan.args["n"]
    if operator not in (">", ">=") or type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT:
        return None

    if target == "opencl":
        return (
            "__attribute__((reqd_work_group_size(8, 1, 1)))\n"
            "__kernel void free_fee(__global const int *amounts, __global uint *matched, uint count) {\n"
            "    size_t i = get_global_id(0);\n"
            "    if (i < count) {\n"
            f"        matched[i + 1u] = amounts[i] {operator} {threshold} ? 1u : 0u;\n"
            "    }\n"
            "}\n"
        )
    return (
        "@group(0) @binding(0) var<storage, read> amounts: array<i32>;\n"
        "@group(0) @binding(1) var<storage, read_write> matched: array<u32>;\n"
        "@group(0) @binding(2) var<uniform> count: u32;\n\n"
        "@compute @workgroup_size(8)\n"
        "fn main(@builtin(global_invocation_id) id: vec3<u32>) {\n"
        "    let i = id.x;\n"
        "    if (i < count) {\n"
        f"        matched[i + 1u] = select(0u, 1u, amounts[i] {operator} {threshold}i);\n"
        "    }\n"
        "}\n"
    )
