# Generated module: binary reader, rule-based translator and reference interpreter.
# Do not edit by hand.
import math
import hashlib
import struct
M32 = 4294967295
M64 = (1 << 64) - 1
VT = {127: 'i32', 126: 'i64', 125: 'f32', 124: 'f64', 112: 'funcref', 111: 'externref'}

def uleb(b, p):
    r = s = 0
    while True:
        x = b[p]
        p += 1
        r |= (x & 127) << s
        s += 7
        if x < 128:
            return (r, p)

def sleb(b, p):
    r = s = 0
    while True:
        x = b[p]
        p += 1
        r |= (x & 127) << s
        s += 7
        if x < 128:
            if x & 64:
                r -= 1 << s
            return (r, p)
NAMES = {0: 'unreachable', 1: 'nop', 2: 'block', 3: 'loop', 4: 'if', 5: 'else', 11: 'end', 12: 'br', 13: 'br_if', 14: 'br_table', 15: 'return', 16: 'call', 17: 'call_indirect', 26: 'drop', 27: 'select', 32: 'local.get', 33: 'local.set', 34: 'local.tee', 35: 'global.get', 36: 'global.set', 63: 'memory.size', 64: 'memory.grow', 65: 'i32.const', 66: 'i64.const', 67: 'f32.const', 68: 'f64.const'}
for _i, _n in enumerate('i32.load i64.load f32.load f64.load i32.load8_s i32.load8_u i32.load16_s i32.load16_u i64.load8_s i64.load8_u i64.load16_s i64.load16_u i64.load32_s i64.load32_u i32.store i64.store f32.store f64.store i32.store8 i32.store16 i64.store8 i64.store16 i64.store32'.split()):
    NAMES[40 + _i] = _n
_ci = 'eqz eq ne lt_s lt_u gt_s gt_u le_s le_u ge_s ge_u'.split()
_cf = 'eq ne lt gt le ge'.split()
_ai = 'clz ctz popcnt add sub mul div_s div_u rem_s rem_u and or xor shl shr_s shr_u rotl rotr'.split()
_af = 'abs neg ceil floor trunc nearest sqrt add sub mul div min max copysign'.split()
_o = 69
for _t, _l in (('i32', _ci), ('i64', _ci), ('f32', _cf), ('f64', _cf), ('i32', _ai), ('i64', _ai), ('f32', _af), ('f64', _af)):
    for _n in _l:
        NAMES[_o] = _t + '.' + _n
        _o += 1
assert _o == 167
for _i, _n in enumerate('i32.wrap_i64 i32.trunc_f32_s i32.trunc_f32_u i32.trunc_f64_s i32.trunc_f64_u i64.extend_i32_s i64.extend_i32_u i64.trunc_f32_s i64.trunc_f32_u i64.trunc_f64_s i64.trunc_f64_u f32.convert_i32_s f32.convert_i32_u f32.convert_i64_s f32.convert_i64_u f32.demote_f64 f64.convert_i32_s f64.convert_i32_u f64.convert_i64_s f64.convert_i64_u f64.promote_f32 i32.reinterpret_f32 i64.reinterpret_f64 f32.reinterpret_i32 f64.reinterpret_i64'.split()):
    NAMES[167 + _i] = _n
MVP = sorted(NAMES)
assert len(MVP) == 172
for _i, _n in enumerate('i32.extend8_s i32.extend16_s i64.extend8_s i64.extend16_s i64.extend32_s'.split()):
    NAMES[192 + _i] = _n
for _i, _n in enumerate('i32.trunc_sat_f32_s i32.trunc_sat_f32_u i32.trunc_sat_f64_s i32.trunc_sat_f64_u i64.trunc_sat_f32_s i64.trunc_sat_f32_u i64.trunc_sat_f64_s i64.trunc_sat_f64_u memory.init data.drop memory.copy memory.fill table.init elem.drop table.copy table.grow table.size table.fill'.split()):
    NAMES[64512 + _i] = _n

def opname(op):
    return NAMES.get(op, '0x%X' % op)

class Mod:
    pass

def _limits(b, q):
    fl = b[q]
    q += 1
    mn, q = uleb(b, q)
    mx = None
    if fl & 1:
        mx, q = uleb(b, q)
    return ((mn, mx), q)

def _constexpr(b, q):
    op = b[q]
    q += 1
    if op == 65:
        v, q = sleb(b, q)
        v &= M32
    elif op == 66:
        v, q = sleb(b, q)
        v &= M64
    elif op == 35:
        v, q = uleb(b, q)
        v = ('global', v)
    else:
        raise ValueError('const expr 0x%X' % op)
    assert b[q] == 11
    return (v, q + 1)

def decode_body(b, p, e, types):
    out = []
    while p < e:
        op = b[p]
        p += 1
        imm = None
        if op in (2, 3, 4):
            x = b[p]
            if x == 64:
                imm = (0, 0)
                p += 1
            elif x in VT:
                imm = (0, 1)
                p += 1
            else:
                t, p = sleb(b, p)
                imm = (len(types[t][0]), len(types[t][1]))
        elif op in (12, 13, 16, 32, 33, 34, 35, 36, 37, 38, 210):
            imm, p = uleb(b, p)
        elif op == 14:
            n, p = uleb(b, p)
            v = []
            for _ in range(n + 1):
                x, p = uleb(b, p)
                v.append(x)
            imm = v
        elif op == 17:
            imm, p = uleb(b, p)
            _tb, p = uleb(b, p)
        elif 40 <= op <= 62:
            _a, p = uleb(b, p)
            imm, p = uleb(b, p)
        elif op in (63, 64, 208):
            p += 1
        elif op == 65:
            imm, p = sleb(b, p)
            imm &= M32
        elif op == 66:
            imm, p = sleb(b, p)
            imm &= M64
        elif op == 67:
            imm = bytes(b[p:p + 4])
            p += 4
        elif op == 68:
            imm = bytes(b[p:p + 8])
            p += 8
        elif op == 28:
            n, p = uleb(b, p)
            p += n
        elif op == 252:
            s, p = uleb(b, p)
            op = 64512 | s
            if s == 8:
                imm, p = uleb(b, p)
                p += 1
            elif s in (9, 13, 15, 16, 17):
                imm, p = uleb(b, p)
            elif s == 10:
                p += 2
            elif s == 11:
                p += 1
            elif s in (12, 14):
                a, p = uleb(b, p)
                c, p = uleb(b, p)
                imm = (a, c)
        elif op in (253, 254, 251):
            raise ValueError('unsupported: 0x%X (SIMDthreadGC)' % op)
        out.append((op, imm))
    return out

def parse(b):
    assert b[:8] == b'\x00asm\x01\x00\x00\x00', 'unsupported: wasm'
    m = Mod()
    m.types, m.imports, m.funcs, m.tables, m.mems, m.globals, m.exports = ([], [], [], [], [], [], {})
    m.elems, m.codes, m.datas, m.start, m.sections, m.unsupported = ([], [], [], None, [], [])
    p = 8
    while p < len(b):
        sid = b[p]
        p += 1
        n, p = uleb(b, p)
        e = p + n
        q = p
        m.sections.append((sid, n))
        if sid == 1:
            c, q = uleb(b, q)
            for _ in range(c):
                assert b[q] == 96
                q += 1
                k, q = uleb(b, q)
                ps = [VT[x] for x in b[q:q + k]]
                q += k
                k, q = uleb(b, q)
                rs = [VT[x] for x in b[q:q + k]]
                q += k
                m.types.append((ps, rs))
        elif sid == 2:
            c, q = uleb(b, q)
            for _ in range(c):
                k, q = uleb(b, q)
                mod = bytes(b[q:q + k]).decode()
                q += k
                k, q = uleb(b, q)
                nm = bytes(b[q:q + k]).decode()
                q += k
                kind = b[q]
                q += 1
                if kind == 0:
                    t, q = uleb(b, q)
                    m.imports.append((mod, nm, 'func', t))
                elif kind == 1:
                    q += 1
                    lim, q = _limits(b, q)
                    m.imports.append((mod, nm, 'table', lim))
                elif kind == 2:
                    lim, q = _limits(b, q)
                    m.imports.append((mod, nm, 'memory', lim))
                else:
                    q += 2
                    m.imports.append((mod, nm, 'global', None))
        elif sid == 3:
            c, q = uleb(b, q)
            for _ in range(c):
                t, q = uleb(b, q)
                m.funcs.append(t)
        elif sid == 4:
            c, q = uleb(b, q)
            for _ in range(c):
                q += 1
                lim, q = _limits(b, q)
                m.tables.append(lim)
        elif sid == 5:
            c, q = uleb(b, q)
            for _ in range(c):
                lim, q = _limits(b, q)
                m.mems.append(lim)
        elif sid == 6:
            c, q = uleb(b, q)
            for _ in range(c):
                vt = VT[b[q]]
                mut = b[q + 1]
                v, q = _constexpr(b, q + 2)
                m.globals.append((vt, mut, v))
        elif sid == 7:
            c, q = uleb(b, q)
            for _ in range(c):
                k, q = uleb(b, q)
                nm = bytes(b[q:q + k]).decode()
                q += k
                kind = b[q]
                idx, q = uleb(b, q + 1)
                m.exports[nm] = (('func', 'table', 'memory', 'global')[kind], idx)
        elif sid == 8:
            m.start, q = uleb(b, q)
        elif sid == 9:
            c, q = uleb(b, q)
            for _ in range(c):
                fl, q = uleb(b, q)
                if fl != 0:
                    m.unsupported.append('unsupported: element %d' % fl)
                    break
                off, q = _constexpr(b, q)
                k, q = uleb(b, q)
                fs = []
                for _j in range(k):
                    f, q = uleb(b, q)
                    fs.append(f)
                m.elems.append((off, fs))
        elif sid == 10:
            c, q = uleb(b, q)
            for _ in range(c):
                sz, q = uleb(b, q)
                fe = q + sz
                k, q = uleb(b, q)
                locs = []
                for _j in range(k):
                    cnt, q = uleb(b, q)
                    locs += [VT[b[q]]] * cnt
                    q += 1
                m.codes.append((locs, decode_body(b, q, fe, m.types), sz))
                q = fe
        elif sid == 11:
            c, q = uleb(b, q)
            for _ in range(c):
                fl, q = uleb(b, q)
                off = None
                if fl == 2:
                    _mi, q = uleb(b, q)
                if fl in (0, 2):
                    off, q = _constexpr(b, q)
                k, q = uleb(b, q)
                m.datas.append((off, bytes(b[q:q + k])))
                q += k
        p = e
    m.nimp = sum((1 for i in m.imports if i[2] == 'func'))
    return m
OPS = {1: ('JMP', 'H'), 2: ('JZ', 'H'), 3: ('JNZ', 'H'), 4: ('RESP', ''), 5: ('RESPDB', ''), 6: ('PUSH', 'I'), 7: ('DROP', ''), 8: ('DUP', ''), 9: ('SWAP', ''), 10: ('LGET', 'B'), 11: ('LSET', 'B'), 12: ('ADD', ''), 13: ('SUB', ''), 14: ('MUL', ''), 15: ('DIVU', ''), 16: ('REMU', ''), 17: ('AND', ''), 18: ('OR', ''), 19: ('XOR', ''), 20: ('SHL', ''), 21: ('SHRU', ''), 22: ('ROTR', ''), 23: ('EQ', ''), 24: ('LTU', ''), 25: ('EQZ', ''), 26: ('LD8', 'I'), 27: ('LD32', 'I'), 28: ('ST8', 'I'), 29: ('ST32', 'I'), 34: ('CPY', ''), 35: ('MEQ', ''), 40: ('PROC', 'BB'), 41: ('PCALL', 'H'), 42: ('PRET', '')}
BASE_NAMES = {v[0] for v in OPS.values()}
XOPS = {48: ('SHRS', ''), 49: ('DIVS', ''), 50: ('REMS', ''), 51: ('CLZ', ''), 52: ('CTZ', ''), 53: ('POPCNT', ''), 56: ('LD64', 'I'), 57: ('ST64', 'I'), 58: ('PUSH64', 'Q'), 59: ('WRAP', ''), 60: ('EXTS', ''), 64: ('ADD64', ''), 65: ('SUB64', ''), 66: ('MUL64', ''), 67: ('SHL64', ''), 68: ('SHRU64', ''), 69: ('SHRS64', ''), 70: ('ROTR64', ''), 71: ('ROTL64', ''), 72: ('DIVS64', ''), 73: ('REMS64', ''), 74: ('CLZ64', ''), 75: ('CTZ64', ''), 76: ('POPCNT64', ''), 77: ('EXT8S64', ''), 78: ('EXT16S64', ''), 80: ('CALLI', 'H'), 81: ('TRAP', ''), 82: ('MSIZE', ''), 83: ('MGROW', ''), 84: ('FILL', ''), 85: ('MOVE', '')}
OPS.update(XOPS)
CODE = {v[0]: k for k, v in OPS.items()}
SIZE = {'': 0, 'B': 1, 'H': 2, 'I': 4, 'BB': 2, 'Q': 8}
K = 2147483648
K64 = 1 << 63
_LTS = [('PUSH', K), ('XOR', None), ('SWAP', None), ('PUSH', K), ('XOR', None), ('SWAP', None), ('LTU', None)]
_GTS = [('PUSH', K), ('XOR', None), ('SWAP', None), ('PUSH', K), ('XOR', None), ('LTU', None)]
_LTS64 = [('PUSH64', K64), ('XOR', None), ('SWAP', None), ('PUSH64', K64), ('XOR', None), ('SWAP', None), ('LTU', None)]
_GTS64 = [('PUSH64', K64), ('XOR', None), ('SWAP', None), ('PUSH64', K64), ('XOR', None), ('LTU', None)]
_EZ = [('EQZ', None)]

def _one(n):
    return [(n, None)]

def _sx(mask, bit):
    return [('PUSH', mask), ('AND', None), ('PUSH', bit), ('XOR', None), ('PUSH', bit), ('SUB', None)]
SIMPLE = {69: (_EZ, 0), 70: (_one('EQ'), -1), 71: (_one('EQ') + _EZ, -1), 72: (_LTS, -1), 73: (_one('LTU'), -1), 74: (_GTS, -1), 75: ([('SWAP', None), ('LTU', None)], -1), 76: (_GTS + _EZ, -1), 77: ([('SWAP', None), ('LTU', None)] + _EZ, -1), 78: (_LTS + _EZ, -1), 79: (_one('LTU') + _EZ, -1), 80: (_EZ, 0), 81: (_one('EQ'), -1), 82: (_one('EQ') + _EZ, -1), 83: (_LTS64, -1), 84: (_one('LTU'), -1), 85: (_GTS64, -1), 86: ([('SWAP', None), ('LTU', None)], -1), 87: (_GTS64 + _EZ, -1), 88: ([('SWAP', None), ('LTU', None)] + _EZ, -1), 89: (_LTS64 + _EZ, -1), 90: (_one('LTU') + _EZ, -1), 103: (_one('CLZ'), 0), 104: (_one('CTZ'), 0), 105: (_one('POPCNT'), 0), 106: (_one('ADD'), -1), 107: (_one('SUB'), -1), 108: (_one('MUL'), -1), 109: (_one('DIVS'), -1), 110: (_one('DIVU'), -1), 111: (_one('REMS'), -1), 112: (_one('REMU'), -1), 113: (_one('AND'), -1), 114: (_one('OR'), -1), 115: (_one('XOR'), -1), 116: (_one('SHL'), -1), 117: (_one('SHRS'), -1), 118: (_one('SHRU'), -1), 119: ([('PUSH', 0), ('SWAP', None), ('SUB', None), ('ROTR', None)], -1), 120: (_one('ROTR'), -1), 121: (_one('CLZ64'), 0), 122: (_one('CTZ64'), 0), 123: (_one('POPCNT64'), 0), 124: (_one('ADD64'), -1), 125: (_one('SUB64'), -1), 126: (_one('MUL64'), -1), 127: (_one('DIVS64'), -1), 128: (_one('DIVU'), -1), 129: (_one('REMS64'), -1), 130: (_one('REMU'), -1), 131: (_one('AND'), -1), 132: (_one('OR'), -1), 133: (_one('XOR'), -1), 134: (_one('SHL64'), -1), 135: (_one('SHRS64'), -1), 136: (_one('SHRU64'), -1), 137: (_one('ROTL64'), -1), 138: (_one('ROTR64'), -1), 167: (_one('WRAP'), 0), 172: (_one('EXTS'), 0), 173: ([], 0), 192: (_sx(255, 128), 0), 193: (_sx(65535, 32768), 0), 194: (_one('EXT8S64'), 0), 195: (_one('EXT16S64'), 0), 196: (_one('EXTS'), 0)}
_B3_DIRECT = {1, 2, 3, 4, 5, 11, 12, 13, 14, 15, 16, 26, 27, 32, 33, 34, 35, 36, 65, 40, 44, 45, 46, 47, 54, 58, 59}

def classify(op):
    n = opname(op)
    if 'f32' in n or 'f64' in n:
        return ('NONE', 'unsupported: (f32f64 )')
    if op in _B3_DIRECT:
        return ('B3', '')
    if n.startswith('i64') or op == 167:
        return ('X', 'unsupported: 64 bit cell i64 LD64/ST64PUSH64')
    if op == 0:
        return ('X', 'unsupported: TRAP ()')
    if op == 17:
        return ('X', 'unsupported: CALLI ()')
    if op in (63, 64):
        return ('X', 'unsupported: MSIZEMGROW ( memory)')
    if op == 64522:
        return ('X', 'unsupported: MOVE (CPY 1 byte )')
    if op == 64523:
        return ('X', 'FILL')
    if op in SIMPLE:
        if all((x[0] in BASE_NAMES for x in SIMPLE[op][0])):
            return ('B3', '')
        return ('X', 'unsupported: (%s)' % '/'.join((x[0] for x in SIMPLE[op][0] if x[0] not in BASE_NAMES)))
    return ('NONE', 'unsupported: (%s)' % n)

class TStop(Exception):
    pass

def translate(m, di, G, simple=SIMPLE):
    ps, rs = m.types[m.funcs[di]]
    locs, body, _sz = m.codes[di]
    nin, nout = (len(ps), len(rs))
    nloc = nin + len(locs)
    t0 = nloc
    items = []

    def E(n, a=None):
        if n in ('LD8', 'LD32', 'LD64', 'ST8', 'ST32', 'ST64') and a > 4294967295 and (not (m.mems and m.mems[0][1] is not None and (m.mems[0][1] >= 65536))):
            a = 4294967295
        items.append((n, a))
    lab = [0]

    def newl():
        lab[0] += 1
        return lab[0]
    info = dict(nin=nin, nout=nout, nloc=nloc, scratch=0, calls=set(), calli=False, maxh=nin, wops=set(), floats='f32' in ps + rs + locs or 'f64' in ps + rs + locs)

    def unwind(arity, excess):
        if excess <= 0:
            return
        for k in range(arity):
            E('LSET', t0 + k)
        for _ in range(excess):
            E('DROP')
        for k in range(arity - 1, -1, -1):
            E('LGET', t0 + k)
        info['scratch'] = max(info['scratch'], arity)
    E('PROC', (nin, nout))
    for i in range(nin - 1, -1, -1):
        E('LSET', i)
    h = 0
    dead = False
    dd = 0
    ctrl = [dict(kind='func', h=0, np=0, nr=nout, end=newl(), reached=False)]

    def target(d):
        c = ctrl[-1 - d]
        if c['kind'] == 'loop':
            return (c['start'], c['np'], c['h'] + c['np'])
        c['reached'] = True
        return (c['end'], c['nr'], c['h'] + c['nr'])

    def gaddr(i):
        return 8 * i
    done = False
    for op, imm in body:
        if dead:
            if op in (2, 3, 4):
                dd += 1
                continue
            if op == 11:
                if dd:
                    dd -= 1
                    continue
            elif op == 5:
                if dd:
                    continue
            else:
                continue
        info['wops'].add(op)
        if op == 0:
            E('TRAP')
            dead = True
        elif op == 1:
            pass
        elif op == 2:
            ctrl.append(dict(kind='block', h=h - imm[0], np=imm[0], nr=imm[1], end=newl(), reached=False))
        elif op == 3:
            L = newl()
            E('@', L)
            ctrl.append(dict(kind='loop', h=h - imm[0], np=imm[0], nr=imm[1], start=L, end=None, reached=False))
        elif op == 4:
            h -= 1
            el = newl()
            E('JZ', ('L', el))
            ctrl.append(dict(kind='if', h=h - imm[0], np=imm[0], nr=imm[1], end=newl(), els=el, reached=False, has_else=False))
        elif op == 5:
            c = ctrl[-1]
            if not dead:
                E('JMP', ('L', c['end']))
                c['reached'] = True
            E('@', c['els'])
            c['has_else'] = True
            h = c['h'] + c['np']
            dead = False
        elif op == 11:
            c = ctrl.pop()
            live = not dead
            if c['kind'] == 'if' and (not c['has_else']):
                E('@', c['els'])
                live = True
            if c['kind'] != 'loop' and c['reached']:
                E('@', c['end'])
                live = True
            h = c['h'] + c['nr']
            dead = not live
            if c['kind'] == 'func':
                if live:
                    E('PRET')
                done = True
                break
        elif op == 12:
            L, ar, th = target(imm)
            unwind(ar, h - th)
            E('JMP', ('L', L))
            dead = True
        elif op == 13:
            h -= 1
            L, ar, th = target(imm)
            if h - th == 0:
                E('JNZ', ('L', L))
            else:
                s = newl()
                E('JZ', ('L', s))
                unwind(ar, h - th)
                E('JMP', ('L', L))
                E('@', s)
        elif op == 14:
            h -= 1
            tgts, tr = ([], [])
            for d in imm:
                L, ar, th = target(d)
                if h - th <= 0:
                    tgts.append(('L', L))
                else:
                    tl = newl()
                    tgts.append(('L', tl))
                    tr.append((tl, L, ar, h - th))
            E('JTAB', tgts)
            for tl, L, ar, ex in tr:
                E('@', tl)
                unwind(ar, ex)
                E('JMP', ('L', L))
            dead = True
        elif op == 15:
            unwind(nout, h - nout)
            E('PRET')
            dead = True
        elif op == 16:
            if imm < m.nimp:
                raise TStop('unsupported: import (%s.%s)' % (m.imports[imm][0], m.imports[imm][1]))
            t = m.types[m.funcs[imm - m.nimp]]
            E('PCALL', ('F', imm - m.nimp))
            info['calls'].add(imm - m.nimp)
            h += len(t[1]) - len(t[0])
        elif op == 17:
            t = m.types[imm]
            E('CALLI', imm)
            info['calli'] = True
            h += len(t[1]) - len(t[0]) - 1
        elif op == 26:
            E('DROP')
            h -= 1
        elif op == 27:
            a, b_ = (newl(), newl())
            E('JZ', ('L', a))
            E('DROP')
            E('JMP', ('L', b_))
            E('@', a)
            E('SWAP')
            E('DROP')
            E('@', b_)
            h -= 2
        elif op == 32:
            E('LGET', imm)
            h += 1
        elif op == 33:
            E('LSET', imm)
            h -= 1
        elif op == 34:
            E('DUP')
            E('LSET', imm)
        elif op == 35:
            E('PUSH', 0)
            E('LD64' if m.globals[imm][0] == 'i64' else 'LD32', gaddr(imm))
            h += 1
        elif op == 36:
            E('PUSH', 0)
            E('SWAP')
            E('ST64' if m.globals[imm][0] == 'i64' else 'ST32', gaddr(imm))
            h -= 1
        elif op in (40, 53):
            E('LD32', imm + G)
        elif op == 52:
            E('LD32', imm + G)
            E('EXTS')
        elif op == 41:
            E('LD64', imm + G)
        elif op in (45, 49):
            E('LD8', imm + G)
        elif op in (44, 48):
            E('LD8', imm + G)
            if op == 44:
                items.extend(_sx(255, 128))
            else:
                E('EXT8S64')
        elif op in (46, 47, 50, 51):
            E('DUP')
            E('LD8', imm + G)
            E('SWAP')
            E('LD8', imm + G + 1)
            E('PUSH', 8)
            E('SHL')
            E('OR')
            if op == 46:
                items.extend(_sx(65535, 32768))
            elif op == 50:
                E('EXT16S64')
        elif op == 54:
            E('ST32', imm + G)
            h -= 2
        elif op == 62:
            E('WRAP')
            E('ST32', imm + G)
            h -= 2
        elif op == 55:
            E('ST64', imm + G)
            h -= 2
        elif op in (58, 60):
            E('ST8', imm + G)
            h -= 2
        elif op in (59, 61):
            E('LSET', t0)
            E('DUP')
            E('LGET', t0)
            E('PUSH', 8)
            E('SHRU')
            E('ST8', imm + G + 1)
            E('LGET', t0)
            E('ST8', imm + G)
            info['scratch'] = max(info['scratch'], 1)
            h -= 2
        elif op == 65:
            E('PUSH', imm)
            h += 1
        elif op == 66:
            E('PUSH64', imm)
            h += 1
        elif op == 63:
            E('MSIZE')
            h += 1
        elif op == 64:
            E('MGROW')
        elif op == 64522:
            E('MOVE')
            h -= 3
        elif op == 64523:
            E('FILL')
            h -= 3
        elif op in simple:
            seq, dh = simple[op]
            items.extend(seq)
            h += dh
        else:
            raise TStop(classify(op)[1])
        if h + 3 > info['maxh']:
            info['maxh'] = h + 3
    if not done:
        raise TStop('unsupported: ')
    if nloc + info['scratch'] > FRAME_SLOTS:
        raise TStop('unsupported: 256')
    info['items'] = items
    info['bytes'] = sum((_isize(n, _a) for n, _a in items if n != '@'))
    info['xops'] = sorted({n for n, _a in items if n != '@' and n not in BASE_NAMES})
    return info
MAIN_STUB = [('PUSH', 500), ('PUSH', 0), ('PUSH', 0), ('RESP', None)]

def assemble(m, trs, order, G, pages, main=None, ver=344, region=None, data_override=None):
    OPS[4] = ('RESP', '')
    seq = [(None, n, a) for n, a in main or MAIN_STUB]
    for di in order:
        seq += [(di, n, a) for n, a in trs[di]['items']]
    pc = 0
    labels, fstart = ({}, {})
    for di, n, a in seq:
        if n == '@':
            labels[di, a] = pc
            continue
        if n == 'PROC':
            fstart[di] = pc
        pc += _isize(n, a)
    if False:
        raise TStop('unsupported: 65,536 byte (%d byte)' % pc)
    code = bytearray()
    for di, n, a in seq:
        if n == '@':
            continue
        fmt = OPS[CODE[n]][1]
        code.append(CODE[n])
        if n == 'JTAB':
            code += struct.pack('<H', len(a)) + b''.join((struct.pack('<I', labels[di, x[1]]) for x in a))
            continue
        if isinstance(a, tuple) and a and (a[0] == 'L'):
            a = labels[di, a[1]]
        elif isinstance(a, tuple) and a and (a[0] == 'F'):
            a = fstart[a[1]]
        if fmt == 'BB':
            code += struct.pack('<BB', *a)
        elif fmt:
            code += struct.pack('<' + fmt, a)
    end = G
    for off, d in m.datas:
        if off is not None:
            end = max(end, G + off + len(d))
    data = bytearray(end)
    for i, (vt, _mut, v) in enumerate(m.globals):
        data[8 * i:8 * i + 8] = struct.pack('<Q', v if isinstance(v, int) else 0)
    for off, d in m.datas:
        if off is not None:
            data[G + off:G + off + len(d)] = d
    region = region or G + pages * 65536
    if data_override is not None:
        data = bytearray(data_override)
    head = b'BLEX' + struct.pack('<HH', ver, 0) + struct.pack('<IIII', 1, region, len(code), len(data))
    body = bytes(code) + bytes(data)
    sha = hashlib.sha256(head + b'\x00' * 32 + body).digest()
    table = []
    for off, fs in m.elems:
        while len(table) < off + len(fs):
            table.append(None)
        for j, f in enumerate(fs):
            di = f - m.nimp
            table[off + j] = (fstart.get(di), m.types[m.funcs[di]]) if di >= 0 else None
    return dict(binary=head + sha + body, fstart=fstart, table=table, types=m.types, G=G, pages=pages, ncode=len(code), ndata=len(data), region=region)

class XStop(Exception):

    def __init__(self, code):
        self.code = code

def _s32(x):
    return x - (1 << 32) if x & 2147483648 else x

def _s64(x):
    return x - (1 << 64) if x >> 63 else x

def _divu(x, y):
    if y == 0:
        raise XStop(106)
    return x // y

def _remu(x, y):
    if y == 0:
        raise XStop(106)
    return x % y

def _mkdivs(sg, bits):
    mask = (1 << bits) - 1

    def f(x, y):
        sx, sy = (sg(x), sg(y))
        if sy == 0:
            raise XStop(106)
        if sx == -(1 << bits - 1) and sy == -1:
            raise XStop(112)
        q = abs(sx) // abs(sy)
        return (-q if (sx < 0) != (sy < 0) else q) & mask
    return f

def _mkrems(sg, bits):
    mask = (1 << bits) - 1

    def f(x, y):
        sx, sy = (sg(x), sg(y))
        if sy == 0:
            raise XStop(106)
        r = abs(sx) % abs(sy)
        return (-r if sx < 0 else r) & mask
    return f

def _rotr32(x, y):
    s = y & 31
    return (x >> s | x << 32 - s) & M32

def _rotr64(x, y):
    s = y & 63
    return (x >> s | x << 64 - s) & M64

def _rotl64(x, y):
    s = y & 63
    return (x << s | x >> 64 - s) & M64

def _clz(bits):

    def _fn1(x):
        return bits - x.bit_length()
    return _fn1

def _ctz(bits):

    def _fn2(x):
        return bits if x == 0 else (x & -x).bit_length() - 1
    return _fn2

def _fn3(x, y):
    return x + y & M32

def _fn4(x, y):
    return x - y & M32

def _fn5(x, y):
    return x * y & M32

def _fn6(x, y):
    return x & y

def _fn7(x, y):
    return x | y

def _fn8(x, y):
    return x ^ y

def _fn9(x, y):
    return x << (y & 31) & M32

def _fn10(x, y):
    return x >> (y & 31)

def _fn11(x, y):
    return 1 if x == y else 0

def _fn12(x, y):
    return 1 if x < y else 0

def _fn13(x, y):
    return _s32(x) >> (y & 31) & M32

def _fn14(x, y):
    return x + y & M64

def _fn15(x, y):
    return x - y & M64

def _fn16(x, y):
    return x * y & M64

def _fn17(x, y):
    return x << (y & 63) & M64

def _fn18(x, y):
    return x >> (y & 63)

def _fn19(x, y):
    return _s64(x) >> (y & 63) & M64
BIN = {12: _fn3, 13: _fn4, 14: _fn5, 15: _divu, 16: _remu, 17: _fn6, 18: _fn7, 19: _fn8, 20: _fn9, 21: _fn10, 22: _rotr32, 23: _fn11, 24: _fn12, 48: _fn13, 49: _mkdivs(_s32, 32), 50: _mkrems(_s32, 32), 64: _fn14, 65: _fn15, 66: _fn16, 67: _fn17, 68: _fn18, 69: _fn19, 70: _rotr64, 71: _rotl64, 72: _mkdivs(_s64, 64), 73: _mkrems(_s64, 64)}

def _fn20(x):
    return 1 if x == 0 else 0

def _fn21(x):
    return bin(x).count('1')

def _fn22(x):
    return x & M32

def _fn23(x):
    return _s32(x & M32) & M64

def _fn24(x):
    return bin(x).count('1')

def _fn25(x):
    return (x & 255 ^ 128) - 128 & M64

def _fn26(x):
    return (x & 65535 ^ 32768) - 32768 & M64
UN = {25: _fn20, 51: _clz(32), 52: _ctz(32), 53: _fn21, 59: _fn22, 60: _fn23, 74: _clz(64), 75: _ctz(64), 76: _fn24, 77: _fn25, 78: _fn26}

def predecode(code):
    tab, pc = ({}, 0)
    while pc < len(code):
        op = code[pc]
        name, fmt = OPS[op]
        if fmt == 'BB':
            a = (code[pc + 1], code[pc + 2])
        elif fmt:
            a = struct.unpack_from('<' + fmt, code, pc + 1)[0]
        else:
            a = None
        ln = 1 + SIZE[fmt]
        if name == 'JTAB':
            cnt = struct.unpack_from('<H', code, pc + 1)[0]
            a = struct.unpack_from('<%dI' % cnt, code, pc + 3)
            ln = 3 + 4 * cnt
        tab[pc] = (op, a, ln)
        pc += ln
    return tab

class XVM:
    MAXPAGES = 64

    def __init__(self, asm):
        b = asm['binary']
        assert b[:4] == b'BLEX'
        _mid, self.region, clen, dlen = struct.unpack_from('<IIII', b, 8)
        self.code = b[56:56 + clen]
        self.ins = predecode(self.code)
        self.mem = bytearray(self.region)
        self.mem[0:dlen] = b[56 + clen:56 + clen + dlen]
        self.G, self.pages, self.table = (asm['G'], asm['pages'], asm['table'])
        self.types = asm['types']
        self.fuel_used = 0
        self.max_frames = 0
        self.max_stack = 0
        self.cover = None

    def call(self, pc, args, fuel=400000000):
        img, mem, G = (self.ins, self.mem, self.G)
        op, a, ln = img[pc]
        assert op == 40 and a[0] == len(args), 'unsupported: '
        st = list(args)
        loc = [0] * FRAME_SLOTS
        calls = []
        nout_cur = a[1]
        pc += ln
        left = fuel
        BIN_, UN_ = (BIN, UN)
        cover = self.cover
        try:
            while True:
                left -= 1
                if left < 0:
                    raise XStop(101)
                op, a, ln = img[pc]
                if cover is not None:
                    cover.add(pc)
                if op == 10:
                    st.append(loc[a])
                elif op == 11:
                    loc[a] = st.pop()
                elif op == 6 or op == 58:
                    st.append(a)
                elif op in BIN_:
                    y = st.pop()
                    st[-1] = BIN_[op](st[-1], y)
                elif op == 27:
                    ea = st[-1] + a
                    if ea + 4 > len(mem):
                        raise XStop(102)
                    st[-1] = int.from_bytes(mem[ea:ea + 4], 'little')
                elif op == 29:
                    val = st.pop()
                    ea = st.pop() + a
                    if ea + 4 > len(mem):
                        raise XStop(102)
                    mem[ea:ea + 4] = struct.pack('<I', val)
                elif op == 8:
                    st.append(st[-1])
                elif op == 9:
                    st[-1], st[-2] = (st[-2], st[-1])
                elif op == 7:
                    st.pop()
                elif op == 1:
                    pc = a
                    continue
                elif op == 2:
                    if st.pop() == 0:
                        pc = a
                        continue
                elif op == 3:
                    if st.pop() != 0:
                        pc = a
                        continue
                elif op in UN_:
                    st[-1] = UN_[op](st[-1])
                elif op == 26:
                    ea = st[-1] + a
                    if ea >= len(mem):
                        raise XStop(102)
                    st[-1] = mem[ea]
                elif op == 28:
                    val = st.pop()
                    ea = st.pop() + a
                    if ea >= len(mem):
                        raise XStop(102)
                    mem[ea] = val & 255
                elif op == 56:
                    ea = st[-1] + a
                    if ea + 8 > len(mem):
                        raise XStop(102)
                    st[-1] = int.from_bytes(mem[ea:ea + 8], 'little')
                elif op == 57:
                    val = st.pop()
                    ea = st.pop() + a
                    if ea + 8 > len(mem):
                        raise XStop(102)
                    mem[ea:ea + 8] = struct.pack('<Q', val)
                elif op == 40:
                    pass
                elif op == 41 or op == 80:
                    if op == 41:
                        tpc = a
                    else:
                        i = st.pop()
                        if i >= len(self.table) or self.table[i] is None or self.table[i][0] is None:
                            raise XStop(113)
                        tpc, ft = self.table[i]
                        if ft != self.types[a]:
                            raise XStop(114)
                    nin, nout = img[tpc][1]
                    if len(calls) + 2 > self.max_frames:
                        self.max_frames = len(calls) + 2
                    if len(calls) >= self.MAXDEPTH:
                        raise XStop(110)
                    args_ = st[len(st) - nin:] if nin else []
                    if nin:
                        del st[len(st) - nin:]
                    calls.append((pc + ln, loc, st, nout_cur))
                    pc, loc, st, nout_cur = (tpc, [0] * FRAME_SLOTS, args_, nout)
                    continue
                elif op == 42:
                    vals = st[len(st) - nout_cur:] if nout_cur else []
                    if not calls:
                        self.fuel_used += fuel - left
                        return vals
                    pc, loc, st, nout_cur = calls.pop()
                    st.extend(vals)
                    continue
                elif op == 81:
                    raise XStop(115)
                elif op == 82:
                    st.append(self.pages)
                elif op == 83:
                    n = st[-1]
                    if self.pages + n > self.MAXPAGES:
                        st[-1] = M32
                    else:
                        st[-1] = self.pages
                        self.pages += n
                        mem.extend(bytes(n * 65536))
                elif op == 84:
                    n = st.pop()
                    v = st.pop()
                    d = st.pop() + G
                    if d + n > len(mem):
                        raise XStop(102)
                    mem[d:d + n] = bytes([v & 255]) * n
                elif op == 85:
                    n = st.pop()
                    s = st.pop() + G
                    d = st.pop() + G
                    if d + n > len(mem) or s + n > len(mem):
                        raise XStop(102)
                    mem[d:d + n] = mem[s:s + n]
                elif op == 92:
                    i_ = st.pop()
                    pc = a[i_] if i_ < len(a) - 1 else a[-1]
                    continue
                elif op == 86:
                    nin_, nout_ = self.host_sig[a]
                    args_ = st[len(st) - nin_:] if nin_ else []
                    if nin_:
                        del st[len(st) - nin_:]
                    st.extend(self.host(a, args_))
                else:
                    raise XStop(105)
                pc += ln
        except XStop:
            self.fuel_used += fuel - left
            raise
S64 = 1 << 63
S32 = 1 << 31
NEGNAN = 18444492273895866368

def d2b(x):
    return struct.unpack('<Q', struct.pack('<d', x))[0]

def b2d(b):
    return struct.unpack('<d', struct.pack('<Q', b & M64))[0]

def f2b(x):
    try:
        return struct.unpack('<I', struct.pack('<f', x))[0]
    except OverflowError:
        return 4286578688 if x < 0 else 2139095040

def b2f(b):
    return struct.unpack('<f', struct.pack('<I', b & M32))[0]

def _nan():
    return b2d(NEGNAN)

def fdiv(x, y):
    try:
        return x / y
    except ZeroDivisionError:
        if x != x:
            return x
        if x == 0:
            return _nan()
        return math.copysign(math.inf, x) * math.copysign(1.0, y)

def _quiet(t, v):
    if t == 'f64':
        return v | 1 << 51 if v & 9218868437227405312 == 9218868437227405312 and v & 4503599627370495 else v
    return v | 1 << 22 if v & 2139095040 == 2139095040 and v & 8388607 else v

def fsqrt(x):
    if x != x:
        return x
    if x < 0:
        return _nan()
    return math.sqrt(x)

def fmin(x, y):
    if y != y:
        return y
    if x != x:
        return x
    if x == y:
        return x if math.copysign(1.0, x) < 0 else y
    return x if x < y else y

def fmax(x, y):
    if y != y:
        return y
    if x != x:
        return x
    if x == y:
        return y if math.copysign(1.0, x) < 0 else x
    return x if x > y else y

def _rnd(f):

    def g(x):
        if x != x or math.isinf(x):
            return x
        r = float(f(x))
        return math.copysign(r, x) if r == 0 else r
    return g
FUN1 = {'ceil': _rnd(math.ceil), 'floor': _rnd(math.floor), 'trunc': _rnd(math.trunc), 'nearest': _rnd(round), 'sqrt': fsqrt}

def _fn27(x, y):
    return x + y

def _fn28(x, y):
    return x - y

def _fn29(x, y):
    return x * y
FUN2 = {'add': _fn27, 'sub': _fn28, 'mul': _fn29, 'div': fdiv, 'min': fmin, 'max': fmax}

def _fn30(x, y):
    return x == y

def _fn31(x, y):
    return x != y

def _fn32(x, y):
    return x < y

def _fn33(x, y):
    return x > y

def _fn34(x, y):
    return x <= y

def _fn35(x, y):
    return x >= y
CMP = {'eq': _fn30, 'ne': _fn31, 'lt': _fn32, 'gt': _fn33, 'le': _fn34, 'ge': _fn35}

def i2f32(n):
    s = n < 0
    n = abs(n)
    if n.bit_length() > 53:
        sh = n.bit_length() - 53
        n2 = n >> sh | (1 if n & (1 << sh) - 1 else 0)
        x = float(n2) * 2.0 ** sh
    else:
        x = float(n)
    return f2b(-x if s else x)

def _sg(bits):

    def _fn36(v):
        return v - (1 << bits) if v >> bits - 1 else v
    return _fn36

def impl(nm):
    t, o = nm.split('.')
    if t in ('f32', 'f64'):
        fb, bf, sgn = (f2b, b2f, S32) if t == 'f32' else (d2b, b2d, S64)
        if o in CMP:
            f = CMP[o]

            def _fn37(a, b):
                return 1 if f(bf(a), bf(b)) else 0
            return (_fn37, 2)
        if o == 'abs':

            def _fn38(a):
                return a & sgn - 1
            return (_fn38, 1)
        if o == 'neg':

            def _fn39(a):
                return a ^ sgn
            return (_fn39, 1)
        if o == 'copysign':

            def _fn40(a, b):
                return a & sgn - 1 | b & sgn
            return (_fn40, 2)
        if o in FUN1:
            f = FUN1[o]

            def _fn41(a):
                return _quiet(t, fb(f(bf(a))))
            return (_fn41, 1)
        if o in FUN2:
            f = FUN2[o]

            def _fn42(a, b):
                return _quiet(t, fb(f(bf(a), bf(b))))
            return (_fn42, 2)
        if o.startswith('convert_'):
            ib = 32 if 'i32' in o else 64

            def _fn43(v):
                return v
            sg = _sg(ib) if o.endswith('_s') else _fn43
            mk = (1 << ib) - 1
            if t == 'f32':

                def _fn44(a):
                    return i2f32(sg(a & mk))
                return (_fn44, 1)

            def _fn45(a):
                return d2b(float(sg(a & mk)))
            return (_fn45, 1)
        if o == 'demote_f64':

            def _fn46(a):
                return _quiet('f32', f2b(b2d(a)))
            return (_fn46, 1)
        if o == 'promote_f32':

            def _fn47(a):
                return _quiet('f64', d2b(b2f(a)))
            return (_fn47, 1)
    if t in ('i32', 'i64') and o.startswith('trunc_'):
        bits = 32 if t == 'i32' else 64
        sat = '_sat_' in o
        bf = b2f if 'f32' in o else b2d
        signed = o.endswith('_s')
        lo, hi = (-(1 << bits - 1), (1 << bits - 1) - 1) if signed else (0, (1 << bits) - 1)
        mk = (1 << bits) - 1

        def f(a):
            x = bf(a)
            if x != x:
                if sat:
                    return 0
                raise XStop(116)
            if math.isinf(x):
                if sat:
                    return (lo if x < 0 else hi) & mk
                raise XStop(117)
            v = math.trunc(x)
            if v < lo or v > hi:
                if sat:
                    return (lo if v < lo else hi) & mk
                raise XStop(117)
            return v & mk
        return (f, 1)
    raise KeyError(nm)
FL = list(range(91, 103)) + list(range(139, 167)) + [168, 169, 170, 171] + list(range(174, 188)) + list(range(64512, 64520))
from .tables import LIMITS
FRAME_SLOTS = LIMITS['frame_slots']
for _c in (1, 2, 3, 41):
    OPS[_c] = (OPS[_c][0], 'I')
OPS[10] = ('LGET', 'H')
OPS[11] = ('LSET', 'H')
OPS[86] = ('HOST', 'H')
OPS[87] = ('EXTU', '')
OPS[88] = ('CAST_F32', '')
OPS[89] = ('CAST_F64', '')
OPS[90] = ('BITS_F32', '')
OPS[91] = ('BITS_F64', '')
OPS[92] = ('JTAB', '')

def _isize(n, a):
    if n == 'JTAB':
        return 3 + 4 * len(a)
    return 1 + SIZE[OPS[CODE[n]][1]]

def _ident(x):
    return x

def _low32(x):
    return x & M32
UN[87] = _low32
for _c in (88, 89, 90, 91):
    UN[_c] = _ident
SIMPLE4 = dict(SIMPLE)
FLOAT_OPS = {}
for _i, _w in enumerate(FL):
    _code = 96 + _i
    _bn = 'X_' + NAMES[_w].replace('.', '_').upper()
    OPS[_code] = (_bn, '')
    _fn, _ar = impl(NAMES[_w])
    (BIN if _ar == 2 else UN)[_code] = _fn
    SIMPLE4[_w] = ([(_bn, None)], -1 if _ar == 2 else 0)
    FLOAT_OPS[_bn] = (NAMES[_w], _ar)
CODE = {v[0]: k for k, v in OPS.items()}
