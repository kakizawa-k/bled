"""Profile check, lowering to a unit, unit file format, verifier and reference VM.

Only the standard library is used. Rules are per instruction kind; there is no
branch on a source language or on a library function name.
"""
import copy
import hashlib
import struct

from . import _base as B
from .tables import LIMITS, PORTS, PROFILE

TYPES = ("i32", "i64", "f32", "f64")
TI = {"i32": 0, "i64": 1, "f32": 2, "f64": 3}
I32, I64, F32, F64 = 0, 1, 2, 3
MAGIC = b"BLX4"
VERSION = 5
P_EXTU, P_CF32, P_CF64, P_BF32, P_BF64, P_HOST = 0xE800, 0xE801, 0xE802, 0xE803, 0xE804, 0xE000
DEFAULT_MAX_PAGES = 256
DEFAULT_MAX_DEPTH = 5000


class Reject(Exception):
    """Raised when an input is outside the accepted profile or a unit is not valid."""

    def __init__(self, code, detail=""):
        Exception.__init__(self, "%s %s" % (code, detail))
        self.code = code
        self.detail = detail


def _decision(feature):
    for row in PROFILE:
        if row["feature"] == feature:
            return row["decision"]
    return "reject"


def accepted_ops():
    """Opcodes of the accepted profile; each one has a translation rule."""
    ops = set()
    for op in B.NAMES:
        if B.classify(op)[0] != "NONE" or op in B.SIMPLE4 or op in _REWRITE1 or op in (0x43, 0x44):
            ops.add(op)
    ops.add(0x1C)
    for op in (0xFC08, 0xFC09, 0xFC0C, 0xFC0D, 0xFC0E, 0xFC0F, 0xFC10, 0xFC11):
        ops.discard(op)
    return ops


_REWRITE1 = {0x2A, 0x2B, 0x38, 0x39, 0xBC, 0xBD, 0xBE, 0xBF}


def _strict_uleb(b, p, limit=5):
    r = s = 0
    for k in range(limit):
        if p >= len(b):
            raise Reject("malformed.truncated", "integer at %d" % p)
        x = b[p]
        p += 1
        r |= (x & 0x7F) << s
        s += 7
        if x < 0x80:
            return r, p
    raise Reject("malformed.leb", "integer longer than %d bytes" % limit)


def check_profile(wasm, skip=()):
    """Return the parsed module, or raise Reject before any translation."""
    if wasm[:4] != b"\0asm":
        raise Reject("malformed.magic")
    if wasm[4:8] != b"\1\0\0\0":
        raise Reject("malformed.version")
    p = 8
    while p < len(wasm):
        sid = wasm[p]
        n, q = _strict_uleb(wasm, p + 1)
        if q + n > len(wasm):
            raise Reject("malformed.truncated", "section %d" % sid)
        if "sections" not in skip:
            if sid == 13:
                raise Reject("ext.exceptions", "tag section")
            if sid == 8:
                raise Reject("section.start")
            if sid > 12:
                raise Reject("section.unknown", "id %d" % sid)
        if sid == 5 and "memory" not in skip:
            cnt, r = _strict_uleb(wasm, q)
            if cnt != 1:
                raise Reject("ext.multi_memory" if cnt else "memory.none", "count %d" % cnt)
            if wasm[r] & 0x02:
                raise Reject("ext.threads", "shared memory")
            if wasm[r] & 0x04:
                raise Reject("ext.memory64")
        p = q + n
    try:
        m = B.parse(wasm)
    except Reject:
        raise
    except ValueError as e:
        msg = str(e)
        if "0xFD" in msg:
            raise Reject("ext.simd")
        if "0xFE" in msg:
            raise Reject("ext.threads")
        if "0xFB" in msg:
            raise Reject("ext.gc")
        if "const expr" in msg:
            raise Reject("global.kind", "initialiser " + msg[-8:])
        raise Reject("malformed.body", msg[:60])
    except (IndexError, KeyError, AssertionError, struct.error, UnicodeDecodeError) as e:
        raise Reject("malformed.body", type(e).__name__)
    if "memory" not in skip and len(m.mems) != 1:
        raise Reject("memory.none" if not m.mems else "ext.multi_memory")
    if len(m.tables) > 1:
        raise Reject("ext.reference_types", "more than one table")
    if m.unsupported or any(not isinstance(off, int) for off, _d in m.datas) or any(not isinstance(off, int) for off, _f in m.elems):
        raise Reject("segment.passive")
    for imp in m.imports:
        if imp[2] != "func":
            raise Reject("import.kind", "%s.%s" % (imp[0], imp[1]))
    for vt, _mut, v in m.globals:
        if vt not in ("i32", "i64") or not isinstance(v, int):
            raise Reject("global.kind", vt)
    if "ops" not in skip:
        ok = accepted_ops()
        for _locs, body, _sz in m.codes:
            for op, _imm in body:
                if op not in ok:
                    raise Reject("op.unsupported", B.opname(op))
    if len(m.codes) != len(m.funcs):
        raise Reject("malformed.body", "function and code counts differ")
    return m


class Unit(object):
    """One translated unit. All fields are stored in the unit file."""
    FIELDS = ("types", "procs", "table", "ports", "globals", "exports", "G", "mem_min", "mem_max", "max_depth", "code", "data")

    def __init__(self, **kw):
        for k in self.FIELDS:
            setattr(self, k, kw[k])

    def clone(self, **kw):
        u = copy.copy(self)
        for k, v in kw.items():
            setattr(u, k, v)
        return u


def _rewrite(m, simple):
    for name, pseudo in (("EXTU", P_EXTU), ("CAST_F32", P_CF32), ("CAST_F64", P_CF64), ("BITS_F32", P_BF32), ("BITS_F64", P_BF64)):
        simple[pseudo] = ([(name, None)], 0)
    k = 0
    for imp in m.imports:
        t = m.types[imp[3]]
        simple[P_HOST + k] = ([("HOST", k)], len(t[1]) - len(t[0]))
        k += 1
    out = []
    for locs, body, sz in m.codes:
        nb = []
        for op, imm in body:
            if op == 0x10 and imm < m.nimp:
                nb.append((P_HOST + imm, None))
            elif op == 0x43:
                nb += [(0x41, struct.unpack("<I", imm)[0]), (P_CF32, None)]
            elif op == 0x44:
                nb += [(0x42, struct.unpack("<Q", imm)[0]), (P_CF64, None)]
            elif op == 0x2A:
                nb += [(0x28, imm), (P_CF32, None)]
            elif op == 0x2B:
                nb += [(0x29, imm), (P_CF64, None)]
            elif op == 0x38:
                nb += [(P_BF32, None), (0x36, imm)]
            elif op == 0x39:
                nb += [(P_BF64, None), (0x37, imm)]
            elif op in (0xBC, 0xBD, 0xBE, 0xBF):
                nb.append(({0xBC: P_BF32, 0xBD: P_BF64, 0xBE: P_CF32, 0xBF: P_CF64}[op], None))
            elif op == 0x1C:
                nb.append((0x1B, None))
            elif op == 0xAD:
                nb.append((P_EXTU, None))
            elif op in (0x31, 0x33, 0x35):
                nb += [({0x31: 0x2D, 0x33: 0x2F, 0x35: 0x28}[op], imm), (P_EXTU, None)]
            elif op in (0x30, 0x32, 0x34):
                nb += [({0x30: 0x2C, 0x32: 0x2E, 0x34: 0x28}[op], imm), (0xAC, None)]
            elif op in (0x3C, 0x3D, 0x3E):
                nb += [(0xA7, None), ({0x3C: 0x3A, 0x3D: 0x3B, 0x3E: 0x36}[op], imm)]
            elif op == 0xC4:
                nb += [(0xA7, None), (0xAC, None)]
            else:
                nb.append((op, imm))
        out.append((locs, nb, sz))
    m.codes = out


def check_limits(u):
    """The bounds of tables.LIMITS. Called by the translator (lower) and by the verifier, so both hold the same line."""
    lim = LIMITS
    if len(u.types) > lim["types"] or any(len(ps) > lim["params"] or len(rs) > lim["results"] for ps, rs in u.types):
        raise Reject("limit.types", "")
    if len(u.procs) > lim["procs"] or len(u.table) > lim["table"] or len(u.ports) > lim["ports"] or len(u.globals) > lim["globals"] or len(u.exports) > lim["exports"]:
        raise Reject("limit.count", "")
    for pc, _t, locs, ns in u.procs:
        if len(locs) + ns > lim["frame_slots"]:
            raise Reject("limit.locals", "at %d" % pc)
    if u.G > lim["globals_area"] or u.mem_min > u.mem_max or u.mem_max > lim["pages"]:
        raise Reject("limit.memory", "")
    if u.max_depth < 1 or u.max_depth > lim["depth"]:
        raise Reject("limit.depth", "")
    if len(u.code) > lim["code"] or len(u.data) > u.G + u.mem_min * 65536:
        raise Reject("limit.size", "")


def lower(wasm, skip=()):
    """Translate a module of the accepted profile into a Unit. Whatever goes wrong on a broken input, the answer is a Reject (the gate closes)."""
    try:
        u = _lower(wasm, skip)
        check_limits(u)
        return u
    except Reject:
        raise
    except Exception as e:
        raise Reject("module.malformed", type(e).__name__)


def _lower(wasm, skip=()):
    """Rules per instruction kind."""
    m = check_profile(wasm, skip)
    ports = []
    for imp in m.imports:
        key = imp[0] + "." + imp[1]
        sig = (tuple(m.types[imp[3]][0]), tuple(m.types[imp[3]][1]))
        if "ports" not in skip:
            if key not in PORTS:
                raise Reject("import.undeclared", key)
            if (tuple(PORTS[key]["params"]), tuple(PORTS[key]["results"])) != sig:
                raise Reject("import.signature", key)
        ports.append((key, imp[3]))
    simple = dict(B.SIMPLE4)
    _rewrite(m, simple)
    G = max(64, (8 * len(m.globals) + 63) // 64 * 64)
    trs = {}
    for di in range(len(m.codes)):
        try:
            trs[di] = B.translate(m, di, G, simple=simple)
        except B.TStop as e:
            raise Reject("translate.stop", "function %d: %s" % (di, e))
    order = list(range(len(m.codes)))
    asm = B.assemble(m, trs, order, G, m.mems[0][0])
    pc2proc = {}
    procs = []
    for di in order:
        pc2proc[asm["fstart"][di]] = len(procs)
        procs.append((asm["fstart"][di], m.funcs[di], tuple(TI[t] for t in m.codes[di][0]), trs[di]["scratch"]))
    table = []
    for e in asm["table"]:
        table.append(0 if e is None or e[0] is None else pc2proc[e[0]] + 1)
    exports = sorted((name, idx - m.nimp) for name, (kind, idx) in m.exports.items() if kind == "func" and idx >= m.nimp)
    code = bytes(asm["binary"][56:56 + asm["ncode"]])
    data = bytes(asm["binary"][56 + asm["ncode"]:])
    mx = m.mems[0][1] if m.mems[0][1] is not None else DEFAULT_MAX_PAGES
    return Unit(types=[(tuple(TI[t] for t in ps), tuple(TI[t] for t in rs)) for ps, rs in m.types], procs=procs, table=table, ports=ports,
                globals=[(TI[vt], v) for vt, _mut, v in m.globals], exports=exports, G=G, mem_min=m.mems[0][0], mem_max=max(mx, m.mems[0][0]),
                max_depth=DEFAULT_MAX_DEPTH, code=code, data=data)


# ---------------- unit file ----------------
def pack(u):
    out = [MAGIC, struct.pack("<HH", VERSION, 0),
           struct.pack("<12I", len(u.types), len(u.procs), len(u.table), len(u.ports), len(u.globals), len(u.exports), u.G, u.mem_min, u.mem_max,
                       u.max_depth, len(u.code), len(u.data))]
    for ps, rs in u.types:
        out.append(bytes([len(ps)]) + bytes(ps) + bytes([len(rs)]) + bytes(rs))
    for pc, t, locs, ns in u.procs:
        out.append(struct.pack("<IHH", pc, t, len(locs)) + bytes(locs) + struct.pack("<H", ns))
    out.append(struct.pack("<%dI" % len(u.table), *u.table))
    for name, t in u.ports:
        nb = name.encode("ascii")
        out.append(bytes([len(nb)]) + nb + struct.pack("<H", t))
    for t, v in u.globals:
        out.append(struct.pack("<BQ", t, v))
    for name, idx in u.exports:
        nb = name.encode("ascii")
        out.append(bytes([len(nb)]) + nb + struct.pack("<I", idx))
    out += [u.code, u.data]
    body = b"".join(out)
    return body + hashlib.sha256(body).digest()


class _Reader(object):
    def __init__(self, b):
        self.b = b
        self.p = 0

    def take(self, n):
        if n < 0 or self.p + n > len(self.b):
            raise Reject("unit.truncated", "at %d" % self.p)
        r = self.b[self.p:self.p + n]
        self.p += n
        return r

    def un(self, fmt):
        return struct.unpack("<" + fmt, self.take(struct.calcsize("<" + fmt)))


def unpack(blob, skip=()):
    """Read a unit file. Whatever goes wrong on a broken file, the answer is a Reject."""
    try:
        return _unpack(blob, skip)
    except Reject:
        raise
    except Exception as e:
        raise Reject("unit.malformed", type(e).__name__)


def _unpack(blob, skip=()):
    """Read a unit file. Everything needed to verify and run is inside the file."""
    if len(blob) < 32 + 56:
        raise Reject("unit.truncated")
    if "hash" not in skip and hashlib.sha256(blob[:-32]).digest() != blob[-32:]:
        raise Reject("unit.hash")
    r = _Reader(blob[:-32])
    if r.take(4) != MAGIC:
        raise Reject("unit.magic")
    ver, _res = r.un("HH")
    if ver not in (4, VERSION):
        raise Reject("unit.version", str(ver))
    nt, npr, ntab, nports, ng, nex, G, mmin, mmax, depth, clen, dlen = r.un("12I")
    types = []
    for _ in range(nt):
        ps = tuple(r.take(r.take(1)[0]))
        rs = tuple(r.take(r.take(1)[0]))
        types.append((ps, rs))
    procs = []
    for _ in range(npr):
        pc, t, nl = r.un("IHH")
        locs = tuple(r.take(nl))
        procs.append((pc, t, locs, r.un("H")[0]))
    table = list(r.un("%dI" % ntab)) if ntab else []
    ports = []
    for _ in range(nports):
        name = r.take(r.take(1)[0]).decode("ascii", "replace")
        ports.append((name, r.un("H")[0]))
    globs = [r.un("BQ") for _ in range(ng)]
    exports = []
    for _ in range(nex):
        name = r.take(r.take(1)[0]).decode("ascii", "replace")
        exports.append((name, r.un("I")[0]))
    code = bytes(r.take(clen))
    data = bytes(r.take(dlen))
    if r.p != len(r.b):
        raise Reject("unit.trailing")
    return Unit(types=types, procs=procs, table=table, ports=ports, globals=globs, exports=exports, G=G, mem_min=mmin, mem_max=mmax, max_depth=depth,
                code=code, data=data)


# ---------------- verifier (four value types) ----------------
def _float_sig(name, arity):
    t, o = name.split(".")
    tt = TI[t]
    if t[0] == "f" and o in B.CMP:
        return ((tt, tt), (I32,))
    for src in TYPES:
        if o.endswith("_" + src) or ("_" + src + "_") in o:
            return ((TI[src],), (tt,))
    return ((tt,) * arity, (tt,))


FIX = {"CLZ": ((I32,), (I32,)), "CTZ": ((I32,), (I32,)), "POPCNT": ((I32,), (I32,)), "MGROW": ((I32,), (I32,)), "MSIZE": ((), (I32,)),
       "CLZ64": ((I64,), (I64,)), "CTZ64": ((I64,), (I64,)), "POPCNT64": ((I64,), (I64,)), "EXT8S64": ((I64,), (I64,)), "EXT16S64": ((I64,), (I64,)),
       "WRAP": ((I64,), (I32,)), "EXTS": ((I32,), (I64,)), "EXTU": ((I32,), (I64,)), "FILL": ((I32, I32, I32), ()), "MOVE": ((I32, I32, I32), ()),
       "PUSH": ((), (I32,)), "PUSH64": ((), (I64,)), "CAST_F32": ((I32,), (F32,)), "CAST_F64": ((I64,), (F64,)), "BITS_F32": ((F32,), (I32,)),
       "BITS_F64": ((F64,), (I64,))}
for _n in ("ADD", "SUB", "MUL", "SHL", "SHRU", "ROTR", "SHRS", "DIVS", "REMS"):
    FIX[_n] = ((I32, I32), (I32,))
for _n in ("ADD64", "SUB64", "MUL64", "SHL64", "SHRU64", "SHRS64", "ROTR64", "ROTL64", "DIVS64", "REMS64"):
    FIX[_n] = ((I64, I64), (I64,))
for _n, (_w, _a) in B.FLOAT_OPS.items():
    FIX[_n] = _float_sig(_w, _a)
POLY2 = ("AND", "OR", "XOR", "DIVU", "REMU")
CMP2 = ("EQ", "LTU")
LDST = {"LD8": (1, I32, False), "LD32": (4, I32, False), "LD64": (8, I64, False), "ST8": (1, I32, True), "ST32": (4, I32, True), "ST64": (8, I64, True)}
CHECKS = ("type", "height", "target", "proc", "table", "local", "mem", "fall")


def verify(u, skip=()):
    """Check a unit before execution. Whatever goes wrong on a broken unit, the answer is a Reject."""
    try:
        return _verify(u, skip)
    except Reject:
        raise
    except Exception as e:
        raise Reject("verify.malformed", type(e).__name__)


def _verify(u, skip=()):
    """Check a unit before execution. Returns statistics or raises Reject.

    A unit that passes does not confuse the four value types, does not pop an
    empty stack, does not jump into the middle of an instruction, does not call
    a procedure, type or port that does not exist, and does not use a local
    slot outside the declared range.
    """
    skip = set(skip)
    if "limits" not in skip:
        check_limits(u)
    code, OPS, SIZE = u.code, B.OPS, B.SIZE
    ins, pc, n = {}, 0, len(code)
    while pc < n:
        op = code[pc]
        if op not in OPS:
            raise Reject("verify.opcode", "0x%02X at %d" % (op, pc))
        name, fmt = OPS[op]
        ln = 1 + SIZE[fmt]
        if pc + ln > n:
            raise Reject("verify.cut", "at %d" % pc)
        a = (code[pc + 1], code[pc + 2]) if fmt == "BB" else (struct.unpack_from("<" + fmt, code, pc + 1)[0] if fmt else None)
        if name == "JTAB":                      # jump table: count, then that many targets; the last one is the default
            if pc + 3 > n:
                raise Reject("verify.cut", "at %d" % pc)
            cnt = struct.unpack_from("<H", code, pc + 1)[0]
            ln = 3 + 4 * cnt
            if cnt < 1 or pc + ln > n:
                raise Reject("verify.cut", "at %d" % pc)
            a = struct.unpack_from("<%dI" % cnt, code, pc + 3)
        ins[pc] = (name, a, ln)
        pc += ln
    types, nglob, G = u.types, len(u.globals), u.G
    procs = {}
    if "proc" not in skip:
        if 8 * nglob > G or u.mem_min > u.mem_max:
            raise Reject("verify.header", "globals or memory limits")
        for t, _v in u.globals:
            if t not in (I32, I64):
                raise Reject("verify.header", "global type")
        for ps, rs in types:
            if any(t > 3 for t in ps + rs):
                raise Reject("verify.header", "value type")
        for _name, t in u.ports:
            if t >= len(types):
                raise Reject("verify.proc", "port type")
        for _name, idx in u.exports:
            if idx >= len(u.procs):
                raise Reject("verify.proc", "export")
    for pc, t, locs, ns in u.procs:
        if "proc" not in skip:
            if t >= len(types) or any(x > 3 for x in locs) or pc in procs:
                raise Reject("verify.proc", "table entry at %d" % pc)
            if pc not in ins or ins[pc][0] != "PROC" or ins[pc][1] != (len(types[t][0]), len(types[t][1])):
                raise Reject("verify.proc", "header at %d" % pc)
        if t < len(types):
            procs[pc] = (types[t][0], types[t][1], tuple(types[t][0]) + tuple(locs), ns)
    if "proc" not in skip:
        for pc, v in ins.items():
            if v[0] == "PROC" and pc not in procs:
                raise Reject("verify.proc", "undeclared procedure at %d" % pc)
    if "table" not in skip:
        for i, e in enumerate(u.table):
            if e > len(u.procs):
                raise Reject("verify.table", "entry %d" % i)
    tab_sigs = [None if (e == 0 or e > len(u.procs) or u.procs[e - 1][1] >= len(types)) else (u.procs[e - 1][0], types[u.procs[e - 1][1]]) for e in u.table]
    T, H = "type" not in skip, "height" not in skip
    starts = sorted(procs)
    edges, maxh, reached = {}, {}, 0
    regions = [(0, -1, starts[0] if starts else n, ((), (), (), 0))]
    for i, s in enumerate(starts):
        regions.append((s + 3, s, starts[i + 1] if i + 1 < len(starts) else n, procs[s]))
    for first, lo, hi, P in regions:
        res, loc, ns = tuple(P[1]), P[2], P[3]
        nl = len(loc)
        seen = {}
        work = [(first, tuple((t, None) for t in P[0]), (None,) * ns)]
        ed = edges.setdefault(lo, set())
        mh = 0
        while work:
            pc, st, sc = work.pop()
            while True:
                if pc in seen:
                    ost, osc = seen[pc]
                    if H and len(ost) != len(st):
                        raise Reject("verify.height", "join at %d" % pc)
                    if T and [x[0] for x in ost] != [x[0] for x in st]:
                        raise Reject("verify.type", "join at %d" % pc)
                    nst = tuple((x[0], x[1] if x[1] == y[1] else None) for x, y in zip(ost, st))
                    nsc = tuple(x if x == y else None for x, y in zip(osc, sc))
                    if (nst, nsc) == (ost, osc):
                        break
                    st, sc = nst, nsc
                seen[pc] = (st, sc)
                if not (lo < pc < hi) or pc not in ins or ins[pc][0] == "PROC":
                    if "fall" in skip:
                        break
                    raise Reject("verify.fall", "at %d" % pc)
                name, a, ln = ins[pc]
                s = list(st)

                def pop(want=None, ints=False):
                    if not s:
                        if H:
                            raise Reject("verify.height", "empty stack at %d %s" % (pc, name))
                        return (I32 if want is None else want, None)
                    v = s.pop()
                    if T and ((want is not None and v[0] != want) or (ints and v[0] > I64)):
                        raise Reject("verify.type", "%s at %d: have %s" % (name, pc, TYPES[v[0]]))
                    return v
                if name in FIX:
                    i_, o_ = FIX[name]
                    for w_ in reversed(i_):
                        pop(w_)
                    for w_ in o_:
                        s.append((w_, a if name in ("PUSH", "PUSH64") else None))
                elif name == "LGET" or name == "LSET":
                    if a >= nl + ns:
                        if "local" not in skip:
                            raise Reject("verify.local", "%s %d at %d" % (name, a, pc))
                        if name == "LGET":
                            s.append((I32, None))
                        else:
                            pop()
                    elif name == "LGET":
                        w_ = loc[a] if a < nl else sc[a - nl]
                        if w_ is None:
                            if T:
                                raise Reject("verify.type", "untyped scratch slot at %d" % pc)
                            w_ = I32
                        s.append((w_, None))
                    elif a < nl:
                        pop(loc[a])
                    else:
                        v = pop()
                        sc = sc[:a - nl] + (v[0],) + sc[a - nl + 1:]
                elif name in LDST:
                    size, w_, is_st = LDST[name]
                    if is_st:
                        pop(w_)
                    ad = pop(I32)
                    if "mem" not in skip and a < G:
                        if ad[1] != 0 or a % 8 or a + size > 8 * nglob or (size == 8) != (u.globals[a // 8][0] == I64) or size == 1:
                            raise Reject("verify.mem", "%s offset %d at %d" % (name, a, pc))
                    if not is_st:
                        s.append((w_, None))
                elif name == "DROP":
                    pop()
                elif name == "DUP":
                    v = pop()
                    s += [v, v]
                elif name == "SWAP":
                    y_ = pop()
                    x_ = pop()
                    s += [y_, x_]
                elif name in POLY2 or name in CMP2:
                    y_ = pop(None, True)
                    x_ = pop(None, True)
                    if T and x_[0] != y_[0]:
                        raise Reject("verify.type", "%s at %d: %s and %s" % (name, pc, TYPES[x_[0]], TYPES[y_[0]]))
                    s.append((I32 if name in CMP2 else x_[0], None))
                elif name == "EQZ":
                    pop(None, True)
                    s.append((I32, None))
                elif name in ("JMP", "JZ", "JNZ"):
                    if name != "JMP":
                        pop(I32)
                    ok = lo < a < hi and a in ins and ins[a][0] != "PROC"
                    if not ok and "target" not in skip:
                        raise Reject("verify.target", "%d to %d" % (pc, a))
                    if ok:
                        work.append((a, tuple(s), sc))
                    if name == "JMP":
                        break
                elif name == "JTAB":
                    pop(I32)
                    for t_ in a:
                        ok = lo < t_ < hi and t_ in ins and ins[t_][0] != "PROC"
                        if not ok and "target" not in skip:
                            raise Reject("verify.target", "%d to %d" % (pc, t_))
                        if ok:
                            work.append((t_, tuple(s), sc))
                    break
                elif name in ("PCALL", "CALLI", "HOST"):
                    sig = None
                    if name == "PCALL":
                        if a in procs:
                            sig = (procs[a][0], procs[a][1])
                            ed.add(a)
                    elif name == "CALLI":
                        pop(I32)
                        if a < len(types):
                            sig = types[a]
                            ed.update(e[0] for e in tab_sigs if e is not None and e[1] == sig)
                    elif a < len(u.ports) and u.ports[a][1] < len(types):
                        sig = types[u.ports[a][1]]
                    if sig is None:
                        if "proc" not in skip:
                            raise Reject("verify.proc", "%s %d at %d" % (name, a, pc))
                        sig = ((), ())
                    for w_ in reversed(sig[0]):
                        pop(w_)
                    s += [(w_, None) for w_ in sig[1]]
                elif name == "PRET":
                    if H and len(s) != len(res):
                        raise Reject("verify.height", "return at %d" % pc)
                    if T and tuple(x[0] for x in s[len(s) - len(res):]) != res[max(0, len(res) - len(s)):]:
                        raise Reject("verify.type", "return at %d" % pc)
                    break
                elif name == "RESP":
                    pop(I32)
                    pop(I32)
                    pop(I32)
                    break
                elif name == "TRAP":
                    break
                else:
                    raise Reject("verify.opcode", "%s at %d" % (name, pc))
                if len(s) > mh:
                    mh = len(s)
                pc, st = pc + ln, tuple(s)
        maxh[lo] = mh
        reached += len(seen)
    return dict(instr=len(ins), reached=reached, procs=len(starts), edges=edges, maxh=maxh)


# ---------------- reference VM ----------------
class Exit(Exception):
    def __init__(self, code):
        Exception.__init__(self, "exit %d" % code)
        self.code = code


class VM(B.XVM):
    """Reference interpreter for a unit read from a file. Ports not granted by the embedder stop the run (code 120)."""

    def __init__(self, u, stdin=b"", clock_ns=1800000000 * 10 ** 9, granted=None):
        self.unit = u
        self.code = u.code
        self.ins = B.predecode(u.code)
        self.G, self.pages = u.G, u.mem_min
        self.MAXPAGES, self.MAXDEPTH = min(u.mem_max, LIMITS["run_pages"]), u.max_depth
        try:
            self.mem = bytearray(u.G + u.mem_min * 65536)
        except (MemoryError, OverflowError):
            raise Reject("limit.resources", "allocation of %d bytes failed" % (u.G + u.mem_min * 65536))
        self.mem[0:len(u.data)] = u.data
        self.types = [(list(ps), list(rs)) for ps, rs in u.types]
        self.table = [None if e == 0 else (u.procs[e - 1][0], self.types[u.procs[e - 1][1]]) for e in u.table]
        self.host_sig = [(len(u.types[t][0]), len(u.types[t][1])) for _n, t in u.ports]
        self.granted = set(n for n, _t in u.ports) if granted is None else set(granted)
        self.files = {1: bytearray(), 2: bytearray()}
        self.stdin, self.stdin_pos, self.clock_ns = bytes(stdin), 0, clock_ns
        self.host_calls = {}
        self.fuel_used = self.max_frames = self.max_stack = 0
        self.cover = None

    def entry(self, name):
        for n, idx in self.unit.exports:
            if n == name:
                return self.unit.procs[idx][0]
        raise KeyError(name)

    def _span(self, addr, size):
        """The one bounds check for each access a port makes to the linear memory: outside the current pages is stop 102."""
        if addr < 0 or size < 0 or self.G + addr + size > len(self.mem):
            raise B.XStop(102)
        return self.G + addr

    def _get(self, addr, size):
        a = self._span(addr, size)
        return bytes(self.mem[a:a + size])

    def _put(self, addr, data):
        a = self._span(addr, len(data))
        self.mem[a:a + len(data)] = data

    def _u32(self, addr):
        return int.from_bytes(self._get(addr, 4), "little")

    def host(self, k, args):
        name = self.unit.ports[k][0]
        short = name.split(".")[-1]
        self.host_calls[short] = self.host_calls.get(short, 0) + 1
        if name not in self.granted or name not in PORTS:
            raise B.XStop(120)
        if short == "fd_write" or short == "fd_read":
            fd, iovs, n, pres = args
            if (short == "fd_write" and fd not in self.files) or (short == "fd_read" and fd != 0):
                return [8]
            tot = 0
            for j in range(n):
                p, ln = self._u32(iovs + 8 * j), self._u32(iovs + 8 * j + 4)
                if short == "fd_write":
                    self.files[fd] += self._get(p, ln)
                    tot += ln
                else:
                    self._span(p, ln)
                    chunk = self.stdin[self.stdin_pos:self.stdin_pos + ln]
                    self._put(p, chunk)
                    self.stdin_pos += len(chunk)
                    tot += len(chunk)
                    if len(chunk) < ln:
                        break
            self._put(pres, struct.pack("<I", tot))
            return [0]
        if short == "proc_exit":
            raise Exit(args[0])
        if short == "fd_close":
            return [0 if (args[0] in self.files or args[0] == 0) else 8]
        if short == "fd_seek":
            return [70]
        if short == "fd_fdstat_get":
            if args[0] not in self.files and args[0] != 0:
                return [8]
            self._put(args[1], bytes(24))
            return [0]
        if short == "clock_time_get":
            self._put(args[2], struct.pack("<Q", self.clock_ns))
            return [0]
        raise B.XStop(120)
