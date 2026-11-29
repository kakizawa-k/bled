"""Read two fragment shaders and a compute shader which classify integer samples."""
import re


SOURCES = {
    "glsl": """#version 450
layout(location = 0) flat in int amount;
layout(location = 0) out uvec4 color;
void main() {
    bool visible = ~ <= amount;
    color = uvec4(uint(visible), 0u, 0u, 1u);
}
""",
    "hlsl": """uint4 main(nointerpolation int sampleValue : TEXCOORD0) : SV_Target0 {
    bool visible = ~ <= sampleValue;
    return uint4(visible ? 1u : 0u, 0u, 0u, 1u);
}
""",
    "wgsl": """@group(0) @binding(0) var<storage, read> samples: array<i32>;
@group(0) @binding(1) var<storage, read_write> flags: array<u32>;
@group(0) @binding(2) var<uniform> count: u32;

@compute @workgroup_size(8)
fn main(@builtin(global_invocation_id) gid: vec3<u32>) {
    if (gid.x >= count) { return; }
    let visible = ~i <= samples[gid.x];
    flags[1u + gid.x] = select(0u, 1u, visible);
}
""",
}
TARGETS = tuple(SOURCES)


def source(language, n):
    return SOURCES[language].replace("~", str(n))


def operands(language, tree):
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    suffix = "i" if language == "wgsl" else ""
    token = _capture(language, "4711" + suffix, source(language, 4711), tree)
    if token is None or not re.fullmatch(r"(0|[1-9][0-9]{0,9})" + suffix, token):
        return None
    n = int(token.removesuffix(suffix))
    if n <= 2**31 - 1:
        return "predicate", {"op": ">=", "n": n}
    return None
