"""Claim (generic entry, wasm -> unit -> machine code). Three parts; none needs a tool outside this repository:
  (i)   broken modules: machine-damaged wasm modules given to the translator (`lower`) either translate (and then pack,
        unpack and verify) or are refused with the defined `Reject`; no other exception. Reference run: 10,000 modules, 0.
  (ii)  rewritten units: unit files whose header, type table, procedure table, indirect-call table, ports, globals and
        exports are rewritten one field at a time to edge values (hash re-made) are read, verified, and, when they pass,
        executed (machine code in a child process with a memory cap and an instruction budget; on systems without the
        machine-code backend, the reference VM). Anything other than a defined refusal or a defined stop counts.
        Reference run: 1,500 units, 0 (read/verify refuse 1,294, ran to a defined end 140, refused before running 66).
  (iii) per-instruction comparison: one test module is built here, by this script, with one function per accepted
        instruction kind (plus the constant-offset, compare-and-branch, control-flow, call and bulk-memory shapes) and a
        driver that reads its arguments from a table of edge values and writes each 8-byte result through the output
        port. Every set (function x argument combination; 294,908 sets over the 188 accepted instruction kinds) is run
        on the reference executor of the package and on the machine code in three forms (all templates on; the fused
        and register forms off; with the stack-balance check), and the result bytes, or the kind of stop, must be
        equal. A set that stops ends the run, which then restarts at the next set, so the stops are compared too.
        Control: the same machine code is run once more with its memory bound moved one page up (the address guard
        loosened); the comparison must report mismatches, otherwise it is not checking anything.
        With an external runtime (`--wasmtime PATH`, or `wasmtime` on PATH in the full run) the same module is also run
        there, restarted after each stop, and every form is compared with it as well.

What part (iii) shows WITHOUT an external runtime: the reference executor and the three machine-code forms of this
package agree on every set, including which sets stop and why, and the comparison detects a loosened address guard.
What it does NOT show without one: that this shared behaviour is the behaviour the WebAssembly specification asks
for. A misreading of the specification made the same way in the reference executor and in the templates would pass.
That second statement is what the run against an independent runtime adds (reference run: wasmtime, 0 mismatches,
0 differences in the payload of a not-a-number result).

Sources for (i) and (ii) are the modules bundled with the package for its self test (`bled.wasm_entry._selftest_data.WASM`,
a small C program, and `bled.wasm_entry._ports_data.SHIM`). The reference run of (ii) also used a larger C-library
unit that is not in this repository, so the counts per class differ; the claim is the 0.

  python repro/wasm_entry_ops.py [--tree DIR] [--seed 1] [--quick | --short] [--wasmtime PATH]
Expected: (i) other exceptions 0, (ii) not-a-defined-outcome 0, (iii) 294,908 sets per form, mismatches 0, control detected.
--quick (same as --short): 1,000 modules and 200 units; part (iii) keeps all sets (it takes well under a minute) and
uses an external runtime only when --wasmtime is given.
Machine code runs only on x86-64 (Windows; the backend also reports Linux as supported).
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402

VALS = (0, 1, 2, 0x7F, 0x80, 0xFF, 0x100, 0x101, 0x7FFF, 0xFFFF, 0x10000, 0x10001, 0x100000, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE, 0xFFFFFFFF)


def damage(rnd, src):
    b = bytearray(src)
    for _ in range(rnd.choice((1, 1, 1, 2, 3, 6))):
        k = rnd.randrange(9)
        p = rnd.randrange(len(b)) if b else 0
        if k == 0 and b:
            b[p] = rnd.randrange(256)
        elif k == 1 and b:
            b[p] ^= 1 << rnd.randrange(8)
        elif k == 2:
            del b[rnd.randrange(8, len(b) + 1) if len(b) > 8 else 0:]
        elif k == 3:
            b[p:p] = bytes(rnd.randrange(256) for _ in range(rnd.choice((1, 2, 5, 30))))
        elif k == 4 and b:
            del b[p:p + rnd.choice((1, 2, 5, 30))]
        elif k == 5 and b:
            b[p] = rnd.choice((0x00, 0x7F, 0x80, 0xFF, 0x0B, 0x02, 0x03, 0x04, 0x10, 0x11, 0xFC, 0x40))
        elif k == 6 and b:
            b[p:p + 1] = bytes([b[p] | 0x80, 0x80, 0x80, 0x80, rnd.choice((0x00, 0x0F, 0x7F))])
        elif k == 7 and len(b) > 16:
            q = rnd.randrange(len(b))
            b[p:p + 8], b[q:q + 8] = b[q:q + 8], b[p:p + 8]
        elif k == 8 and b:
            b[p:p + 4] = (rnd.choice((0, 1, 0x7FFFFFFF, 0xFFFFFFFF, 0x80000000, len(b)))).to_bytes(4, "little")
    return bytes(b)


def part_broken(core, srcs, count, seed):
    rnd = random.Random(seed)
    ok = rej = 0
    other = {}
    for i in range(count):
        w = damage(rnd, srcs[0] if i % 4 < 2 else srcs[1])
        try:
            core.verify(core.unpack(core.pack(core.lower(w))))
            ok += 1
        except core.Reject:
            rej += 1
        except Exception as e:  # noqa: BLE001  (this is what we count)
            other[type(e).__name__] = other.get(type(e).__name__, 0) + 1
    print("(i) broken modules %d: translated and verified %d, refused (Reject) %d, other exceptions %d %s" % (count, ok, rej, sum(other.values()), other))
    return count, sum(other.values())


def unit_mutants(blob, code_data_len, rnd, count):
    body = blob[:-32]
    pre = len(body) - code_data_len
    out = []
    for off in range(4, pre):
        for w in (1, 2, 4):
            if off + w > pre:
                continue
            old = int.from_bytes(body[off:off + w], "little")
            m = (1 << (8 * w)) - 1
            for v in sorted(set([x for x in VALS if x <= m] + [(old + 1) & m, (old - 1) & m, (old * 2 + 1) & m])):
                if v != old:
                    out.append((off, w, v))
    rnd.shuffle(out)
    res = []
    for off, w, v in out[:count]:
        b2 = bytearray(body)
        b2[off:off + w] = v.to_bytes(w, "little")
        res.append(bytes(b2) + hashlib.sha256(bytes(b2)).digest())
    return res


def child(job_path):
    """Runs in a child process: read, verify and run each unit file; record the outcome after every file."""
    job = json.load(open(job_path, encoding="utf-8"))
    from bled.wasm_entry import core, native

    use_native = native.supported()
    res = json.load(open(job["result"], encoding="utf-8")) if os.path.exists(job["result"]) else {}
    keep = []
    for name in job["names"]:
        if name in res:
            continue
        res[name] = "crash"  # stays if the process dies on this file
        json.dump(res, open(job["result"], "w", encoding="utf-8"))
        blob = open(os.path.join(job["dir"], name), "rb").read()
        try:
            u = core.unpack(blob)
            core.verify(u)
        except core.Reject as e:
            res[name] = "refused-read-or-verify " + e.code
            continue
        except Exception as e:  # noqa: BLE001
            res[name] = "EXCEPTION in read/verify " + type(e).__name__
            continue
        try:
            outs = []
            if use_native:
                nat = native.Native(u, stack_cells=1 << 14)
                keep.append(nat)
                for _ename, idx in list(u.exports)[:4]:
                    r = nat.call(u.procs[idx][0], [0] * len(u.types[u.procs[idx][1]][0]), fuel=2000000)
                    outs.append(r if isinstance(r, str) else "ok")
            else:
                from bled.wasm_entry import _base as B

                for ename, idx in list(u.exports)[:4]:
                    vm = core.VM(u)
                    try:
                        vm.call(vm.entry(ename), [0] * len(u.types[u.procs[idx][1]][0]))
                        outs.append("ok")
                    except B.XStop as e:
                        outs.append("stop %d" % e.code)
                    except core.Exit as e:
                        outs.append("exit %d" % e.code)
            res[name] = "ran " + ",".join(outs)
        except core.Reject as e:
            res[name] = "refused-before-run " + e.code
        except MemoryError:
            res[name] = "refused-before-run memory"
        except Exception as e:  # noqa: BLE001
            res[name] = "EXCEPTION in run " + type(e).__name__ + " " + str(e)[:60]
    json.dump(res, open(job["result"], "w", encoding="utf-8"))
    sys.stdout.flush()
    os._exit(0)


def part_units(a, core, native, srcs, count):
    from bled.measure import memcap

    rnd = random.Random(a.seed)
    work = tempfile.mkdtemp(prefix="bled_repro_units_")
    classes, bad = {}, []
    total = 0
    from bled.wasm_entry.selftest import exit_module

    # unit bases: the self-test module (all places) and the self-test exit module (the shim cannot be lowered alone)
    for tag, wasm, n in (("tiny", srcs[0], count * 2 // 3), ("exitmod", exit_module(), count - count * 2 // 3)):
        u0 = core.lower(wasm)
        blob = core.pack(u0)
        names = []
        for k, b2 in enumerate(unit_mutants(blob, len(u0.code) + len(u0.data), rnd, n)):
            nm = "%s_%05d.unit" % (tag, k)
            open(os.path.join(work, nm), "wb").write(b2)
            names.append(nm)
        rp = os.path.join(work, "result_%s.json" % tag)
        for _try in range(len(names) + 1):
            jp = os.path.join(work, "job_%s.json" % tag)
            json.dump(dict(dir=work, names=names, result=rp), open(jp, "w", encoding="utf-8"))
            cmd = [sys.executable, "-X", "utf8", "-B", os.path.abspath(__file__), "--tree", a.tree, "--child", jp]
            r = memcap.run_capped(cmd, 4.0, 600)
            if r.returncode == 0:
                break
        res = json.load(open(rp, encoding="utf-8"))
        for nm in names:
            out = res.get(nm, "missing")
            total += 1
            if out.startswith("refused-read-or-verify"):
                cls = "read or verify refuses"
            elif out.startswith("ran ") and "EXCEPTION" not in out:
                cls = "ran to a defined end"
            elif out.startswith("refused-before-run"):
                cls = "refused before running"
            else:
                cls = "NOT A DEFINED OUTCOME"
                bad.append((nm, out))
            classes[cls] = classes.get(cls, 0) + 1
    for nm, out in bad[:6]:
        print("  not defined:", nm, out)
    print("(ii) rewritten units %d (%s): %s" % (total, "machine code" if native.supported() else "reference VM", classes))
    return total, len(bad)


# ---------------------------------------------------------------------------------------------------------------
# (iii) per-instruction comparison
import bisect  # noqa: E402
import shutil  # noqa: E402
import struct  # noqa: E402

M32 = 0xFFFFFFFF
VT = {"i32": 0x7F, "i64": 0x7E, "f32": 0x7D, "f64": 0x7C}
CMPN = {"eq", "ne", "lt", "gt", "le", "ge", "lt_s", "lt_u", "gt_s", "gt_u", "le_s", "le_u", "ge_s", "ge_u"}
UNN = {"clz", "ctz", "popcnt", "abs", "neg", "ceil", "floor", "trunc", "nearest", "sqrt", "extend8_s", "extend16_s", "extend32_s"}
BINN = {"add", "sub", "mul", "div_s", "div_u", "rem_s", "rem_u", "and", "or", "xor", "shl", "shr_s", "shr_u", "rotl", "rotr", "div", "min", "max", "copysign"}
OUT_A, IOV_A, NW_A, TAB_A, END = 6000, 6016, 6032, 8192, 65536
LOADOP = {"i32": b"\x28\x02", "i64": b"\x29\x03", "f32": b"\x2A\x02", "f64": b"\x2B\x03"}
STOREOP = {"i32": b"\x36\x02", "i64": b"\x37\x03", "f32": b"\x38\x02", "f64": b"\x39\x03"}
READBACK = {0x36: (0x28, 1), 0x37: (0x29, 0), 0x38: (0x28, 1), 0x39: (0x29, 0), 0x3A: (0x2D, 1), 0x3B: (0x2F, 1), 0x3C: (0x31, 0), 0x3D: (0x33, 0), 0x3E: (0x35, 0)}
WT_WORDS = ["integer divide by zero", "integer overflow", "invalid conversion to integer", "out of bounds memory access", "indirect call type mismatch", "uninitialized element",
            "undefined element", "out of bounds table access", "call stack exhausted", "unreachable"]
STOP_WORDS = {106: {"integer divide by zero"}, 112: {"integer overflow"}, 117: {"integer overflow"}, 116: {"invalid conversion to integer"}, 102: {"out of bounds memory access"},
              115: {"unreachable"}, 113: {"uninitialized element", "undefined element", "out of bounds table access"}, 114: {"indirect call type mismatch"}}
FORMS = [["all", {"@X": ""}], ["plain", {"@NOFUSE": "", "@NOREG": ""}], ["balance", {"@BALANCE": ""}]]
FORM_NAME = {"all": "machine code, all templates", "plain": "machine code, fused and register forms off", "balance": "machine code, with the stack-balance check"}
EXPECTED_SETS = 294908


def uleb(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        out.append(x | (0x80 if n else 0))
        if not n:
            return bytes(out)


def sleb(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if (n == 0 and not b & 0x40) or (n == -1 and b & 0x40):
            out.append(b)
            return bytes(out)
        out.append(b | 0x80)


def vec(items):
    return uleb(len(items)) + b"".join(items)


def int_edges(n):
    m = (1 << n) - 1
    h = 1 << (n - 1)
    s = {0, 1, 2, m, m - 1, h, h + 1, h - 1, h - 2, n - 1, n, n + 1, 0x5555555555555555 & m, 0xAAAAAAAAAAAAAAAA & m}
    for k in (7, 8, 15, 16, 31, 32, 53):
        if k < n - 1:
            s |= {(1 << k) - 1, 1 << k, (1 << k) + 1, m + 1 - (1 << k), m - (1 << k)}
    return sorted(s)


def float_edges(t, full):
    mant, ebits, pk = (52, 11, "<d") if t == "f64" else (23, 8, "<f")
    code = "<Q" if t == "f64" else "<I"

    def bits(x):
        return struct.unpack(code, struct.pack(pk, x))[0]
    emax = ((1 << ebits) - 1) << mant
    mags = [0, 1, (1 << mant) - 1, 1 << mant, bits(0.5), bits(1.0) - 1, bits(1.0), bits(1.0) + 1, bits(1.5), bits(2.5), emax - 1, emax]
    for p in (23, 24, 52, 53):
        mags += [bits(2.0 ** p) - 1, bits(2.0 ** p), bits(2.0 ** p) + 1]
    if full:
        for p in (31, 32, 63, 64):
            mags += [bits(2.0 ** p) - 1, bits(2.0 ** p), bits(2.0 ** p) + 1]
        mags += [bits(3.5), bits(0.75), bits(2.0 ** 31 + 0.5) if t == "f64" else bits(2.0 ** 15 + 0.5), bits(1e-10)]
    sign = 1 << (mant + ebits)
    q = 1 << (mant - 1)
    vals = sorted(set(mags)) + [v | sign for v in sorted(set(mags))]
    vals += [emax | q, emax | q | sign, emax | q | 0x1234, emax | 1, emax | 1 | sign, emax | (q >> 1) | 0x321]      # three quiet and three signalling not-a-number patterns
    return vals


def build_ops(core, B):
    """The test module: one function per instruction shape, a table of edge values, and the driver run(start)."""
    funcs, kinds, groups = [], {}, []

    def add(name, ps, rs, body, kind, *grps):
        funcs.append((name, tuple(ps), tuple(rs), body))
        kinds[name] = kind
        for mode, lists in grps:
            groups.append((name, mode, [list(x) for x in lists]))
    tu = {"i32": int_edges(32), "i64": int_edges(64), "f32": float_edges("f32", True), "f64": float_edges("f64", True)}
    tb = {"i32": tu["i32"], "i64": tu["i64"], "f32": float_edges("f32", False), "f64": float_edges("f64", False)}
    acc = core.accepted_ops()
    for op in sorted(acc):
        nm = B.NAMES.get(op)
        if nm is None or "." not in nm:
            continue
        t, o = nm.split(".")
        ob = bytes([op]) if op < 0x100 else b"\xFC" + uleb(op & 0xFF)
        if 0x45 <= op <= 0xC4 or 0xFC00 <= op <= 0xFC07:
            if o == "eqz":
                ps, r = (t,), "i32"
            elif o in CMPN:
                ps, r = (t, t), "i32"
            elif o in UNN:
                ps, r = (t,), t
            elif o in BINN:
                ps, r = (t, t), t
            else:
                ps, r = ([s for s in ("i32", "i64", "f32", "f64") if s in o][0],), t
            body = b"\x00" + b"".join(b"\x20" + bytes([i]) for i in range(len(ps))) + ob + b"\x0B"
            add("op_%X" % op, ps, (r,), body, nm, ("prod", [(tu if len(ps) == 1 else tb)[p] for p in ps]))
            if o == "eqz" or o in CMPN:         # a comparison followed at once by a branch (br_if forward; if / else): the fused compare-and-branch template
                gets = b"".join(b"\x20" + bytes([i]) for i in range(len(ps)))
                lists = ("prod", [(tu if len(ps) == 1 else tb)[p] for p in ps])
                add("cb_%X" % op, ps, ("i32",), b"\x00\x02\x40" + gets + ob + b"\x0D\x00\x41\x0B\x0F\x0B\x41\x16\x0B", nm + " + br_if", lists)
                if t in ("i32", "i64"):
                    add("ci_%X" % op, ps, ("i32",), b"\x00" + gets + ob + b"\x04\x7F\x41\x21\x05\x41\x2C\x0B\x0B", nm + " + if / else", lists)
        elif 0x28 <= op <= 0x35:
            addrs = [0, 1, 1000, 1024, 2000, END - 24, END - 23, END - 20, END - 19, END - 18, END - 17, END - 16, END - 15, 70000, 0x7FFFFFF0, 0xFFFFFFEF, 0xFFFFFFF0, M32]
            add("op_%X" % op, ("i32",), (t,), b"\x00\x20\x00" + ob + b"\x00\x10\x0B", nm, ("zip", [addrs]))
            # constant offsets at the edges where the address form changes
            for off in (0, 30, 40, 55, 56, 63, 64, 100, 127, 128, 4000, 65535, 0x7FFFFF00, 0x7FFFFFB0, 0x7FFFFFB7, 0x7FFFFFB8, 0x7FFFFFBF, 0x7FFFFFC0, 0x7FFFFFF0, 0x7FFFFFFF, 0x80000000, 0xFFFFF000, 0xFFFFFFBE, 0xFFFFFFBF, 0xFFFFFFC0, 0xFFFFFFF0, M32):
                if off >= 0x7FFFFF00:       # every address is outside (stops only): fewer of them
                    ad = sorted(set(x & M32 for x in (0, 1, -off, -off - 1)))
                else:
                    ad = sorted(set(x & M32 for x in (0, 1, 1000, END - off - 9, END - off - 8, END - off - 7, END - off - 5, END - off - 4, END - off - 3, END - off - 2, END - off - 1, END - off, M32, -off - 1)))
                add("ld_%X_%X" % (op, off), ("i32",), (t,), b"\x00\x20\x00" + ob + b"\x00" + uleb(off) + b"\x0B", nm, ("zip", [ad]))
        elif 0x36 <= op <= 0x3E:
            rb, ext = READBACK[op]
            body = b"\x00\x20\x00\x20\x01" + ob + b"\x00\x08\x20\x00" + bytes([rb]) + b"\x00\x08" + (b"\xAD" if ext else b"") + b"\x0B"
            oob = [END - 15, END - 13, END - 11, END - 10, END - 9, END - 8, 70000, 0xFFFFFFF7, 0xFFFFFFF8, M32]
            add("op_%X" % op, ("i32", t), ("i64",), body, nm, ("prod", [[0, 3, 4000, END - 16], tu[t]]), ("zip", [oob, [tu[t][-1 - (i % 5)] for i in range(len(oob))]]))
            for off in (8, 48, 55, 56, 63, 64, 120, 127, 128, 1000):      # zero both neighbours (8 bytes before and after), store, read all three back: a store wider than its type shows
                z = b"".join(b"\x20\x00\x42\x00\x37\x00" + uleb(o_) for o_ in (off - 8, off, off + 8))
                rd = b"\x20\x00\x29\x00" + uleb(off) + b"\x20\x00\x29\x00" + uleb(off - 8) + b"\x42\x03\x7E\x7C" + b"\x20\x00\x29\x00" + uleb(off + 8) + b"\x42\x05\x7E\x7C"
                add("st_%X_%X" % (op, off), ("i32", t), ("i64",), b"\x00" + z + b"\x20\x00\x20\x01" + ob + b"\x00" + uleb(off) + rd + b"\x0B", nm + " (neighbours read back)",
                    ("prod", [[END - 8192, END - 8185, END - 5536], tu[t]]))
            for off in (0x7FFFFF00, 0x7FFFFFB0, 0x7FFFFFB7, 0x7FFFFFB8, 0x7FFFFFBF, 0x7FFFFFC0, 0x7FFFFFFF, 0x80000000, 0xFFFFF000, 0xFFFFFFBE, 0xFFFFFFBF, 0xFFFFFFC0, 0xFFFFFFF0, M32):      # large offsets (outside, or wrapping): stops only
                add("so_%X_%X" % (op, off), ("i32", t), (), b"\x00\x20\x00\x20\x01" + ob + b"\x00" + uleb(off) + b"\x0B", nm, ("zip", [[0, (-off - 1) & M32], [tu[t][3]] * 2]))
    add("c_i32", (), ("i32",), b"\x00\x41" + sleb(-123456) + b"\x0B", "i32.const", ("zip", []))
    add("c_i64", (), ("i64",), b"\x00\x42" + sleb(-0x123456789ABCDE) + b"\x0B", "i64.const", ("zip", []))
    add("c_f32", (), ("f32",), b"\x00\x43" + struct.pack("<f", 1.25) + b"\x0B", "f32.const", ("zip", []))
    add("c_f64", (), ("f64",), b"\x00\x44" + struct.pack("<d", -2.5e-300) + b"\x0B", "f64.const", ("zip", []))
    add("inc", ("i32",), ("i32",), b"\x00\x20\x00\x41\x01\x6A\x0B", "local.get", ("zip", [tu["i32"]]))
    add("id64", ("i64",), ("i64",), b"\x00\x20\x00\x0B", "end", ("zip", [tu["i64"]]))
    k = len(funcs) + 1
    add("rec", ("i32",), ("i32",), b"\x00\x20\x00\x45\x04\x7F\x41\x00\x05\x20\x00\x41\x01\x6B\x10" + uleb(k) + b"\x41\x01\x6A\x0B\x0B", "call / if / else", ("zip", [[0, 1, 5, 1000]]))
    k = len(funcs) + 1
    add("recsum", ("i32",), ("i32",), b"\x00\x20\x00\x45\x04\x7F\x41\x00\x05\x20\x00\x20\x00\x41\x01\x6B\x10" + uleb(k) + b"\x6A\x0B\x0B", "call (a value kept on the stack)", ("zip", [[0, 1, 10, 1000]]))
    conds = [0, 1, 2, 0x80000000, M32, 0x100, 0x10000]
    sel_in = [[1] * len(conds) + [M32], [2] * len(conds) + [0], conds + [7]]
    add("sel", ("i32", "i32", "i32"), ("i32",), b"\x00\x20\x00\x20\x01\x20\x02\x1B\x0B", "select", ("zip", sel_in))
    add("tsel", ("i32", "i32", "i32"), ("i32",), b"\x00\x20\x00\x20\x01\x20\x02\x1C\x01\x7F\x0B", "select (typed)", ("zip", sel_in))
    add("sel64", ("i64", "i64", "i32"), ("i64",), b"\x00\x20\x00\x20\x01\x20\x02\x1B\x0B", "select (i64)", ("zip", [[M32 << 32 | 5] * len(conds), [1 << 63] * len(conds), conds]))
    add("self64", ("f64", "f64", "i32"), ("f64",), b"\x00\x20\x00\x20\x01\x20\x02\x1B\x0B", "select (f64)", ("zip", [[tu["f64"][-1]] * len(conds), [tu["f64"][-3]] * len(conds), conds]))
    add("loopsum", ("i32",), ("i32",), bytes.fromhex("01017F 0240 0340 2000 45 0D01 2001 2000 6A 2101 2000 4101 6B 2200 1A 0C00 0B 0B 2001 0B"),
        "block / loop / br / br_if / local.set / local.tee / drop", ("zip", [[0, 1, 2, 10, 1000]]))
    add("eqzback", ("i32",), ("i32",), bytes.fromhex("00 0340 2000 4101 6B 2200 45 45 0D00 0B 2000 4107 6A 0B"), "i32.eqz + br_if (backward)", ("zip", [[1, 2, 3, 10, 1000]]))
    add("brt", ("i32",), ("i32",), bytes.fromhex("00 0240 0240 0240 2000 0E 02 00 01 02 0B 410A 0F 0B 4114 0F 0B 411E 0B"), "br_table / return", ("zip", [[0, 1, 2, 3, 9, 0x7FFFFFFF, 0x80000000, M32]]))
    fc = [[100, 0xAB, 10], [200, 1, 0], [END - 6, 7, 6], [END - 6, 7, 7], [300, 0x5A, 50], [0xFFFFFFF0, 1, 4], [END, 1, 0], [END + 1, 1, 0], [400, 0x1FF, 9], [END - 20, 3, 8], [500, 9, M32]]
    add("fillcopy", ("i32", "i32", "i32"), ("i32",), bytes.fromhex("00 2000 2001 2002 FC0B00 2000 4103 6A 2000 2002 FC0A0000 2000 280004 0B"), "memory.fill / memory.copy (forward)",
        ("zip", [list(x) for x in zip(*fc)]))
    cb = [[1024, 0, 20], [1100, 0, 0], [1200, 0, 1], [END - 3, 0, 0], [END - 2, 0, 0], [1300, 0, M32]]
    add("copyback", ("i32", "i32", "i32"), ("i32",), bytes.fromhex("00 2000 2000 4103 6A 2002 FC0A0000 2000 280000 0B"), "memory.copy (backward)", ("zip", [list(x) for x in zip(*cb)]))
    add("glob", ("i32",), ("i32",), bytes.fromhex("00 2300 2000 6A 2400 2300 0B"), "global.get / global.set", ("zip", [[1, 5, M32, 0x80000000]]))
    add("unr", (), ("i32",), b"\x00\x00\x0B", "unreachable", ("zip", []))
    add("nopdrop", ("i32",), ("i32",), bytes.fromhex("00 01 2000 4105 1A 0B"), "nop", ("zip", [[9]]))
    types = []
    for _n, ps, rs, _b in funcs:
        if (ps, rs) not in types:
            types.append((ps, rs))
    t_i32 = types.index((("i32",), ("i32",)))
    add("calli", ("i32", "i32"), ("i32",), b"\x00\x20\x01\x20\x00\x11" + uleb(t_i32) + b"\x00\x0B", "call_indirect", ("zip", [[0, 1, 2, 3, 5, 0x80000000, M32], [7] * 7]))
    # must stay last (no stopping set follows it); the module declares a maximum of 300 pages: 1 -> 2 -> 4 -> 204 -> 300 (exactly) -> no further
    add("mem", ("i32",), ("i32",), bytes.fromhex("00 2000 4000 1A 3F00 0B"), "memory.grow / memory.size", ("zip", [[0, 1, 2, 200, 0, 96, 0, 1, 65536, M32, 0]]))
    for want in ((("i32", "i32"), ("i32",)), (("i32", "i32", "i32", "i32"), ("i32",)), (("i32",), ())):
        if want not in types:
            types.append(want)
    names = [f[0] for f in funcs]
    sig = dict((f[0], (f[1], f[2])) for f in funcs)
    tabs, blob = {}, bytearray()

    def tab(vals):
        key = tuple(vals)
        if key not in tabs:
            tabs[key] = TAB_A + len(blob)
            blob.extend(b"".join(struct.pack("<Q", v) for v in vals))
        return tabs[key]

    def i32c(v):
        return b"\x41" + sleb(v)
    code, base, plan = b"", 0, []
    for name, mode, lists in groups:
        ps, rs = sig[name]
        n1 = len(lists[1]) if (mode == "prod" and len(ps) == 2) else 1
        n = (len(lists[0]) * n1 if mode == "prod" else len(lists[0])) if ps else 1
        c = b"\x20\x00" + i32c(base) + b"\x20\x00" + i32c(base) + b"\x4B\x1B\x21\x01\x02\x40\x03\x40"
        c += b"\x20\x01" + i32c(base + n) + b"\x4F\x0D\x01"
        c += b"\x41\x00\x42\x00\x37\x03" + uleb(OUT_A) + (b"\x41\x00" if rs else b"")
        for j, p in enumerate(ps):
            c += b"\x20\x01" + i32c(base) + b"\x6B"
            if mode == "prod" and len(ps) == 2:
                c += i32c(n1) + (b"\x6E" if j == 0 else b"\x70")
            c += b"\x41\x03\x74" + LOADOP[p] + uleb(tab(lists[j]))
        c += b"\x10" + uleb(names.index(name) + 1) + (STOREOP[rs[0]] + uleb(OUT_A) if rs else b"")
        c += b"\x41\x01" + i32c(IOV_A) + b"\x41\x01" + i32c(NW_A) + b"\x10\x00\x1A"
        c += b"\x20\x01\x41\x01\x6A\x21\x01\x0C\x00\x0B\x0B"
        code += c
        plan.append((base, n, name, mode, lists, n1))
        base += n
    assert TAB_A + len(blob) < END - 8192 - 64, len(blob)
    drv = b"\x01\x01\x7F" + code + b"\x0B"
    bodies = [f[3] for f in funcs] + [drv]
    tix = [types.index((f[1], f[2])) for f in funcs] + [types.index((("i32",), ()))]
    imp = vec([uleb(22) + b"wasi_snapshot_preview1" + uleb(8) + b"fd_write" + b"\x00" + uleb(types.index((("i32", "i32", "i32", "i32"), ("i32",))))])
    exps = [uleb(len(nm)) + nm.encode() + b"\x00" + uleb(i + 1) for i, nm in enumerate(names)] + [b"\x03run\x00" + uleb(len(names) + 1), b"\x06memory\x02\x00"]

    def seg(addr, data):
        return b"\x00\x41" + sleb(addr) + b"\x0B" + uleb(len(data)) + bytes(data)
    secs = [(1, vec([b"\x60" + vec([bytes([VT[p]]) for p in ps]) + vec([bytes([VT[r]]) for r in rs]) for ps, rs in types])), (2, imp),
            (3, vec([uleb(i) for i in tix])), (4, b"\x01\x70\x00\x03"), (5, b"\x01\x01\x01" + uleb(300)), (6, b"\x01\x7F\x01\x41\x2A\x0B"), (7, vec(exps)),
            (9, b"\x01\x00\x41\x00\x0B" + vec([uleb(names.index("inc") + 1), uleb(names.index("id64") + 1)])),
            (10, vec([uleb(len(b_)) + b_ for b_ in bodies])),
            (11, vec([seg(1024, bytes((i * 37 + 11) & 0xFF for i in range(2048))), seg(IOV_A, struct.pack("<II", OUT_A, 8)), seg(TAB_A, blob)]))]
    wasm = b"\0asm\1\0\0\0" + b"".join(bytes([sid]) + uleb(len(pl)) + pl for sid, pl in secs)
    return wasm, plan, kinds, sig, base, len(funcs)


def case_of(plan, bases, c):
    base, n, name, mode, lists, n1 = plan[bisect.bisect_right(bases, c) - 1]
    k = c - base
    if not lists:
        return name, []
    if mode == "prod" and len(lists) == 2:
        return name, [lists[0][k // n1], lists[1][k % n1]]
    return name, [x[k] for x in lists]


def ops_child(job_path):
    """Runs in a child process: the driver on machine code, once per form; a stop restarts the driver at the next set."""
    job = json.load(open(job_path, encoding="utf-8"))
    from bled.wasm_entry import core, native

    u = core.unpack(open(job["unit"], "rb").read())
    core.verify(u)
    total, out = job["total"], {}
    for tag, mut in job["forms"]:
        nat = native.Native(u, mutate=mut)
        if tag == "loose":          # control: the bound the address guard compares with, moved one page up
            nat.ctx[0] += 65536
        pc, res, start = nat.export("run"), [], 0
        f1 = nat.ports.files[1]
        while start < total:
            before = len(f1)
            r = nat.call(pc, [start])
            ch = bytes(f1[before:])
            n = len(ch) // 8
            res.extend(ch[8 * i:8 * i + 8].hex() for i in range(n))
            start += n
            if isinstance(r, str):
                res.append(r)
                start += 1
            elif start < total:
                break
        out[tag] = res
        with open(job["result"], "w", encoding="utf-8") as f:
            json.dump(out, f)
    sys.stdout.flush()
    os._exit(0)


def run_external(exe, wp, total):
    """The same module on an external runtime: `<exe> run --invoke run <module> <start>`, restarted after each stop."""
    wt, start, runs = [], 0, 0
    while start < total:
        p = subprocess.run([exe, "run", "--invoke", "run", wp, str(start)], capture_output=True, timeout=600)
        runs += 1
        n = len(p.stdout) // 8
        wt += [p.stdout[8 * i:8 * i + 8] for i in range(n)]
        start += n
        if start < total:
            err = p.stderr.decode("latin-1")
            word = ([w for w in WT_WORDS if w in err] + ["?: " + err[-200:]])[0]
            if p.returncode == 0 or (n == 0 and word.startswith("?")):
                print("    the external runtime ended set %d without a stop: rc %s %r" % (start, p.returncode, err[-300:]))
                return None, runs
            wt.append(word)
            start += 1
    return wt, runs


def compare(base, res, total, plan, bases, sig, kinds, external):
    """base / res: per set, 8 result bytes or a stop (a word of the external runtime, or a stop code). Returns (compared, mismatches, payload-only, examples)."""
    bad = nanp = 0
    per = {}
    for c in range(min(total, len(res))):
        w, x = base[c], res[c]
        if isinstance(w, bytes) and isinstance(x, bytes):
            if w == x:
                continue
            name, args = case_of(plan, bases, c)
            rt = sig[name][1][0] if sig[name][1] else ""
            a, b = struct.unpack("<Q", w)[0], struct.unpack("<Q", x)[0]
            if external and ((rt == "f64" and all((v & 0x7FF8000000000000) == 0x7FF8000000000000 for v in (a, b))) or (rt == "f32" and all((v & 0x7FC00000) == 0x7FC00000 for v in (a, b)))):
                nanp += 1
                continue
        elif external and isinstance(w, str) and isinstance(x, int):
            if w in STOP_WORDS.get(x, ()):
                continue
        elif not external and isinstance(w, int) and isinstance(x, int) and w == x:
            continue
        name, args = case_of(plan, bases, c)
        bad += 1
        e = per.setdefault(kinds[name], [0, None])
        e[0] += 1
        if e[1] is None:
            e[1] = (["%X" % v for v in args], w.hex() if isinstance(w, bytes) else w, x.hex() if isinstance(x, bytes) else x)
    return min(total, len(res)), bad, nanp, per


def part_ops(a, core, native):
    from bled.measure import memcap
    from bled.wasm_entry import _base as B

    t0 = time.time()
    work = tempfile.mkdtemp(prefix="bled_repro_ops_")
    wasm, plan, kinds, sig, total, nfun = build_ops(core, B)
    wp, up = os.path.join(work, "ops.wasm"), os.path.join(work, "ops.unit")
    open(wp, "wb").write(wasm)
    acc = core.accepted_ops()
    used = {op for _l, body, _s in B.parse(wasm).codes[:nfun] for op, _i in body}
    u = core.lower(wasm)
    core.verify(u)
    open(up, "wb").write(core.pack(u))
    bases = [p[0] for p in plan]
    missing = sorted(B.NAMES.get(o, hex(o)) for o in acc - used)
    print("(iii) test module: %d bytes, sha256 %s; accepted instruction kinds %d, in the test functions %d (absent: %s); functions %d; sets %d" % (
        len(wasm), hashlib.sha256(wasm).hexdigest()[:16], len(acc), len(used & acc), missing, nfun, total))
    # reference executor
    vm = core.VM(u)
    pc, rv, start = vm.entry("run"), [], 0
    while start < total:
        before = len(vm.files[1])
        stop = None
        try:
            vm.call(pc, [start], fuel=5_000_000_000)
        except B.XStop as e:
            stop = e.code
        ch = bytes(vm.files[1][before:])
        n = len(ch) // 8
        rv += [ch[8 * i:8 * i + 8] for i in range(n)]
        start += n
        if stop is not None:
            rv.append(stop)
            start += 1
        elif start < total:
            break
    stops = sum(1 for x in rv if isinstance(x, int))
    print("    reference executor: %d sets (%d of them stop), %.0f s" % (len(rv), stops, time.time() - t0))
    ok = len(rv) == total and total == EXPECTED_SETS and not missing
    mism = 0
    forms_done = []
    control = "not-run"
    have_cmp = False
    nat = {}
    if native.supported():
        have_cmp = True
        for tag_set in (FORMS, [["loose", {"@X": ""}]]):          # the control runs in its own child: a loosened guard may also end the process
            rp = os.path.join(work, "native_%s.json" % tag_set[0][0])
            jp = os.path.join(work, "job_%s.json" % tag_set[0][0])
            json.dump(dict(unit=up, total=total, forms=tag_set, result=rp), open(jp, "w", encoding="utf-8"))
            r = memcap.run_capped([sys.executable, "-X", "utf8", "-B", os.path.abspath(__file__), "--tree", a.tree, "--ops-child", jp], 4.0, 900)
            got = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}
            for tag, _m in tag_set:
                nat[tag] = [int(x.split()[1]) if x.startswith("stop") else bytes.fromhex(x) for x in got.get(tag, [])]
            if r.returncode != 0 and tag_set is FORMS:
                print("    the machine-code child ended with code %s" % r.returncode)
        for tag, _m in FORMS:
            n, bad, _p, per = compare(rv, nat[tag], total, plan, bases, sig, kinds, False)
            forms_done.append(tag)
            mism += bad
            ok = ok and n == total and bad == 0
            print("    %s vs reference executor: compared %d / %d, mismatches %d" % (FORM_NAME[tag], n, total, bad))
            for kname, (cnt, e) in sorted(per.items(), key=lambda kv: -kv[1][0])[:10]:
                print("       %s: %d sets, e.g. (arguments, reference, this form) = %s" % (kname, cnt, e))
        n, bad, _p, _per = compare(rv, nat["loose"], total, plan, bases, sig, kinds, False)
        detected = bad > 0 or n < total
        control = "detected" if detected else "MISSED"
        ok = ok and detected
        print("    control (address guard loosened by one page) vs reference executor: compared %d / %d, mismatches %d -> %s" % (n, total, bad, control))
    else:
        print("    no machine-code backend on this system: nothing to compare the reference executor with (use --wasmtime)")
    ext = a.wasmtime or (None if a.quick else shutil.which("wasmtime"))
    external = "none"
    if ext:
        t1 = time.time()
        wt, runs = run_external(ext, wp, total)
        if wt is None:
            ok = False
            external = "failed"
        else:
            external = "wasmtime"
            print("    external runtime: started %d times (%d sets stop), %.0f s" % (runs, sum(1 for x in wt if isinstance(x, str)), time.time() - t1))
            for label, res in [("reference executor", rv)] + [(FORM_NAME[t], nat[t]) for t in forms_done]:
                n, bad, nanp, per = compare(wt, res, total, plan, bases, sig, kinds, True)
                mism += bad + nanp
                ok = ok and n == total and bad == 0 and nanp == 0
                print("    %s vs external runtime: compared %d / %d, mismatches %d, not-a-number payload only %d" % (label, n, total, bad, nanp))
                for kname, (cnt, e) in sorted(per.items(), key=lambda kv: -kv[1][0])[:10]:
                    print("       %s: %d sets, e.g. (arguments, external, this) = %s" % (kname, cnt, e))
            have_cmp = True
    ok = ok and have_cmp
    if external == "none":
        print("    no external runtime in this run: the forms of this package agree with each other; agreement with the specification is NOT shown here")
    shutil.rmtree(work, ignore_errors=True)
    return total, mism, ok, len(forms_done), external, control


def main():
    p = _common.parser(__doc__.splitlines()[0])
    p.add_argument("--short", action="store_true", help="same as --quick")
    p.add_argument("--wasmtime", default=None, help="path of an external wasm runtime to add to part (iii)")
    p.add_argument("--only", default="", help="comma-separated parts to run: i,ii,iii (default: all)")
    p.add_argument("--child", default=None)
    p.add_argument("--ops-child", default=None)
    a = p.parse_args()
    a.quick = a.quick or a.short
    if a.child or a.ops_child:
        sys.path.insert(0, os.path.abspath(a.tree))
        return child(a.child) if a.child else ops_child(a.ops_child)
    _common.load_bled(a.tree)
    from bled.wasm_entry import core, native
    from bled.wasm_entry._ports_data import SHIM
    from bled.wasm_entry._selftest_data import WASM

    only = set(x for x in a.only.split(",") if x) or {"i", "ii", "iii"}
    rc = 0
    srcs = [WASM, SHIM]
    if "i" in only:
        t0 = time.time()
        n1, bad1 = part_broken(core, srcs, 1000 if a.quick else 10000, a.seed)
        rc |= _common.result("wasm_broken_modules", n1, bad1, "0", bad1 == 0, t0, seed=a.seed, quick=str(a.quick).lower())
    if "ii" in only:
        t1 = time.time()
        n2, bad2 = part_units(a, core, native, srcs, 200 if a.quick else 1500)
        rc |= _common.result("wasm_rewritten_units", n2, bad2, "0", bad2 == 0 and n2 > 0, t1, backend="native" if native.supported() else "vm", quick=str(a.quick).lower())
    if "iii" in only:
        t2 = time.time()
        n3, bad3, ok3, nforms, external, control = part_ops(a, core, native)
        rc |= _common.result("wasm_instruction_sets", n3, bad3, "0", ok3, t2, forms=nforms, external=external, control=control, quick=str(a.quick).lower())
    return rc


if __name__ == "__main__":
    sys.exit(main())
