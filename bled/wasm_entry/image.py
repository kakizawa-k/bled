# Generated module: builds one standalone executable image from a program unit and a ports unit.
# Do not edit by hand.
import os
import struct
import sys
from . import core, native
BASE = 5368709120
APIS = [('KERNEL32.dll', 'ExitProcess'), ('KERNEL32.dll', 'GetStdHandle'), ('KERNEL32.dll', 'WriteFile'), ('KERNEL32.dll', 'GetSystemTimeAsFileTime'), ('ADVAPI32.dll', 'SystemFunction036'), ('KERNEL32.dll', 'ReadFile')]
EXIT, GETSTD, WRITE, TIME, RNG, READ = (0, 1, 2, 3, 4, 5)
FSB = 2097152

def al(x, a):
    return (x + a - 1) // a * a

def api(a, i):
    a.raw('48 B8')
    a.reloc(10 + i)
    a.raw('FF 10')

def fs_image(preopens, argv):
    ents = {}
    for k, (_g, h) in enumerate(preopens):
        for dp, dns, fns in os.walk(h):
            rel = os.path.relpath(dp, h)
            key = str(k).encode() + (b'' if rel == '.' else b'/' + rel.replace(os.sep, '/').encode('utf-8'))
            ents[key] = (3, b'')
            for f in fns:
                with open(os.path.join(dp, f), 'rb') as fh:
                    ents[key + b'/' + f.encode('utf-8')] = (4, fh.read())
    keys = sorted(ents)
    idx = {k: i for i, k in enumerate(keys)}
    kids = {k: [] for k in keys if ents[k][0] == 3}
    for k in keys:
        if b'/' in k:
            kids[k.rsplit(b'/', 1)[0]].append(k)
    nh = 7 + 3 * len(preopens)
    hdr_len = al(4 * nh, 64)
    ent_off = hdr_len
    ch_off = ent_off + 32 * len(keys)
    nch = sum((len(v) for v in kids.values()))
    blob = bytearray(ch_off + 4 * nch)
    strs = bytearray()

    def s(b):
        off = len(blob) + len(strs)
        strs.extend(b)
        return off
    pre = [(s(g.encode()), len(g.encode()), idx[str(k).encode()]) for k, (g, _h) in enumerate(preopens)]
    args = b''.join((a.encode('utf-8') + b'\x00' for a in argv))
    args_off = s(args)
    koff = {k: s(k) for k in keys}
    blob += strs
    cpos, rows = (0, [])
    for k in keys:
        t, d = ents[k]
        doff = len(blob)
        blob += d

        def _fn1(x):
            return x.rsplit(b'/', 1)[1]
        ch = sorted(kids.get(k, []), key=_fn1)
        for j, c in enumerate(ch):
            struct.pack_into('<I', blob, ch_off + 4 * (cpos + j), idx[c])
        base_off = k.rfind(b'/') + 1 if b'/' in k else 0
        rows.append((koff[k], len(k), t, doff, len(d), cpos, len(ch), base_off))
        cpos += len(ch)
    for i, r in enumerate(rows):
        struct.pack_into('<8I', blob, ent_off + 32 * i, *r)
    h = [len(keys), ent_off, ch_off, len(argv), args_off, len(args), len(preopens)]
    for p in pre:
        h += list(p)
    struct.pack_into('<%dI' % len(h), blob, 0, *h)
    return (bytes(blob), dict(entries=len(keys), files=sum((1 for k in keys if ents[k][0] == 4)), bytes=len(blob)))

def emit_prims(GA, GB):

    def emit(a, u):
        for k, (name, _t) in enumerate(u.ports):
            short = name.split('.')[-1]
            a.label(('port', k))
            if short in ('a_read', 'a_write'):
                rd = short == 'a_read'
                a.raw('48 8B 4F 10' + ('48 8B 07 4C 8B 47 08' if rd else '4C 8B 07 48 8B 47 08') + '48 8D 94 08')
                a.i32(GB)
                a.raw('48 3B 55 00')
                a.jcc('a', 't102')
                a.raw('49 8D 94 08')
                a.i32(GA)
                a.raw('49 B9')
                a.reloc(23)
                a.raw('49 3B 11')
                a.jcc('a', 't102')
                a.raw('4D 8B 49 30 49 89 F2 49 89 FB')
                if rd:
                    a.raw('48 8D BC 03')
                    a.i32(GB)
                    a.raw('4B 8D B4 01')
                    a.i32(GA)
                else:
                    a.raw('48 8D B4 03')
                    a.i32(GB)
                    a.raw('4B 8D BC 01')
                    a.i32(GA)
                a.raw('F3 A4 4C 89 D6 4C 89 DF 48 C7 07 00 00 00 00 C3')
            elif short == 'os_write':
                a.raw('48 8B 4F 10 48 8B 47 08 48 8D 94 08')
                a.i32(GB)
                a.raw('48 3B 55 00')
                a.jcc('a', 't102')
                a.raw('48 89 65 78 48 83 E4 F0 48 83 EC 30 B9 F6 FF FF FF 2B 0F')
                api(a, GETSTD)
                a.raw('48 89 C1 48 8B 47 08 48 8D 94 03')
                a.i32(GB)
                a.raw('4C 8B 47 10 4C 8D 8D 80 00 00 00 48 C7 44 24 20 00 00 00 00')
                api(a, WRITE)
                a.raw('48 8B 65 78 48 C7 07 00 00 00 00 C3')
            elif short == 'os_read':
                a.raw('48 8B 4F 08 48 8B 07 48 8D 94 08')
                a.i32(GB)
                a.raw('48 3B 55 00')
                a.jcc('a', 't102')
                a.raw('48 89 65 78 48 83 E4 F0 48 83 EC 30 B9 F6 FF FF FF')
                api(a, GETSTD)
                a.raw('48 89 C1 48 8B 07 48 8D 94 03')
                a.i32(GB)
                a.raw('4C 8B 47 08 C7 85 80 00 00 00 00 00 00 00 4C 8D 8D 80 00 00 00 48 C7 44 24 20 00 00 00 00')
                api(a, READ)
                a.raw('48 8B 65 78 8B 85 80 00 00 00 48 89 07 C3')
            elif short == 'os_exit':
                a.raw('8B 0F 48 83 E4 F0 48 83 EC 20')
                api(a, EXIT)
            elif short == 'os_clock':
                a.raw('48 89 65 78 48 83 E4 F0 48 83 EC 30 48 8D 8D 80 00 00 00')
                api(a, TIME)
                a.raw('48 8B 65 78 48 8B 85 80 00 00 00 48 B9')
                a.i64(116444736000000000)
                a.raw('48 29 C8 48 6B C0 64 48 89 07 C3')
            elif short == 'os_random':
                a.raw('48 8B 4F 08 48 8B 07 48 8D 94 08')
                a.i32(GB)
                a.raw('48 3B 55 00')
                a.jcc('a', 't102')
                a.raw('48 89 65 78 48 83 E4 F0 48 83 EC 30 48 8D 8C 03')
                a.i32(GB)
                a.raw('8B 57 08')
                api(a, RNG)
                a.raw('48 8B 65 78 48 C7 07 00 00 00 00 C3')
            else:
                a.jmp('t120')
    return emit

def emit_glue(uB, used, missing):
    bx = {n: i for n, i in uB.exports}

    def emit(a, u):
        for k, (name, t) in enumerate(u.ports):
            short = name.split('.')[-1]
            a.label(('port', k))
            sig = u.types[t]
            if short not in bx or uB.types[uB.procs[bx[short]][1]] != sig:
                missing.append(short)
                a.jmp('t120')
                continue
            if short not in used:
                used.append(short)
            nin, nout = (len(sig[0]), len(sig[1]))
            a.raw('55 53 56 57 49 89 F8 48 BD')
            a.reloc(20)
            a.raw('48 8B 5D 30 48 BF')
            a.reloc(21)
            a.raw('48 BE')
            a.reloc(22)
            a.raw('C7 45 10 FF FF FF FF 48 89 65 08')
            for i in range(nin):
                a.raw('49 8B 40 %02X 48 89 47 %02X' % (8 * i, 8 * i))
            a.raw('48 81 C7')
            a.i32(8 * nin)
            a.raw('48 B8')
            a.reloc(40 + used.index(short))
            a.raw('FF D0')
            if nout:
                a.raw('48 8B 47 F8')
            a.raw('5F 5E 5B 5D')
            if nout:
                a.raw('48 89 07')
            a.raw('C3')
    return emit

def mkctx(u, membase, ops, stack_cells, maxpages, fuel, frames=0):
    ctx = [0] * 512
    ctx[0] = u.G + u.mem_min * 65536
    ctx[2] = 4294967295 | u.max_depth << 32
    ctx[3], ctx[4], ctx[6] = (u.mem_min, maxpages, membase)
    ctx[10], ctx[11] = (fuel, ops + 8 * stack_cells)
    ctx[14] = frames + (u.max_depth + 1) * native.FRAME
    return struct.pack('<512Q', *ctx)

def mktable(u, code_addr, pmap, size):
    types = u.types
    canon = [min((j for j in range(len(types)) if types[j] == types[t])) for t in range(len(types))]
    tb = bytearray(size)
    for i, e in enumerate(u.table):
        if e:
            struct.pack_into('<QQ', tb, 16 * i, code_addr + pmap[u.procs[e - 1][0]], canon[u.procs[e - 1][1]])
    return bytes(tb)

def shim_unit(shim_wasm, fs):
    u = core.lower(shim_wasm, skip=('ports',))
    pages = al(FSB + len(fs), 65536) // 65536 + 1
    data = u.data + bytes(max(0, u.G + FSB - len(u.data))) + fs
    return u.clone(mem_min=pages, mem_max=pages, data=data)

def build(uA, uB, out_path, fuel=1 << 62, stack_cells=1 << 20, entry='_start'):
    mhA, mhB = (core.verify(uA)['maxh'], core.verify(uB)['maxh'])
    used, missing = ([], [])
    codeB, pmB, relB, _s = native.compile_unit(uB, 'image', maxh=mhB, entry_pc=uB.procs[0][0], emit_ports=emit_prims(uA.G, uB.G))
    entry_pc = [uA.procs[i][0] for n, i in uA.exports if n == entry][0]
    codeA, pmA, relA, _s = native.compile_unit(uA, 'image', maxh=mhA, entry_pc=entry_pc, emit_ports=emit_glue(uB, used, missing))
    offB = al(len(codeA), 16)
    code = bytearray(codeA + bytes(offB - len(codeA)) + codeB)
    text_rva = 4096
    idata_rva = al(text_rva + len(code), 4096)
    dlls = []
    for d, _n in APIS:
        if d not in dlls:
            dlls.append(d)
    desc_len = 20 * (len(dlls) + 1)
    parts, slot, pos = ([], {}, desc_len)
    lay = []
    for d in dlls:
        names = [(i, n) for i, (dd, n) in enumerate(APIS) if dd == d]
        ilt = pos
        iat = ilt + 8 * (len(names) + 1)
        pos = iat + 8 * (len(names) + 1)
        lay.append((d, names, ilt, iat))
    strs = bytearray()
    desc = b''
    thunk_blobs = {}
    for d, names, ilt, iat in lay:
        offs = []
        for i, n in names:
            offs.append(pos + len(strs))
            e = b'\x00\x00' + n.encode() + b'\x00'
            strs += e + (b'\x00' if len(e) % 2 else b'')
        dn = pos + len(strs)
        strs += d.encode() + b'\x00' + (b'\x00' if (len(d) + 1) % 2 else b'')
        th = b''.join((struct.pack('<Q', idata_rva + o) for o in offs)) + bytes(8)
        thunk_blobs[ilt] = th
        thunk_blobs[iat] = th
        desc += struct.pack('<IIIII', idata_rva + ilt, 0, 0, idata_rva + dn, idata_rva + iat)
        for j, (i, _n) in enumerate(names):
            slot[i] = BASE + idata_rva + iat + 8 * j
    idata = bytearray(desc + bytes(20))
    for off in sorted(thunk_blobs):
        assert len(idata) == off
        idata += thunk_blobs[off]
    idata += strs
    state_rva = al(idata_rva + len(idata), 4096)
    tA = al(16 * max(1, len(uA.table)), 4096)
    tB = al(16 * max(1, len(uB.table)), 4096)
    o_ctxA, o_ctxB, o_tA = (0, 4096, 8192)
    o_tB = o_tA + tA
    o_memB = o_tB + tB
    memB = al(uB.G + uB.mem_min * 65536, 4096)
    o_memA = o_memB + memB
    maxA = min(uA.mem_max, core.LIMITS['run_pages'])
    if uA.mem_min > maxA or len(uA.data) > uA.G + uA.mem_min * 65536 or len(uB.data) > uB.G + uB.mem_min * 65536:
        raise core.Reject('limit.memory', 'more pages than an image allows')
    o_opsA = o_memA + al(uA.G + maxA * 65536, 4096) + native.OFF_OPS
    o_frA = o_opsA - native.OFF_OPS + al(8 * stack_cells + 65536, 4096) + 4096 + native.OFF_FR
    o_opsB = o_frA - native.OFF_FR + al((uA.max_depth + 8) * native.FRAME, 4096) + 4096 + native.OFF_OPS
    cellsB = 1 << 16
    o_frB = o_opsB - native.OFF_OPS + al(8 * cellsB + 65536, 4096) + 4096 + native.OFF_FR
    vsize = o_frB - native.OFF_FR + al((uB.max_depth + 8) * native.FRAME, 4096) + 4096

    def _fn2(off):
        return BASE + state_rva + off
    A = _fn2
    ca, cb = (BASE + text_rva, BASE + text_rva + offB)
    raw = mkctx(uA, A(o_memA), A(o_opsA), stack_cells, maxA, fuel, A(o_frA)) + mkctx(uB, A(o_memB), A(o_opsB), cellsB, uB.mem_min, 1 << 62, A(o_frB)) + mktable(uA, ca, pmA, tA) + mktable(uB, cb, pmB, tB) + uB.data + bytes(memB - len(uB.data)) + uA.data
    addrA = {0: A(o_tA), 2: A(o_ctxA), 3: A(o_opsA), 4: A(o_frA), 20: A(o_ctxB), 21: A(o_opsB), 22: A(o_frB)}
    addrB = {0: A(o_tB), 2: A(o_ctxB), 3: A(o_opsB), 4: A(o_frB), 23: A(o_ctxA)}
    bx = {n: i for n, i in uB.exports}
    for j, short in enumerate(used):
        addrA[40 + j] = cb + pmB[uB.procs[bx[short]][0]]
    for i, sl in slot.items():
        addrA[10 + i] = addrB[10 + i] = sl
    for pos_, kind in relA:
        struct.pack_into('<Q', code, pos_, addrA[kind])
    for pos_, kind in relB:
        struct.pack_into('<Q', code, offB + pos_, addrB[kind])
    rvas = [text_rva + p_ for p_, _k in relA] + [text_rva + offB + p_ for p_, _k in relB]
    rvas += [state_rva + o + 8 * s_ for o in (o_ctxA, o_ctxB) for s_ in (6, 11, 14)]
    rvas += [state_rva + o_tA + 16 * i for i, e in enumerate(uA.table) if e] + [state_rva + o_tB + 16 * i for i, e in enumerate(uB.table) if e]
    pages = {}
    for r_ in sorted(rvas):
        pages.setdefault(r_ & ~4095, []).append(r_ & 4095)
    reloc = bytearray()
    for pg in sorted(pages):
        es = [40960 | o for o in pages[pg]]
        if len(es) % 2:
            es.append(0)
        reloc += struct.pack('<II', pg, 8 + 2 * len(es)) + struct.pack('<%dH' % len(es), *es)
    reloc_rva = al(state_rva + vsize, 4096)
    secs = [(b'.text', bytes(code), len(code), text_rva, 1610612768), (b'.idata', bytes(idata), len(idata), idata_rva, 3221225536), (b'.data', raw, vsize, state_rva, 3221225536), (b'.reloc', bytes(reloc), len(reloc), reloc_rva, 1107296320)]
    hdr_size, raw_ptr, sh = (1024, 1024, b'')
    with open(out_path, 'wb') as f:
        f.seek(hdr_size)
        for name, rw, vs, rva, ch in secs:
            rsz = al(len(rw), 512)
            sh += name.ljust(8, b'\x00') + struct.pack('<IIIIIIHHI', vs, rva, rsz, raw_ptr, 0, 0, 0, 0, ch)
            f.write(rw)
            f.write(bytes(rsz - len(rw)))
            raw_ptr += rsz
        dirs = [(0, 0)] * 16
        dirs[1] = (idata_rva, desc_len)
        dirs[5] = (reloc_rva, len(reloc))
        opt = struct.pack('<HBBIIIIIQIIHHHHHHIIIIHHQQQQII', 523, 1, 0, al(len(code), 512), al(len(idata), 512) + al(len(raw), 512), 0, text_rva, text_rva, BASE, 4096, 512, 6, 0, 0, 0, 6, 0, 0, al(reloc_rva + len(reloc), 4096), hdr_size, 0, 3, 33120, 1048576, 65536, 1048576, 4096, 0, 16) + b''.join((struct.pack('<II', *d) for d in dirs))
        hdr = b'MZ' + bytes(58) + struct.pack('<I', 64) + b'PE\x00\x00' + struct.pack('<HHIIIHH', 34404, len(secs), 0, 0, 0, len(opt), 34) + opt + sh
        assert len(hdr) <= hdr_size
        f.seek(0)
        f.write(hdr)
    imports = {}
    for d, n in APIS:
        imports.setdefault(d, []).append(n)
    return dict(exe_bytes=raw_ptr, code_bytes=len(code), code_main=len(codeA), code_ports=len(codeB), imports=imports, ports_total=len(uA.ports), ports_machine=sorted(used), ports_not_implemented=sorted(set(missing)), prims=[n.split('.')[-1] for n, _t in uB.ports], image_bytes=al(reloc_rva + len(reloc), 4096), relocations=len(rvas))
