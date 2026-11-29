"""Scalar integer predicates as GLSL and HLSL fragment shaders."""


TARGETS = ("glsl", "hlsl")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Read a flat signed int32 varying and write the result to an unsigned red channel."""
    if plan.kind != "predicate" or target not in TARGETS:
        return None
    if plan.args.keys() != {"op", "n"}:
        return None
    operator, threshold = plan.args["op"], plan.args["n"]
    if operator not in (">", ">=") or type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT:
        return None

    decision = f"    uint hit = amount {operator} {threshold} ? 1u : 0u;\n"
    if target == "glsl":
        return (
            "#version 450\n"
            "layout(location = 0) flat in int amount;\n"
            "layout(location = 0) out uvec4 matched;\n"
            "void main() {\n"
            + decision +
            "    matched = uvec4(hit, 0u, 0u, 1u);\n"
            "}\n"
        )
    return (
        "uint4 main(nointerpolation int amount : TEXCOORD0) : SV_Target0 {\n"
        + decision +
        "    return uint4(hit, 0u, 0u, 1u);\n"
        "}\n"
    )
