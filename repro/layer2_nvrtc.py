"""Compile the unmodified CUDA kernel with NVIDIA NVRTC and launch it on a local device."""
from importlib.metadata import distribution, version
import os


def runtime():
    # A Windows wheel keeps NVIDIA's DLLs outside the process DLL search path.
    if os.name == "nt":
        dlls = distribution("nvidia-cuda-nvrtc-cu12").locate_file("nvidia/cuda_nvrtc/bin")
        import ctypes
        handle = os.add_dll_directory(str(dlls))
        # NVRTC dynamically loads its matching builtins by basename.
        builtins = next(dlls.glob("nvrtc-builtins*.dll"))
        handle = (handle, ctypes.WinDLL(str(builtins)))
    else:
        handle = None
    import cupy

    return cupy, handle


def engine_version():
    cp, handle = runtime()
    device = cp.cuda.runtime.getDeviceProperties(0)
    major, minor = cp.cuda.nvrtc.getVersion()
    return (f"NVIDIA NVRTC {major}.{minor} / {device['name'].decode()} / "
            f"CUDA driver API {cp.cuda.runtime.driverGetVersion()} / CuPy {version('cupy-cuda12x')}")


def execute(source, data, *, single_block=True):
    cp, handle = runtime()
    nvrtc = cp.cuda.nvrtc
    program = nvrtc.createProgram(source, "scale.cu", (), ())
    try:
        nvrtc.addNameExpression(program, "scale")
        nvrtc.compileProgram(program, ("--gpu-architecture=compute_" + cp.cuda.Device().compute_capability,))
        entry = nvrtc.getLoweredName(program, "scale")
        module = cp.cuda.function.Module()
        module.load(nvrtc.getPTX(program))
    finally:
        nvrtc.destroyProgram(program)
    kernel = module.get_function(entry)
    result = []
    for row in data:
        if single_block and row["groups"] != 1:
            raise ValueError("the threadIdx.x fixture requires a single block")
        buffer = cp.asarray(row["buffer"], dtype=cp.int32)
        kernel((row["groups"],), (row["lanes"],), (buffer,))
        result.append(buffer.get().tolist())
    return result
