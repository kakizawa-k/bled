"""Command line: selftest | translate <module> -o <unit> | verify <unit> | run <unit> [--native] | build-exe <unit> -o <exe>."""
import argparse
import sys

from . import _base as B
from . import core, selftest


def _run(a):
    with open(a.unit, "rb") as f:
        unit = core.unpack(f.read())
    core.verify(unit)
    data = b"" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.buffer.read()
    if a.native:
        from . import native
        if not native.supported():
            print("NOTRUN: machine code is not available on this system (x86-64 Windows or Linux only)")
            return 3
        nat = native.Native(unit, stdin=data)
        r = nat.call(nat.export(a.entry), [])
        out = bytes(nat.ports.files[1])
        code = 0 if not isinstance(r, str) else int(r.split()[1])
        code = code - 0x10000 if code >= 0x10000 else code
    else:
        vm = core.VM(unit, stdin=data)
        code = 0
        try:
            vm.call(vm.entry(a.entry), [])
        except core.Exit as e:
            code = e.code
        except B.XStop as e:
            code = e.code
        out = bytes(vm.files[1])
    sys.stdout.buffer.write(out)
    sys.stdout.buffer.flush()
    return code


def _build(a):
    from . import image
    from ._ports_data import SHIM
    with open(a.unit, "rb") as f:
        unit = core.unpack(f.read())
    pre = []
    for d in a.dir or []:
        guest, host = d.split("=", 1)
        pre.append((guest, host))
    fs, fsi = image.fs_image(pre, [a.name] + list(a.arg or []))
    info = image.build(unit, image.shim_unit(SHIM, fs), a.output)
    print("built: %d bytes, %d files in the read-only image, ports in machine code %d, not implemented %d" % (info["exe_bytes"], fsi["files"], len(info["ports_machine"]), len(info["ports_not_implemented"])))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wasm_entry")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("selftest")
    sub.add_parser("_nativetest")
    tr = sub.add_parser("translate")
    tr.add_argument("module")
    tr.add_argument("-o", "--output", required=True)
    ve = sub.add_parser("verify")
    ve.add_argument("unit")
    for command, language in (("to-python", "Python"), ("to-javascript", "JavaScript ES modules")):
        writer = sub.add_parser(command, help=f"write {language} for supported u32 operations")
        writer.add_argument("unit")
        writer.add_argument("--entry", required=True)
        writer.add_argument("-o", "--output", required=True)
    ru = sub.add_parser("run")
    ru.add_argument("unit")
    ru.add_argument("--native", action="store_true")
    ru.add_argument("--entry", default="_start")
    be = sub.add_parser("build-exe")
    be.add_argument("unit")
    be.add_argument("-o", "--output", required=True)
    be.add_argument("--dir", action="append", help="GUEST=HOST: a directory read at build time into the read-only image")
    be.add_argument("--arg", action="append")
    be.add_argument("--name", default="program")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "selftest":
            ok, bad, msgs = selftest.run()
            for m in msgs:
                print(m)
            print("selftest: %d passed, %d failed" % (ok, bad))
            return 1 if bad else 0
        if a.cmd == "_nativetest":
            ok, bad = selftest.native_part()
            print("native: %d passed, %d failed" % (ok, bad))
            return 1 if bad else 0
        if a.cmd == "translate":
            with open(a.module, "rb") as f:
                unit = core.lower(f.read())
            core.verify(unit)
            with open(a.output, "wb") as f:
                f.write(core.pack(unit))
            print("translated: %d procedures, %d code bytes" % (len(unit.procs), len(unit.code)))
            return 0
        if a.cmd == "verify":
            with open(a.unit, "rb") as f:
                st = core.verify(core.unpack(f.read()))
            print("verified: %d procedures, %d instructions" % (st["procs"], st["instr"]))
            return 0
        if a.cmd == "run":
            return _run(a)
        if a.cmd in ("to-python", "to-javascript"):
            from pathlib import Path
            from bled.decompile.to_python import to_python
            from .to_flow import selection_flow
            from .to_javascript import to_javascript
            unit = core.unpack(Path(a.unit).read_bytes())
            flow = selection_flow(unit, a.entry)
            source = to_python(flow)[0] if a.cmd == "to-python" else to_javascript(flow)
            Path(a.output).write_text(source, encoding="utf-8")
            return 0
        if a.cmd == "build-exe":
            return _build(a)
    except core.Reject as e:
        print("rejected: %s %s" % (e.code, e.detail))
        return 2
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
