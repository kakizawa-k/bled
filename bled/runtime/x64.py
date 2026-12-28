# x64.py -- 自分で持つ x86-64 の命令の符号化の表 + PE32+ (Windows の実行 file) を bytes で組む部品。
# 既製の assembler / library は使っていない。opcode は自分の知識で書いた (表は下の OPC_*)。
# 出力 = bytes だけ。compiler・assembler・linker は通らない。
import struct

RAX, RCX, RDX, RBX, RSP, RBP, RSI, RDI, R8, R9, R10, R11, R12, R13, R14, R15 = range(16)

# ALU の「番号」 (opcode = 番号*8 + 1 が r/m,r の向き、番号*8 + 3 が r,r/m の向き。81/83 の /digit も同じ番号)
ADD, OR, AND, SUB, XOR, CMP = 0, 1, 4, 5, 6, 7
# shift の /digit
ROL, ROR, SHL, SHR, SAR = 0, 1, 4, 5, 7
# 条件 (0F 80+cc / 0F 90+cc)
CC = dict(o=0, no=1, b=2, ae=3, e=4, ne=5, be=6, a=7, s=8, ns=9, p=10, np=11, l=12, ge=13, le=14, g=15)


class Mem:
    def __init__(self, base=None, disp=0, index=None, scale=1, label=None):
        self.base, self.disp, self.index, self.scale, self.label = base, disp, index, scale, label


def M(base, disp=0, index=None, scale=1):
    return Mem(base=base, disp=disp, index=index, scale=scale)


def RIP(label, addend=0):
    return Mem(label=label, disp=addend)


class Asm:
    def __init__(self):
        self.b = bytearray()
        self.labels = {}      # 名前 -> code 内 offset
        self.fix = []         # (pos, 名前, 命令の終わり offset, 'rel32')
        self.ninstr = 0
        self._n = 0
        self.trace = []       # (offset, 長さ, 文字) 命令ごとの出どころ

    # ---- 基本 ----
    def new(self, stem):
        self._n += 1
        return '%s_%d' % (stem, self._n)

    def label(self, name):
        assert name not in self.labels, name
        self.labels[name] = len(self.b)
        self.trace.append((len(self.b), 0, 'label ' + name))

    def _inst(self, opc, reg, rm, w=0, imm=b'', pfx=b'', force_rex=False):
        """opc: opcode の bytes。reg: ModRM.reg (0..15)。rm: 整数 (register) か Mem。"""
        rex = 0x40 | (w << 3) | ((reg >> 3) << 2)
        tail = bytearray()
        rip_fix = None
        if isinstance(rm, Mem):
            m = rm
            if m.label is not None:
                tail.append(((reg & 7) << 3) | 0b101)
                rip_fix = len(tail)
                tail += struct.pack('<i', 0)
            else:
                base, idx = m.base, m.index
                if idx is not None:
                    assert idx != RSP
                    rex |= ((idx >> 3) << 1)
                rex |= (base >> 3)
                d = m.disp
                if d == 0 and (base & 7) != 5:
                    mod = 0
                elif -128 <= d <= 127:
                    mod = 1
                else:
                    mod = 2
                need_sib = (idx is not None) or ((base & 7) == 4)
                if need_sib:
                    sc = {1: 0, 2: 1, 4: 2, 8: 3}[m.scale]
                    ix = (idx & 7) if idx is not None else 4
                    tail.append((mod << 6) | ((reg & 7) << 3) | 0b100)
                    tail.append((sc << 6) | (ix << 3) | (base & 7))
                else:
                    tail.append((mod << 6) | ((reg & 7) << 3) | (base & 7))
                if mod == 1:
                    tail += struct.pack('<b', d)
                elif mod == 2:
                    tail += struct.pack('<i', d)
        else:
            rex |= (rm >> 3)
            tail.append(0xC0 | ((reg & 7) << 3) | (rm & 7))
        out = bytearray(pfx)
        if rex != 0x40 or force_rex:
            out.append(rex)
        out += opc
        base_len = len(self.b) + len(out)
        out += tail
        out += imm
        if rip_fix is not None:
            pos = base_len + rip_fix
            end = len(self.b) + len(out)
            self.fix.append((pos, rm.label, end, rm.disp))
        self.b += out
        self.ninstr += 1

    # ---- mov ----
    def mov_rr(self, dst, src, w=1):          # 89 /r  (r/m <- r)
        self._inst(b'\x89', src, dst, w)

    def mov_rm(self, dst, mem, w=1):          # 8B /r  (r <- r/m)
        self._inst(b'\x8B', dst, mem, w)

    def mov_mr(self, mem, src, w=1):          # 89 /r
        self._inst(b'\x89', src, mem, w)

    def mov_ri32(self, dst, imm):             # B8+r id  (32 bit 即値・上位は 0 になる)
        out = bytearray()
        if dst >= 8:
            out.append(0x41)
        out.append(0xB8 + (dst & 7))
        out += struct.pack('<I', imm & 0xFFFFFFFF)
        self.b += out
        self.ninstr += 1

    def mov_ri64(self, dst, imm):             # REX.W B8+r io
        out = bytearray([0x48 | (1 if dst >= 8 else 0), 0xB8 + (dst & 7)])
        out += struct.pack('<Q', imm & 0xFFFFFFFFFFFFFFFF)
        self.b += out
        self.ninstr += 1

    def mov_mi32(self, mem, imm, w=1):        # C7 /0 id  (w=1 は符号拡張)
        self._inst(b'\xC7', 0, mem, w, struct.pack('<i', imm if imm < 0x80000000 else imm - (1 << 32)))

    def mov_mi8(self, mem, imm):              # C6 /0 ib
        self._inst(b'\xC6', 0, mem, 0, struct.pack('<B', imm))

    def mov_mr8(self, mem, src):              # 88 /r  (src は al/cl/dl/bl だけ使う)
        assert src < 4
        self._inst(b'\x88', src, mem, 0)

    def movzx_rm8(self, dst, mem):            # 0F B6 /r
        self._inst(b'\x0F\xB6', dst, mem, 0)

    def lea(self, dst, mem, w=1):             # 8D /r
        self._inst(b'\x8D', dst, mem, w)

    # ---- ALU ----
    def alu_rr(self, op, dst, src, w=1):      # op r/m, r
        self._inst(bytes([op * 8 + 1]), src, dst, w)

    def alu_rm(self, op, dst, mem, w=1):      # op r, r/m
        self._inst(bytes([op * 8 + 3]), dst, mem, w)

    def alu_mr(self, op, mem, src, w=1):      # op r/m, r
        self._inst(bytes([op * 8 + 1]), src, mem, w)

    def alu_ri(self, op, dst, imm, w=1):      # 83 /op ib か 81 /op id  (dst は register か Mem)
        if -128 <= imm <= 127:
            self._inst(b'\x83', op, dst, w, struct.pack('<b', imm))
        else:
            self._inst(b'\x81', op, dst, w, struct.pack('<i', imm if imm < 0x80000000 else imm - (1 << 32)))

    def test_rr(self, a, b, w=1):             # 85 /r
        self._inst(b'\x85', b, a, w)

    def shift_ri(self, kind, dst, imm, w=0):  # C1 /kind ib
        self._inst(b'\xC1', kind, dst, w, struct.pack('<B', imm))

    def not_r(self, dst, w=0):                # F7 /2
        self._inst(b'\xF7', 2, dst, w)

    def inc_r(self, dst, w=0):                # FF /0
        self._inst(b'\xFF', 0, dst, w)

    def dec_m(self, mem, w=1):                # FF /1
        self._inst(b'\xFF', 1, mem, w)

    def bswap(self, dst, w=0):                # 0F C8+r
        out = bytearray()
        rex = 0x40 | (w << 3) | (dst >> 3)
        if rex != 0x40:
            out.append(rex)
        out += bytes([0x0F, 0xC8 + (dst & 7)])
        self.b += out
        self.ninstr += 1

    def push(self, r):                        # 50+r
        if r >= 8:
            self.b.append(0x41)
        self.b.append(0x50 + (r & 7))
        self.ninstr += 1

    def pop(self, r):                         # 58+r
        if r >= 8:
            self.b.append(0x41)
        self.b.append(0x58 + (r & 7))
        self.ninstr += 1

    def rep_stosb(self):                      # F3 AA
        self.b += b'\xF3\xAA'
        self.ninstr += 1

    def ret(self):
        self.b.append(0xC3)
        self.ninstr += 1

    # ---- 制御 ----
    def call_iat(self, name):                 # FF /2  [rip+disp32]  (IAT の枠を間接に呼ぶ)
        self._inst(b'\xFF', 2, RIP('imp_' + name), 0)

    def syscall(self):                        # 0F 05  (Linux の system call・Windows の call_iat の代わり。elf.py の実行 file だけが使う)
        self.b += bytes([0x0F, 0x05])
        self.ninstr += 1

    def _rel32(self, opc, target):
        self.b += opc
        pos = len(self.b)
        self.b += struct.pack('<i', 0)
        self.fix.append((pos, target, len(self.b), 'rel32'))
        self.ninstr += 1

    def call(self, target):                   # E8 rel32
        self._rel32(b'\xE8', target)

    def jmp(self, target):                    # E9 rel32
        self._rel32(b'\xE9', target)

    def jcc(self, cc, target):                # 0F 80+cc rel32
        self._rel32(bytes([0x0F, 0x80 + CC[cc]]), target)

    def jmp_self(self):                       # EB FE (止まらない)
        self.b += b'\xEB\xFE'
        self.ninstr += 1


REGN = ['rax', 'rcx', 'rdx', 'rbx', 'rsp', 'rbp', 'rsi', 'rdi', 'r8', 'r9', 'r10', 'r11', 'r12', 'r13', 'r14', 'r15']
_ALUN = {0: 'add', 1: 'or', 4: 'and', 5: 'sub', 6: 'xor', 7: 'cmp'}
_SHN = {0: 'rol', 1: 'ror', 4: 'shl', 5: 'shr', 7: 'sar'}
_REGARGS = {'mov_rr': (0, 1), 'mov_rm': (0,), 'mov_mr': (1,), 'mov_ri32': (0,), 'mov_ri64': (0,), 'mov_mr8': (1,),
            'movzx_rm8': (0,), 'lea': (0,), 'alu_rr': (1, 2), 'alu_rm': (1,), 'alu_mr': (2,), 'alu_ri': (1,),
            'test_rr': (0, 1), 'shift_ri': (1,), 'not_r': (0,), 'inc_r': (0,), 'bswap': (0,), 'push': (0,), 'pop': (0,)}


def _fmt_arg(v):
    if isinstance(v, Mem):
        if v.label:
            return '[rip+%s%+d]' % (v.label, v.disp) if v.disp else '[rip+%s]' % v.label
        s = REGN[v.base] if v.base is not None else ''
        if v.index is not None:
            s += '+%s*%d' % (REGN[v.index], v.scale)
        if v.disp:
            s += '%+d' % v.disp
        return '[' + s + ']'
    if isinstance(v, int):
        return hex(v) if v > 9 or v < 0 else str(v)
    return str(v)


def _install_trace():
    def mk(name, fn):
        regs = _REGARGS.get(name, ())

        def w(self, *a, **k):
            s = len(self.b)
            r = fn(self, *a, **k)
            parts = []
            for i, v in enumerate(a):
                if i == 0 and name.startswith('alu_'):
                    parts.append(_ALUN[v])
                elif i == 0 and name == 'shift_ri':
                    parts.append(_SHN[v])
                elif i in regs and isinstance(v, int):
                    parts.append(REGN[v])
                else:
                    parts.append(_fmt_arg(v))
            if k.get('w') == 0:
                parts.append('32bit')
            self.trace.append((s, len(self.b) - s, '%s %s' % (name, ', '.join(parts))))
            return r
        return w
    for n in ['mov_rr', 'mov_rm', 'mov_mr', 'mov_ri32', 'mov_ri64', 'mov_mi32', 'mov_mi8', 'mov_mr8', 'movzx_rm8', 'lea',
              'alu_rr', 'alu_rm', 'alu_mr', 'alu_ri', 'test_rr', 'shift_ri', 'not_r', 'inc_r', 'dec_m', 'bswap', 'push',
              'pop', 'rep_stosb', 'ret', 'call_iat', 'syscall', 'call', 'jmp', 'jcc', 'jmp_self']:
        setattr(Asm, n, mk(n, getattr(Asm, n)))


_install_trace()


# ---------------------------------------------------------------- PE32+ を bytes で組む
IMAGE_BASE = 0x140000000
SECT_ALIGN = 0x1000
FILE_ALIGN = 0x200


def _al(x, a):
    return (x + a - 1) // a * a


class Image:
    """1 つの実行 file。section 4 つ: .text (code) .buf (未初期化 4MiB) .data (初期化) .idata (import)。"""
    BUFSZ = 0x400000
    SUBSYS = 3          # 3 = CUI・2 = GUI (console を作らない = conhost.exe が付かない)

    aslr = True     # False にすると固定の番地 (RELOCS_STRIPPED)。AppContainer が拒む事を実測した (notes.md)

    def __init__(self, asm, data, data_labels, imports, entry='entry'):
        self.asm, self.data, self.data_labels = asm, bytes(data), data_labels
        self.imports = imports          # {dll: [関数名...]}
        self.entry = entry

    def build(self):
        asm = self.asm
        code = bytearray(asm.b)
        text_rva = 0x1000
        buf_rva = text_rva + _al(len(code), SECT_ALIGN)
        data_rva = buf_rva + self.BUFSZ
        idata_rva = data_rva + _al(len(self.data), SECT_ALIGN)

        # ---- import 表 (bytes で組む) ----
        dlls = list(self.imports.items())
        n_desc = len(dlls) + 1
        desc_size = 20 * n_desc
        # 配置: [descriptor 群][各 dll の ILT][各 dll の IAT][hint/name 群][dll 名]
        off = desc_size
        ilt_off, iat_off = {}, {}
        for dll, fns in dlls:
            ilt_off[dll] = off
            off += 8 * (len(fns) + 1)
        for dll, fns in dlls:
            iat_off[dll] = off
            off += 8 * (len(fns) + 1)
        name_off = {}
        names = bytearray()
        names_base = off
        for dll, fns in dlls:
            for f in fns:
                name_off[(dll, f)] = names_base + len(names)
                names += struct.pack('<H', 0) + f.encode('ascii') + b'\x00'
                if len(names) % 2:
                    names += b'\x00'
        dllname_off = {}
        for dll, _ in dlls:
            dllname_off[dll] = names_base + len(names)
            names += dll.encode('ascii') + b'\x00'
            if len(names) % 2:
                names += b'\x00'
        idata = bytearray(names_base + len(names))
        sym = {}
        for i, (dll, fns) in enumerate(dlls):
            struct.pack_into('<IIIII', idata, 20 * i, idata_rva + ilt_off[dll], 0, 0,
                             idata_rva + dllname_off[dll], idata_rva + iat_off[dll])
            for j, f in enumerate(fns):
                v = idata_rva + name_off[(dll, f)]
                struct.pack_into('<Q', idata, ilt_off[dll] + 8 * j, v)
                struct.pack_into('<Q', idata, iat_off[dll] + 8 * j, v)
                sym['imp_' + f] = idata_rva + iat_off[dll] + 8 * j
        idata[names_base:names_base + len(names)] = names

        # ---- 記号 -> RVA ----
        for k, v in asm.labels.items():
            sym[k] = text_rva + v
        for k, v in self.data_labels.items():
            sym[k] = data_rva + v
        sym['BUF'] = buf_rva
        sym['BUFEND'] = buf_rva + self.BUFSZ

        # ---- 命令の中の参照を解く ----
        for pos, name, end, extra in asm.fix:
            tgt = sym[name]
            if extra == 'rel32':
                rel = tgt - (text_rva + end)
            else:
                rel = tgt + extra - (text_rva + end)
            struct.pack_into('<i', code, pos, rel)

        # ---- 配置 ----
        text_raw = bytes(code) + b'\x00' * (_al(len(code), FILE_ALIGN) - len(code))
        data_raw = self.data + b'\x00' * (_al(len(self.data), FILE_ALIGN) - len(self.data))
        idata_raw = bytes(idata) + b'\x00' * (_al(len(idata), FILE_ALIGN) - len(idata))
        hdr_size = 0x200
        p_text = hdr_size
        p_data = p_text + len(text_raw)
        p_idata = p_data + len(data_raw)
        size_of_image = idata_rva + _al(len(idata), SECT_ALIGN)

        # ---- header ----
        dos = bytearray(0x40)
        dos[0:2] = b'MZ'
        struct.pack_into('<I', dos, 0x3C, 0x40)
        pe_sig = b'PE\x00\x00'
        n_sec = 4
        # COFF: Machine=AMD64(0x8664) 節数 時刻 symtab=0 nsym=0 optsize=0xF0 属性=EXECUTABLE|RELOCS_STRIPPED|LARGE_ADDRESS_AWARE
        coff = struct.pack('<HHIIIHH', 0x8664, n_sec, 0, 0, 0, 0xF0, (0x0002 | 0x0020) if Image.aslr else (0x0001 | 0x0002 | 0x0020))
        entry_rva = sym[self.entry]
        opt = struct.pack('<HBBIIIIIQIIHHHHHHIIIIHHQQQQII',
                          0x20B, 14, 0,
                          len(text_raw), len(data_raw) + len(idata_raw), self.BUFSZ,
                          entry_rva, text_rva,
                          IMAGE_BASE, SECT_ALIGN, FILE_ALIGN,
                          6, 0, 0, 0, 6, 0,
                          0, size_of_image, hdr_size, 0,
                          Image.SUBSYS, 0x8140 if Image.aslr else 0x8100,   # Subsystem=CUI, DllCharacteristics = NX_COMPAT | TERMINAL_SERVER_AWARE (| DYNAMIC_BASE)
                          0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
        dd = bytearray(16 * 8)
        struct.pack_into('<II', dd, 8 * 1, idata_rva, desc_size)          # import 表
        def sec(name, vsize, vaddr, rsize, rptr, ch):
            return struct.pack('<8sIIIIIIHHI', name, vsize, vaddr, rsize, rptr, 0, 0, 0, 0, ch)
        secs = b''.join([
            sec(b'.text', len(code), text_rva, len(text_raw), p_text, 0x60000020),          # code | exec | read
            sec(b'.buf', self.BUFSZ, buf_rva, 0, 0, 0xC0000080),                            # 未初期化 | read | write
            sec(b'.data', len(self.data), data_rva, len(data_raw), p_data, 0xC0000040),     # 初期化 | read | write
            sec(b'.idata', len(idata), idata_rva, len(idata_raw), p_idata, 0xC0000040),
        ])
        header = bytes(dos) + pe_sig + coff + opt + bytes(dd) + secs
        assert len(header) <= hdr_size, len(header)
        header += b'\x00' * (hdr_size - len(header))
        exe = header + text_raw + data_raw + idata_raw
        info = dict(code_bytes=len(code), instr=asm.ninstr, exe_bytes=len(exe),
                    text_rva=text_rva, buf_rva=buf_rva, buf_size=self.BUFSZ, data_rva=data_rva,
                    idata_rva=idata_rva, image_base=IMAGE_BASE, entry_rva=entry_rva,
                    data_bytes=len(self.data), idata_bytes=len(idata))
        return exe, info
