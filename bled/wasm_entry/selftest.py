"""Self test: translate bundled modules, verify the units, and run them three ways (reference VM, machine code, standalone executable).

Needs no compiler and no external runtime. Machine code runs in a child process.
Where machine code or the executable format is not available, the item is reported as NOTRUN with the reason.
"""
import os
import subprocess
import sys
import tempfile

from . import _base as B
from . import core
from ._selftest_data import CASES, WASM

EXIT_VALUE = 55


def _uleb(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        out.append(x | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _vec(items):
    return _uleb(len(items)) + b"".join(items)


def exit_module():
    """A module whose start routine adds 1..10 in a loop and ends the run with that value as the code."""
    def nm(s):
        return _uleb(len(s)) + s.encode("ascii")
    body = bytes.fromhex("01027F 410A 2100 0240 0340 2000 45 0D01 2001 2000 6A 2101 2000 4101 6B 2200 1A 0C00 0B 0B 2001 1000 0B")
    secs = [(1, _vec([b"\x60\x01\x7F\x00", b"\x60\x00\x00"])), (2, _vec([nm("wasi_snapshot_preview1") + nm("proc_exit") + b"\x00\x00"])), (3, _vec([b"\x01"])),
            (5, b"\x01\x00\x01"), (7, _vec([nm("_start") + b"\x00\x01"])), (10, _vec([_uleb(len(body)) + body]))]
    return b"\0asm\1\0\0\0" + b"".join(bytes([sid]) + _uleb(len(pl)) + pl for sid, pl in secs)


def _have_image():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.exists(os.path.join(here, "image.py")) and os.path.exists(os.path.join(here, "_ports_data.py"))


def native_part():
    """Runs in a child process: the bundled cases and the exit module on machine code. Returns (passed, failed)."""
    from . import native
    ok = bad = 0
    unit = core.unpack(core.pack(core.lower(WASM)))
    core.verify(unit)
    nat = native.Native(unit)
    for name, args, want in CASES:
        got = nat.call(nat.export(name), list(args))
        if got == want:
            ok += 1
        else:
            bad += 1
            print("FAIL native %s%r: got %r, want %r" % (name, tuple(args), got, want))
    u2 = core.lower(exit_module())
    core.verify(u2)
    n2 = native.Native(u2)
    got = n2.call(n2.export("_start"), [])
    if got == "stop %d" % (0x10000 + EXIT_VALUE):
        ok += 1
    else:
        bad += 1
        print("FAIL native exit module: got %r" % (got,))
    return ok, bad


def run():
    """Return (passed, failed, messages)."""
    ok, bad, msgs = 0, 0, []

    def check(cond, text):
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            msgs.append("FAIL " + text)
    unit = core.lower(WASM)
    blob = core.pack(unit)
    back = core.unpack(blob)
    check(core.pack(back) == blob, "unit file round trip")
    stats = core.verify(back)
    check(stats["procs"] == len(back.procs), "verify accepts the unit")
    for name, args, want in CASES:
        vm = core.VM(back)
        try:
            got = vm.call(vm.entry(name), list(args))
        except B.XStop as e:
            got = "stop %d" % e.code
        check(got == want, "%s%r: got %r, want %r" % (name, tuple(args), got, want))
    try:
        core.lower(WASM + bytes([0x20, 0x01, 0x00]))
        check(False, "unknown section is rejected")
    except core.Reject as e:
        check(e.code == "section.unknown", "unknown section is rejected")
    flipped = bytearray(blob)
    flipped[len(blob) // 2] ^= 1
    try:
        core.unpack(bytes(flipped))
        check(False, "damaged unit file is rejected")
    except core.Reject as e:
        check(e.code == "unit.hash", "damaged unit file is rejected")
    code = bytearray(back.code)
    pcs = sorted(B.predecode(back.code).items())
    site = [pc for pc, v in pcs if v[0] == B.CODE["ADD"]][0]
    code[site] = B.CODE["X_F32_ADD"]
    try:
        core.verify(back.clone(code=bytes(code)))
        check(False, "integer and float confusion is rejected")
    except core.Reject as e:
        check(e.code == "verify.type", "integer and float confusion is rejected")
    # three ways: reference VM, machine code (child process), standalone executable (child process)
    u2 = core.lower(exit_module())
    core.verify(u2)
    vm = core.VM(u2)
    try:
        vm.call(vm.entry("_start"), [])
        ref = None
    except core.Exit as e:
        ref = e.code
    check(ref == EXIT_VALUE, "reference VM ends the exit module with %d (got %r)" % (EXIT_VALUE, ref))
    from . import native
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not native.supported():
        msgs.append("NOTRUN machine code: this system is not x86-64 Windows or Linux")
    else:
        p = subprocess.run([sys.executable, "-B", "-m", "wasm_entry", "_nativetest"], cwd=root, capture_output=True, timeout=120)
        text = p.stdout.decode("utf-8", "replace").strip()
        last = text.splitlines()[-1] if text else ""
        check(p.returncode == 0 and last.startswith("native:") and last.endswith(" 0 failed"), "machine code in a child process: %s (exit %s)" % (last or p.stderr.decode("utf-8", "replace")[-200:], p.returncode))
    if not (os.name == "nt" and native.supported()):
        msgs.append("NOTRUN standalone executable: the image format written here is for x86-64 Windows")
    elif not _have_image():
        msgs.append("NOTRUN standalone executable: the image builder is not part of this copy")
    else:
        from . import image
        from ._ports_data import SHIM
        tmp = os.environ.get("WASM_ENTRY_TMP") or tempfile.mkdtemp()
        os.makedirs(tmp, exist_ok=True)
        exe = os.path.join(tmp, "selftest_exit.exe")
        fs, _info = image.fs_image([], ["selftest"])
        image.build(u2, image.shim_unit(SHIM, fs), exe)
        p = subprocess.run([exe], capture_output=True, timeout=60)
        check(p.returncode == EXIT_VALUE, "standalone executable ends with %d (got %r)" % (EXIT_VALUE, p.returncode))
    return ok, bad, msgs
