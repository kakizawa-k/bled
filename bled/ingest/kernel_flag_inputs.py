"""Guarded integer classification in a GPU buffer; one flag per active element."""
import re

SOURCES = {
    "cuda": """__global__ void scale(int *words) {
    const unsigned int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < static_cast<unsigned int>(words[0])) {
        words[i + 2] = (~ <= words[i + 2]) ? 1 : 0;
    }
}
""",
    "metal": """kernel void scale(device int *words, uint i [[thread_position_in_grid]]) {
    if (i < uint(words[0])) {
        words[i + 2] = (~ <= words[i + 2]) ? 1 : 0;
    }
}
""",
    "opencl": """__attribute__((reqd_work_group_size(8, 1, 1)))
__kernel void free_fee(__global const int *amounts, __global uint *matched, uint count) {
    size_t i = get_global_id(0);
    if (i < count) {
        matched[i + 1u] = (~ <= amounts[i]) ? 1u : 0u;
    }
}
""",
}
TARGETS = tuple(SOURCES)


def source(language, n):
    return SOURCES[language].replace("~", str(n))


OPENCL_FLAG = r'''
guarded_flag: "if" "(" NAME "<" NAME ")" "{" NAME "[" NAME "+" UINT_LITERAL "]" "=" "(" INT "<=" NAME "[" NAME "]" ")" "?" UINT_LITERAL ":" UINT_LITERAL ";" "}"
'''
METAL_FLAG = r'''
flag_kernel: "if" "(" NAME "<" "uint" "(" NAME "[" INT "]" ")" ")" "{" NAME "[" NAME "+" INT "]" "=" "(" INT "<=" NAME "[" NAME "+" INT "]" ")" "?" INT ":" INT ";" "}"
'''


def operands(language, tree):
    if language not in TARGETS:
        return None
    from .collection_profiles import _capture

    value = _capture(language, "4711", source(language, 4711), tree)
    if value is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        return None
    if int(value) <= 2**31 - 1:
        return "predicate", {"op": ">=", "n": int(value)}
    return None
