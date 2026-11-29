"""Recognize complete guarded signed-integer OpenCL C and WGSL kernels."""

import re


# This branch leaves the original OpenCL store kernel's tree untouched.
OPENCL_SUBTRACTION_GRAMMAR = r'''
signed_subtract_kernel: "__attribute__" "(" "(" "reqd_work_group_size" "(" INT "," INT "," INT ")" ")" ")" "__kernel" "void" NAME "(" "__global" "const" "int" "*" NAME "," "__global" "uint" "*" NAME "," "uint" NAME ")" "{" index_declaration (guarded_subtract | guarded_flag) "}"
index_declaration: "size_t" NAME "=" "get_global_id" "(" INT ")" ";"
guarded_subtract: "if" "(" NAME ("<" | "<=") NAME ")" "{" NAME "[" NAME "+" UINT_LITERAL "]" "=" "as_uint" "(" NAME "[" NAME "]" ("-" | "+") INT ")" ";" "}"
UINT_LITERAL: /(?:0|[1-9][0-9]*)u/
'''

SOURCES = {
    "opencl": (
        "__attribute__((reqd_work_group_size(8, 1, 1)))\n"
        "__kernel void free_fee(__global const int *amounts, __global uint *matched, uint count) {\n"
        "    size_t i = get_global_id(0);\n"
        "    if (i < count) {\n"
        "        matched[i + 1u] = as_uint(amounts[i] - ~);\n"
        "    }\n}\n"
    ),
    "wgsl": (
        "@group(0) @binding(0) var<storage, read> amounts: array<i32>;\n"
        "@group(0) @binding(1) var<storage, read_write> matched: array<u32>;\n"
        "@group(0) @binding(2) var<uniform> count: u32;\n\n"
        "@compute @workgroup_size(8)\n"
        "fn main(@builtin(global_invocation_id) id: vec3<u32>) {\n"
        "    let i = id.x;\n"
        "    if (i < count) {\n"
        "        matched[i + 1u] = bitcast<u32>(amounts[i] - ~i);\n"
        "    }\n}\n"
    ),
}
TARGETS = tuple(SOURCES)
MAX_DEDUCTION = 2**30
MARKER = 4711


def source(language, deduction):
    """Return an original kernel whose signed subtraction fits int32."""
    if language not in SOURCES or type(deduction) is not int or not 0 <= deduction <= MAX_DEDUCTION:
        raise ValueError("expected a bounded compute subtraction kernel")
    return SOURCES[language].replace("~", str(deduction))


def operands(language, tree):
    """Require the complete buffer interface, dispatch, bounds check, and dataflow."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    suffix = "i" if language == "wgsl" else ""
    literal = _capture(language, f"{MARKER}{suffix}", source(language, MARKER), tree)
    if literal is None or not re.fullmatch(rf"(0|[1-9][0-9]{{0,9}}){suffix}", literal):
        return None
    deduction = int(literal.removesuffix(suffix))
    return ("subtract", {"n": deduction}) if deduction <= MAX_DEDUCTION else None
