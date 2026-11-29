"""Execute generated integer predicate kernels on OpenCL and WebGPU."""

from functools import lru_cache
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from layer2_domains import opencl_device
from layer2_reference import MissingReference, ReferenceError, version

from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure


TARGETS = ("opencl", "wgsl")
MAX_AMOUNT = 2**31 - 1
LANES = 8
SENTINEL = 0xA5A5A5A5


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    """Report the target language runtime and device used to execute the kernel."""
    if target not in TARGETS:
        raise ValueError(f"unknown GPU predicate target: {target}")
    if target == "wgsl":
        wgpu, adapter, _ = _wgsl_context()
        return f"wgpu {wgpu.__version__} / {adapter.info['device']}"
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _opencl(source, amounts, initial, count, groups):
    try:
        import numpy as np
        import pyopencl as cl
    except ImportError as exc:
        raise MissingReference("PyOpenCL and NumPy") from exc

    try:
        device = opencl_device()
    except cl.LogicError as exc:
        raise MissingReference("CPU OpenCL ICD") from exc
    if device is None:
        raise MissingReference("CPU OpenCL device")
    if not device.endian_little:
        raise MissingReference("little-endian CPU OpenCL device")

    context = cl.Context([device])
    queue = cl.CommandQueue(context)
    kernel = cl.Program(context, source).build(options=["-cl-std=CL1.2"]).free_fee
    src = np.array(amounts, dtype="<i4")
    dest = np.array(initial, dtype="<u4")
    flags = cl.mem_flags
    input_buffer = cl.Buffer(context, flags.READ_ONLY | flags.COPY_HOST_PTR, hostbuf=src)
    output_buffer = cl.Buffer(context, flags.READ_WRITE | flags.COPY_HOST_PTR, hostbuf=dest)
    kernel(queue, (groups * LANES,), (LANES,), input_buffer, output_buffer, np.uint32(count)).wait()
    cl.enqueue_copy(queue, dest, output_buffer).wait()
    return dest.tolist()


@lru_cache(maxsize=1)
def _wgsl_context():
    try:
        import wgpu
    except ImportError as exc:
        raise MissingReference("wgpu") from exc

    adapter = wgpu.gpu.request_adapter_sync(power_preference="low-power")
    return wgpu, adapter, adapter.request_device_sync()


def _wgsl(source, amounts, initial, count, groups):
    # Keep one native device for the process. Every dispatch builds fresh
    # executable code and buffers, including when testing a changed kernel.
    wgpu, _, device = _wgsl_context()
    module = device.create_shader_module(code=source)
    pipeline = device.create_compute_pipeline(layout="auto", compute={"module": module, "entry_point": "main"})
    usage = wgpu.BufferUsage
    input_data = struct.pack(f"<{len(amounts)}i", *amounts)
    output_data = struct.pack(f"<{len(initial)}I", *initial)
    bindings = (
        (input_data, usage.STORAGE),
        (output_data, usage.STORAGE | usage.COPY_SRC),
        (struct.pack("<I", count), usage.UNIFORM),
    )
    buffers = []
    try:
        for data, flags in bindings:
            buffers.append(device.create_buffer_with_data(data=data, usage=flags))
        bind_group = device.create_bind_group(
            layout=pipeline.get_bind_group_layout(0),
            entries=[{"binding": i, "resource": {"buffer": buffer, "size": len(bindings[i][0])}}
                     for i, buffer in enumerate(buffers)],
        )
        encoder = device.create_command_encoder()
        compute = encoder.begin_compute_pass()
        compute.set_pipeline(pipeline)
        compute.set_bind_group(0, bind_group)
        compute.dispatch_workgroups(groups)
        compute.end()
        device.queue.submit([encoder.finish()])
        return list(struct.unpack(f"<{len(initial)}I", device.queue.read_buffer(buffers[1])))
    finally:
        for buffer in buffers:
            buffer.destroy()


def run(target, source, inputs):
    """Check uint32 results in order and protect both ends of the written range."""
    guard_input(source, 4096, "GPU predicate source")
    count = len(inputs)
    if count > 4096 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 4096 nonnegative int32 amounts")
    if target not in TARGETS:
        raise ValueError(f"unknown GPU predicate target: {target}")
    # Every launched invocation has initialized backing storage. An extra
    # workgroup ensures the guard is exercised even at an exact group boundary.
    groups = 1 + (count + LANES - 1) // LANES
    capacity = groups * LANES
    amounts = list(inputs) + [MAX_AMOUNT] * (capacity - count)
    initial = [SENTINEL] * (capacity + 2)
    execute = _opencl if target == "opencl" else _wgsl
    output = execute(source, amounts, initial, count, groups)
    if len(output) != len(initial) or output[0] != SENTINEL or output[count + 1:] != initial[count + 1:]:
        raise ReferenceError(f"{target}: kernel changed a guard element")
    result = output[1:count + 1]
    if any(type(value) is not int or value not in (0, 1) for value in result):
        raise ReferenceError(f"{target}: expected one canonical uint32 boolean per amount")
    return [value == 1 for value in result]


def controls(targets=TARGETS):
    """Probe multiple groups, boundary amounts, and detected kernel faults."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.predicate_gpu import emit

    plan = lower(read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    amounts = [0, 8, 9, 10, MAX_AMOUNT, 7, 6, 9, 11, 9, 8, 0, MAX_AMOUNT, 9, 10, 9, 9, 3, 10]
    expected = [False, False, False, True, True, False, False, False, True, False,
                False, False, True, False, True, False, False, False, True]
    inclusive = [False, False, True, True, True, False, False, True, True, True,
                 False, False, True, True, True, True, True, False, True]
    if [plan.execute(amount) for amount in amounts] != expected:
        raise ValueError("Bled lost the strict comparison or third threshold")

    for target in targets:
        source = emit(plan, target)
        if run(target, source, amounts) != expected or run(target, source, []) != []:
            raise ValueError(f"{target}: incorrect ordered results")
        for changed in (source.replace(" > ", " >= "), source.replace(" > 9", " > 8")):
            if run(target, changed, amounts) != inclusive:
                raise ValueError(f"{target}: comparator fault escaped detection")
        wrong_word = (source.replace("? 1u : 0u", "? 2u : 0u") if target == "opencl"
                      else source.replace("select(0u, 1u,", "select(0u, 2u,"))
        faults = (wrong_word, source.replace("i < count", "i <= count"), source.replace("i + 1u", "i"))
        for changed in faults:
            try:
                run(target, changed, amounts)
            except ReferenceError:
                continue
            raise ValueError(f"{target}: invalid word or guard mutation escaped detection")


def main():
    import argparse
    import json

    from layer1 import cases
    from layer3_patterns import measure

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", required=True, choices=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    selected = ["predicate-" + target for target in dict.fromkeys(args.targets)]
    rows = [row for row in cases() if row["id"] == "python"]
    records = measure(selected, rows=rows)
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} GPU target program pairs matched")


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
