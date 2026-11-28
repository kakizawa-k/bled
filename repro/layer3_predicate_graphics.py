"""Read back generated integer predicate fragment shaders on Mesa."""

from functools import lru_cache
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from layer2_gpu import context
from layer2_reference import MissingReference, ReferenceError, call, version

from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure


TARGETS = ("glsl", "hlsl")
MAX_AMOUNT = 2**31 - 1
VERTEX = """#version 450
layout(location = 0) in int in_amount;
layout(location = 0) flat out int amount;
uniform int width;
void main() {
    float x = (float(gl_VertexID) + 0.5) / float(width) * 2.0 - 1.0;
    gl_Position = vec4(x, 0.0, 0.0, 1.0);
    gl_PointSize = 1.0;
    amount = in_amount;
}
"""


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    """Report the renderer and compiler provided by the existing shader probe."""
    if target not in TARGETS:
        raise ValueError(f"unknown graphics predicate target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _fragment(target, source):
    if target == "glsl":
        return source
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "predicate.frag.hlsl").write_bytes(source.encode("utf-8"))
        call(["glslangValidator", "-D", "-V", "-S", "frag", "-e", "main", "--auto-map-locations",
              "predicate.frag.hlsl", "-o", "predicate.spv"], work)
        fragment, _ = call(["spirv-cross", "predicate.spv", "--version", "450"], work)
    return fragment


def run(target, source, inputs):
    """Render one pixel per input and require the canonical RGBA32UI result."""
    guard_input(source, 4096, "graphics predicate source")
    count = len(inputs)
    if count > 4096 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 4096 nonnegative int32 amounts")
    if target not in TARGETS:
        raise ValueError(f"unknown graphics predicate target: {target}")
    if not count:
        return []
    try:
        import moderngl as gl
    except ImportError as exc:
        raise MissingReference("ModernGL") from exc

    fragment = _fragment(target, source)
    ctx = context()
    try:
        program = ctx.program(vertex_shader=VERTEX, fragment_shader=fragment)
        program["width"].value = count
        amounts = ctx.buffer(struct.pack(f"={count}i", *inputs))
        vao = ctx.vertex_array(program, [(amounts, "1i", "in_amount")])
        initial = b"\xA5" * (16 * count)
        pixels = ctx.texture((count, 1), 4, data=initial, dtype="u4")
        target_buffer = ctx.framebuffer(color_attachments=[pixels])
        target_buffer.use()
        vao.render(mode=gl.POINTS, vertices=count)
        raw = target_buffer.read(components=4, dtype="u4", alignment=4)
    finally:
        ctx.release()
    if len(raw) != 16 * count:
        raise ReferenceError(f"{target}: expected {count} RGBA32UI pixels")
    results = []
    for red, green, blue, alpha in struct.iter_unpack("=4I", raw):
        if red not in (0, 1) or (green, blue, alpha) != (0, 0, 1):
            raise ReferenceError(f"{target}: invalid predicate pixel {(red, green, blue, alpha)!r}")
        results.append(red == 1)
    return results


def controls(targets=TARGETS):
    """Prove the renderer distinguishes adjacent int32 values and detects faults."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.predicate_graphics import emit

    plan = lower(read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    high = lower(read("python", 'def main():\n    amount = flow.input("amount")\n'
                     f"    free = amount >= {MAX_AMOUNT}"))
    amounts = [8, 9, 10, MAX_AMOUNT, 9, 0]
    expected = [False, False, True, True, False, False]
    inclusive = [False, True, True, True, True, False]
    high_inputs = [MAX_AMOUNT - 1, MAX_AMOUNT, MAX_AMOUNT - 2, MAX_AMOUNT]
    high_results = [False, True, False, True]
    if ([plan.execute(amount) for amount in amounts] != expected
            or [high.execute(amount) for amount in high_inputs] != high_results):
        raise ValueError("Bled failed the strict or upper-bound comparison")

    for target in targets:
        source = emit(plan, target)
        if run(target, source, amounts) != expected:
            raise ValueError(f"{target}: incorrect ordered predicate results")
        if run(target, emit(high, target), high_inputs) != high_results:
            raise ValueError(f"{target}: lost signed int32 precision")
        for changed in (source.replace(" > ", " >= "), source.replace(" > 9", " > 8")):
            if run(target, changed, amounts) != inclusive:
                raise ValueError(f"{target}: comparator fault escaped detection")
        wrong_channel = source.replace("hit, 0u, 0u, 1u", "0u, hit, 0u, 1u")
        wrong_word = source.replace("? 1u :", "? 2u :")
        for changed in (wrong_channel, wrong_word):
            try:
                run(target, changed, amounts)
            except ReferenceError:
                continue
            raise ValueError(f"{target}: invalid pixel escaped detection")


def measure(targets):
    """Collect native shader receipts using the shared Python predicate fixture."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.predicate_graphics import emit
    from layer1 import cases
    from layer2 import same
    from layer2_inputs import vectors
    from layer3_evidence import digest, input_digest, variants

    row = next(row for row in cases() if row["id"] == "python")
    plans = [lower(read("python", source)) for source in variants(row)]
    inputs, expected = vectors("predicate")
    bled_values = [[plan.execute(amount) for amount in inputs] for plan in plans]
    if not same(bled_values, expected) or same(*bled_values):
        raise ValueError("the Python fixture differs from the predicate oracle")
    receipts = []
    for target in targets:
        source = [emit(plan, target) for plan in plans]
        actual = [run(target, program, inputs) for program in source]
        if not same(actual, expected):
            raise ValueError(f"{target}: expected {expected!r}, observed {actual!r}")
        receipts.append(dict(family="predicate-graphics", kind="predicate", target=target,
                             inputs_sha256=input_digest(inputs), outputs=list(map(digest, source)),
                             runtime=runtime(target), values=actual))
    controls(targets)
    return receipts


def main():
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", required=True, choices=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} graphics target program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 180, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
