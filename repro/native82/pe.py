"""Compile the verified procedure with the repository's actual BLX4 x64 PE backend."""
from functools import lru_cache
from pathlib import Path
import struct

from bled.wasm_entry import core, image
from bled.wasm_entry._ports_data import SHIM
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from .bridge import MASK, aot_body, encode_input, decode_output


@lru_cache(maxsize=1)
def ports():
    return image.shim_unit(SHIM, image.fs_image([], ["probe"])[0])


def build(binary, width, outputs, exe):
    from wasmtime import wat2wasm  # text assembly only; never executes this module
    procedure = aot_body(binary, width, outputs)
    driver = Path(__file__).with_name("driver.wat").read_text(encoding="utf-8")
    # Non-overlapping input, output and ASCII response regions in four Wasm pages.
    limit = min(4096, (75000-4096)//(width*4), (180000-75000)//(outputs*4),
                (4*65536-180000-17)//(outputs*8))
    wat = (driver.replace(";;@procedure",procedure).replace("@IN@",str(width*4))
           .replace("@OUT@",str(outputs*4)).replace("@WORDS@",str(outputs)).replace("@LIMIT@",str(limit)))
    unit = core.lower(bytes(wat2wasm(wat)))
    serialized = core.pack(unit)
    unit = core.unpack(serialized)
    core.verify(unit)
    info = image.build(unit, ports(), str(exe), stack_cells=8192)
    if info["ports_not_implemented"]:
        raise ValueError("unimplemented native ports")
    raw = exe.read_bytes()
    off = struct.unpack_from("<I", raw, 0x3c)[0]
    if raw[:2] != b"MZ" or raw[off:off+6] != b"PE\0\0\x64\x86":
        raise ValueError("not an x86-64 Windows PE")
    return serialized


def payload(kind, inputs, width, mode=0, repeat=1):
    words = [len(inputs), mode, repeat]
    for v in inputs:
        row = encode_input(kind,v)
        if len(row) != width:
            raise ValueError("input width mismatch")
        words.extend(x & MASK for x in row)
    return struct.pack(f"<{len(words)}I", *words)


def launch(exe, request):
    if under_pressure():
        raise RuntimeError("memory pressure flag")
    guard_input(request, 128*1024, "native82 input")
    r = run_capped([str(exe)], 1, 30, cwd=str(exe.parent), stdin_bytes=request)
    if r.returncode or r.timed_out:
        raise RuntimeError(f"PE exited {r.returncode}, timed out={r.timed_out}, stderr={r.stderr[:150]!r}")
    lines = r.stdout.splitlines()
    if not lines:
        raise ValueError("PE returned no observations")
    return [[int(line[i:i+8],16) for i in range(0,len(line),8)] for line in lines]


def unpack_values(kind, words, count, width):
    if len(words) != count*width:
        raise ValueError("PE output width mismatch")
    return [decode_output(kind,words[i:i+width]) for i in range(0,len(words),width)]
