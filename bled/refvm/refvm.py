"""BLEX 3 の参照の実装 (Python・標準 library だけ)。機械語の検証器 / 実行器 (rt.py) と突き合わせる為の物。
  verify(binary, lib) -> (code, pc)         code 0 = 通る。検証の順序は A1_notes.md の「検証の順序」
  run(binary, lib, fuel) -> dict(verify=(code,pc), stop, fuel_used, status, body)
  LibImage(lib_binary)                       lib の binary から、命令・data・手続きの頭の表・L を持つ
形の定義は FORMAT_orig.md / FORMAT_blex2.md / FORMAT_blex3.md (食い違いは A1_notes.md)。
"""
from __future__ import annotations

import hashlib
import struct

HDR = 56
MAX_NST = 240
MAX_CODE = 65536
MAX_DATA = 16384
MAX_PROCS = 160
MAX_FRAMES = 64
OP_PROC, OP_PCALL, OP_PRET, OP_LCALL, OP_MORE = 0x28, 0x29, 0x2A, 0x2B, 0x27
RES_IMPORT, RES_LIBD = 0xF000, 0xEFFF

# 種別: 0 普通・1 JMP・2 JZ/JNZ・3 局所・4 幅 1 の LD/ST・5 幅 4 の LD/ST・6 REQ・7 CALL/CALLC・8 RESP/RESPDB (終わる)
#       9 PROC・10 PCALL・11 PRET・12 LCALL
# op: (長さ, 要る深さ, 深さの増減, 種別)  (rt.py の OPDEF と同じ + BLEX 3)
OPDEF = {
    0x01: (3, 0, 0, 1), 0x02: (3, 1, -1, 2), 0x03: (3, 1, -1, 2), 0x04: (1, 3, -3, 8), 0x05: (1, 1, -1, 8),
    0x06: (5, 0, 1, 0), 0x07: (1, 1, -1, 0), 0x08: (1, 1, 1, 0), 0x09: (1, 2, 0, 0), 0x0A: (2, 0, 1, 3), 0x0B: (2, 1, -1, 3),
    **{o: (1, 2, -1, 0) for o in range(0x0C, 0x19)},
    0x19: (1, 1, 0, 0), 0x1A: (5, 1, 0, 4), 0x1B: (5, 1, 0, 5), 0x1C: (5, 2, -2, 4), 0x1D: (5, 2, -2, 5),
    0x1E: (2, 2, -1, 6), 0x1F: (3, 2, -1, 7), 0x20: (1, 3, -2, 0),
    0x21: (1, 3, -2, 0), 0x22: (1, 3, -3, 0), 0x23: (1, 3, -2, 0), 0x24: (1, 0, 1, 0), 0x25: (1, 0, 1, 0),
    0x26: (3, 2, -1, 7),
    0x27: (1, 3, -3, 0),                 # MORE (cptr clen delay →)
    0x28: (3, 0, 0, 9),                  # PROC nin nout
    0x29: (3, 0, 0, 10),                 # PCALL target (要る深さ・増減は手続きの署名から)
    0x2A: (1, 0, 0, 11),                 # PRET
    0x2B: (3, 0, 0, 12),                 # LCALL libproc (署名は取り込みの行から)
}
MAXOP = 0x2B


def _reserved(num):
    return num >= 0xF000 or num == RES_LIBD


class Parsed:
    """binary の頭の欄 (検証 1〜9 を通った後で使う)"""
    __slots__ = ("binary", "mid", "region", "clen", "dlen", "rows", "code", "data")


def _parse(b):
    p = Parsed()
    p.binary = b
    nst = struct.unpack_from("<H", b, 6)[0]
    p.mid, p.region, p.clen, p.dlen = struct.unpack_from("<IIII", b, 8)
    p.rows = [struct.unpack_from("<HH", b, 56 + 4 * i) for i in range(nst)]
    cs = 56 + 4 * nst
    p.code = b[cs:cs + p.clen]
    p.data = b[cs + p.clen:cs + p.clen + p.dlen]
    return p


def decode(code):
    """命令の頭の位置の列 [(pc, op, operand)]。未定義・はみ出しは None (検証の外で使わない)"""
    out, pc, n = [], 0, len(code)
    while pc < n:
        op = code[pc]
        d = OPDEF.get(op)
        if d is None or pc + d[0] > n:
            return None
        k = d[3]
        if k in (1, 2, 7, 10, 12):
            a = struct.unpack_from("<H", code, pc + 1)[0]
        elif k in (3, 6):
            a = code[pc + 1]
        elif k in (4, 5):
            a = struct.unpack_from("<I", code, pc + 1)[0]
        elif k == 9:
            a = (code[pc + 1], code[pc + 2])
        elif op == 0x06:
            a = struct.unpack_from("<I", code, pc + 1)[0]
        else:
            a = None
        out.append((pc, op, a))
        pc += d[0]
    return out


def verify(binary: bytes, lib: "LibImage | None" = None):
    b = binary
    n = len(b)
    # ---- 1〜9 頭 (pc は 0) ----
    if n < 56:
        return 1, 0
    if b[0:4] != b"BLEX":
        return 2, 0
    if struct.unpack_from("<H", b, 4)[0] != 1:
        return 3, 0
    nst = struct.unpack_from("<H", b, 6)[0]
    if nst > MAX_NST:
        return 4, 0
    mid, region, clen, dlen = struct.unpack_from("<IIII", b, 8)
    if mid == 0:
        return 5, 0
    if region < 64 or region > 0x20000 or region & 3:
        return 6, 0
    if clen == 0 or clen > MAX_CODE:
        return 7, 0
    if dlen > MAX_DATA or dlen > region:
        return 8, 0
    if 56 + 4 * nst + clen + dlen != n:
        return 9, 0
    # ---- 10 hash ----
    z = b[:24] + b"\0" * 32 + b[56:]
    if hashlib.sha256(z).digest() != b[24:56]:
        return 10, 0
    p = _parse(b)
    rows = p.rows
    # ---- 11 式の表 (予約の行 = 番号 >= 0xF000 か 0xEFFF は、引数の数の上限 16 の検査の外) ----
    for i, (num, na) in enumerate(rows):
        if num == 0:
            return 11, 0
        if not _reserved(num) and na > 16:
            return 11, 0
        for j in range(i):
            if rows[j][0] == num:
                return 11, 0
    # ---- 29 (表だけで決まる分。pc は 0): 取り込み・期待する L・data の収まり ----
    imports = {}
    declL = None
    for num, na in rows:
        if num == RES_LIBD:
            declL = na * 4
        elif num >= RES_IMPORT:
            imports[num - RES_IMPORT] = (na >> 8, na & 0xFF)
    libprocs = lib.procs if lib is not None else []
    for lp, (nin, nout) in imports.items():
        if lp >= len(libprocs) or (libprocs[lp][1], libprocs[lp][2]) != (nin, nout):
            return 29, 0
    actualL = lib.L if lib is not None else 0
    if declL is None:
        if imports:
            return 29, 0
        Leff = 0
    else:
        if declL != actualL:
            return 29, 0
        Leff = declL
    if Leff + dlen > region:
        return 29, 0
    stmts = {num: na for num, na in rows if not _reserved(num)}
    # ---- 12〜17・27・28・29(LCALL) 命令を先頭から ----
    code = p.code
    starts = {}                      # pc -> (op, len, kind, operand)
    order = []
    proc_at = {}                     # pc -> 手続きの番号 (PROC の頭の pc だけ)
    procs = []                       # [(pc, nin, nout)]
    procidx = [-1] * clen            # 各 pc を含む手続きの番号 (main = -1)
    cur = -1
    pc = 0
    while pc < clen:
        op = code[pc]
        if op > MAXOP:
            return 12, pc
        d = OPDEF.get(op)
        if d is None:
            return 12, pc
        ln, need, delta, kind = d
        if pc + ln > clen:
            return 13, pc
        a = None
        if kind == 3:
            a = code[pc + 1]
            if a > 31:
                return 14, pc
        elif kind == 6:
            a = code[pc + 1]
            if a > 9:
                return 15, pc
        elif kind in (4, 5):
            a = struct.unpack_from("<I", code, pc + 1)[0]
            if a + (1 if kind == 4 else 4) > region:
                return 16, pc
        elif kind == 7:
            a = struct.unpack_from("<H", code, pc + 1)[0]
            if a not in stmts:
                return 17, pc
        elif kind == 9:
            a = (code[pc + 1], code[pc + 2])
            if a[0] > 8 or a[1] > 8 or pc == 0:
                return 27, pc
            if len(procs) >= MAX_PROCS:
                return 28, pc
            procs.append((pc, a[0], a[1]))
            proc_at[pc] = len(procs) - 1
            cur = len(procs) - 1
        elif kind in (1, 2, 10):
            a = struct.unpack_from("<H", code, pc + 1)[0]
        elif kind == 12:
            a = struct.unpack_from("<H", code, pc + 1)[0]
            if a not in imports:
                return 29, pc
        elif op == 0x06:
            a = struct.unpack_from("<I", code, pc + 1)[0]
        starts[pc] = (op, ln, kind, a)
        order.append(pc)
        for q in range(pc, pc + ln):
            procidx[q] = cur
        pc += ln
    # ---- 18〜22・24〜26 流れを辿る (main → 手続きを頭の順に。それぞれ stack (後入れ先出し) の探索) ----
    depth = {}

    def edge(t, dep, src, wl):
        if t not in depth:
            depth[t] = dep
            wl.append(t)
            return 0
        return 22 if depth[t] != dep else 0

    seeds = [(0, 0)] + [(ppc, nin) for (ppc, nin, nout) in procs]
    for seed_pc, seed_d in seeds:
        depth[seed_pc] = seed_d
        wl = [seed_pc]
        while wl:
            pc = wl.pop()
            d = depth[pc]
            op, ln, kind, a = starts[pc]
            _, need, delta, _k = OPDEF[op]
            me = procidx[pc]
            if kind == 10:                           # PCALL: 署名は飛び先から (25・28 を先に)
                t = a
                if t >= clen or t not in starts or starts[t][2] != 9:
                    return 25, pc
                ti = proc_at[t]
                if ti <= me:
                    return 28, pc
                need, delta = procs[ti][1], procs[ti][2] - procs[ti][1]
            elif kind == 12:
                nin, nout = imports[a]
                need, delta = nin, nout - nin
            if d < need:
                return 20, pc
            nd = d + delta
            if nd > 250:
                return 21, pc
            if kind == 1 or kind == 2:
                t = a
                if t >= clen:
                    return 18, pc
                if t not in starts:
                    return 19, pc
                if starts[t][2] == 9 or procidx[t] != me:
                    return 25, pc
                e = edge(t, nd, pc, wl)
                if e:
                    return e, pc
            if kind == 1 or kind == 8:
                continue
            if kind == 11:                           # PRET
                if me < 0 or d != procs[me][2]:
                    return 26, pc
                continue
            nx = pc + ln
            if nx >= clen:
                return 24, pc
            if starts[nx][2] == 9:
                return 25, pc
            e = edge(nx, nd, pc, wl)
            if e:
                return e, pc
    # ---- 23 辿り着けない命令 ----
    for pc in order:
        if pc not in depth:
            return 23, pc
    return 0, 0


class LibImage:
    """lib の binary から、手続きの頭の表 (libproc → pc・nin・nout)・L・命令・data を持つ。lib 自身も verify を通る事"""

    def __init__(self, binary: bytes):
        self.binary = binary
        c = verify(binary, None)
        if c[0]:
            raise ValueError("lib の検証が通らない: %s" % (c,))
        p = _parse(binary)
        self.code, self.data = p.code, p.data
        self.L = len(p.data)
        self.mid = p.mid
        self.region = p.region
        self.procs = [(pc, a[0], a[1]) for pc, op, a in decode(p.code) if op == OP_PROC]
        self.ins = _predecode(p.code)


def _predecode(code):
    tab = {}
    for pc, op, a in decode(code):
        tab[pc] = (op, a, OPDEF[op][0])
    return tab


_M32 = 0xFFFFFFFF
REQ_STR = {0: b"R0:/p?x=1&y=2", 1: b"R1:TICKET", 2: b"R2:body-bytes", 3: b"R3:idem", 4: b"R4:POST", 5: b"R5:application/json",
           6: b"R6:10.0.0.1", 7: b"R7:req-id", 8: b"R8:2026-11-26T00:00:00", 9: b"R9:cursor"}


class _Stop(Exception):
    def __init__(self, code):
        self.code = code


def run(binary: bytes, lib: "LibImage | None" = None, fuel: int = 30_000_000, req=None, db=None):
    """検証 → 実行 (偽の環境)。戻り: dict(verify=(code,pc), stop, fuel_used, status, body)。検証で落ちたら stop = None・fuel_used = 0。
    stop = -1 は参照の実装が意味を持たない命令 (MORE) に当たった事 (比べない)。"""
    v = verify(binary, lib)
    if v[0]:
        return dict(verify=v, stop=None, fuel_used=0, status=0, body=b"")
    p = _parse(binary)
    region = p.region
    declL = None
    for num, na in p.rows:
        if num == RES_LIBD:
            declL = na * 4
    L = declL or 0
    mem = bytearray(region)
    if L:
        mem[0:L] = lib.data
    mem[L:L + len(p.data)] = p.data
    mins = _predecode(p.code)
    stmts = {num: na for num, na in p.rows if not _reserved(num)}
    left = fuel
    res = dict(verify=(0, 0), stop=0, fuel_used=0, status=0, body=b"", calls=[])
    have_res = False
    cols = None
    img = mins                      # 今の frame の命令の表
    pc = 0
    loc = [0] * 32
    st = []
    calls = []                      # [(img, ret_pc, loc, st, nout)]
    nout_cur = 0
    try:
        while True:
            left -= 1
            if left < 0:
                left = 0
                raise _Stop(101)
            op, a, ln = img[pc]
            # ---------------- 制御 ----------------
            if op == 0x06:
                st.append(a)
            elif op == 0x01:
                pc = a
                continue
            elif op == 0x02:
                v_ = st.pop()
                if v_ == 0:
                    pc = a
                    continue
            elif op == 0x03:
                v_ = st.pop()
                if v_ != 0:
                    pc = a
                    continue
            elif op == 0x0A:
                st.append(loc[a])
            elif op == 0x0B:
                loc[a] = st.pop()
            elif op == 0x07:
                st.pop()
            elif op == 0x08:
                st.append(st[-1])
            elif op == 0x09:
                st[-1], st[-2] = st[-2], st[-1]
            elif 0x0C <= op <= 0x18:
                y = st.pop()
                x = st[-1]
                if op == 0x0C:
                    r = (x + y) & _M32
                elif op == 0x0D:
                    r = (x - y) & _M32
                elif op == 0x0E:
                    r = (x * y) & _M32
                elif op == 0x0F:
                    if y == 0:
                        raise _Stop(106)
                    r = x // y
                elif op == 0x10:
                    if y == 0:
                        raise _Stop(106)
                    r = x % y
                elif op == 0x11:
                    r = x & y
                elif op == 0x12:
                    r = x | y
                elif op == 0x13:
                    r = x ^ y
                elif op == 0x14:
                    r = (x << (y & 31)) & _M32
                elif op == 0x15:
                    r = x >> (y & 31)
                elif op == 0x16:
                    s = y & 31
                    r = ((x >> s) | (x << (32 - s))) & _M32
                elif op == 0x17:
                    r = 1 if x == y else 0
                else:
                    r = 1 if x < y else 0
                st[-1] = r
            elif op == 0x19:
                st[-1] = 1 if st[-1] == 0 else 0
            # ---------------- 領域 ----------------
            elif op == 0x1A:
                ea = st[-1] + a
                if ea >= region:
                    raise _Stop(102)
                st[-1] = mem[ea]
            elif op == 0x1B:
                ea = st[-1] + a
                if ea + 4 > region:
                    raise _Stop(102)
                st[-1] = int.from_bytes(mem[ea:ea + 4], "little")
            elif op == 0x1C:
                val = st.pop()
                ea = st.pop() + a
                if ea >= region:
                    raise _Stop(102)
                if ea < L:
                    raise _Stop(111)
                mem[ea] = val & 0xFF
            elif op == 0x1D:
                val = st.pop()
                ea = st.pop() + a
                if ea + 4 > region:
                    raise _Stop(102)
                if ea < L:
                    raise _Stop(111)
                mem[ea:ea + 4] = struct.pack("<I", val)
            elif op == 0x1E:                                        # REQ dst cap → len
                cap = st.pop()
                dst = st[-1]
                if dst + cap > region:
                    raise _Stop(102)
                s = REQ_STR[a] if req is None else req.get(a)
                if s is None:
                    st[-1] = 0xFFFFFFFF
                elif len(s) > cap:
                    st[-1] = 0xFFFFFFFE
                else:
                    if len(s) and dst < L:
                        raise _Stop(111)
                    mem[dst:dst + len(s)] = s
                    st[-1] = len(s)
            elif op == 0x1F or op == 0x26 or op == 0x20:           # CALL / CALLC / CALLD
                nargs = st.pop()
                argv = st.pop()
                s_ = a if op != 0x20 else st.pop()
                if s_ not in stmts:
                    raise _Stop(103)
                if stmts[s_] != nargs:
                    raise _Stop(104)
                if argv + 8 * nargs > region:
                    raise _Stop(102)
                for i in range(nargs):
                    pp, ll = struct.unpack_from("<II", mem, argv + 8 * i)
                    if pp + ll > region:
                        raise _Stop(102)
                have_res = True
                res["calls"].append((s_, [bytes(mem[struct.unpack_from("<I", mem, argv + 8 * i)[0]:struct.unpack_from("<I", mem, argv + 8 * i)[0] + struct.unpack_from("<I", mem, argv + 8 * i + 4)[0]]) for i in range(nargs)]))
                if hasattr(db, "call"):                             # a real database behind the runtime: db.call(expression number, [argument bytes]) -> (status, [column bytes or None])
                    dstat, cols = db.call(s_, res["calls"][-1][1])
                    st.append(dstat)
                elif db is None:
                    cols = [b"", b"s%dc1n%d" % (s_, nargs), b"s%dc2n%d" % (s_, nargs), b"s%dc3n%d" % (s_, nargs)]
                    st.append(0)
                else:
                    dstat, cols = db.get(s_, (0, []))
                    st.append(dstat)
            elif op == 0x21:                                        # RESC col dst cap → len
                cap = st.pop()
                dst = st.pop()
                col = st[-1]
                if dst + cap > region:
                    raise _Stop(102)
                if cols is None or col >= len(cols):
                    st[-1] = 0xFFFFFFFF
                else:
                    s = cols[col]
                    if s is None:
                        st[-1] = 0xFFFFFFFF
                    elif len(s) > cap:
                        st[-1] = 0xFFFFFFFE
                    else:
                        if len(s) and dst < L:
                            raise _Stop(111)
                        mem[dst:dst + len(s)] = s
                        st[-1] = len(s)
            elif op == 0x22:                                        # CPY dst src n
                n_ = st.pop()
                src = st.pop()
                dst = st.pop()
                if src + n_ > region or dst + n_ > region:
                    raise _Stop(102)
                if n_ and dst < L:
                    raise _Stop(111)
                for i in range(n_):
                    mem[dst + i] = mem[src + i]
            elif op == 0x23:                                        # MEQ a b n → eq
                n_ = st.pop()
                b_ = st.pop()
                a_ = st[-1]
                if a_ + n_ > region or b_ + n_ > region:
                    raise _Stop(102)
                st[-1] = 1 if mem[a_:a_ + n_] == mem[b_:b_ + n_] else 0
            elif op == 0x24 or op == 0x25:                          # TXC / TXR (偽の環境 = 0)
                st.append(0)
            elif op == 0x27:
                raise _Stop(-1)
            # ---------------- 終わり ----------------
            elif op == 0x04:                                        # RESP status ptr len
                ln_ = st.pop()
                ptr = st.pop()
                sta = st.pop()
                if ptr + ln_ > region:
                    raise _Stop(102)
                if sta < 100 or sta > 599:
                    raise _Stop(107)
                res["status"], res["body"] = sta, bytes(mem[ptr:ptr + ln_])
                raise _Stop(0)
            elif op == 0x05:                                        # RESPDB status
                sta = st.pop()
                if not have_res:
                    raise _Stop(108)
                if sta < 100 or sta > 599:
                    raise _Stop(107)
                res["status"], res["body"] = sta, cols[1]
                raise _Stop(0)
            # ---------------- 手続き ----------------
            elif op == 0x28:
                pass
            elif op == 0x29 or op == 0x2B:
                if op == 0x29:
                    nimg = img
                    tpc = a
                else:
                    tpc = lib.procs[a][0]
                    nimg = lib.ins
                pn = nimg[tpc][1]
                nin, nout = pn
                if len(calls) + 1 > MAX_FRAMES:
                    raise _Stop(110)
                args = st[len(st) - nin:] if nin else []
                if nin:
                    del st[len(st) - nin:]
                calls.append((img, pc + ln, loc, st, nout_cur))
                img, pc, loc, st, nout_cur = nimg, tpc, [0] * 32, args, nout
                continue
            elif op == 0x2A:
                vals = st[len(st) - nout_cur:] if nout_cur else []
                img, pc, loc, st, nout_cur = calls.pop()
                st.extend(vals)
                continue
            else:                                                   # 検証が通った file では起きない
                raise _Stop(105)
            pc += ln
    except _Stop as s:
        res["stop"] = s.code
        if s.code:
            res["status"], res["body"] = 0, b""
        res["fuel_used"] = fuel - left
        return res
