# rt.py -- BLEX 1 の検証器 + 実行器を、機械語の bytes で直接組む (x64x.py の自作の符号化の表だけを使う)。
# compiler・assembler・linker・既製の assembler の library は通らない。Python は「どの命令を並べるか」を決めて bytes を file に書くだけ。
# 1 つの exe = 1 つの process が生き続け、標準入力から枠 (common.py) を 1 つずつ読み、結果の枠を標準出力に返す。
# 式の呼び出し (CALL / CALLD) は、その要求を枠にして標準出力へ出し、親の答えの枠を標準入力から待つ。
import math
import struct
import sys

from bled.runtime.x64x import *


def _repe_cmpsb(self):                    # F3 A6
    self.b += b'\xF3\xA6'
    self.ninstr += 1


Asm.repe_cmpsb = _repe_cmpsb

# ---------------------------------------------------------------- BUF (4 MiB・未初期化) の中の配置
OFF_IN, OFF_ANS, OFF_OUT = 0x000000, 0x100000, 0x140000
# D (11-27): 命令の列の上限を 32,768 → 65,536 byte に広げたので、OFF_BIN (binary) = 128 KiB・OFF_WORK (u16 の作業の列 = 命令数 × 2 byte) = 128 KiB・OFF_DEPTH (深さの表 64 KiB + PIDX 64 KiB) = 128 KiB に配置し直した
OFF_BIN, OFF_WORK, OFF_DEPTH, OFF_STK = 0x200000, 0x220000, 0x240000, 0x19D000
OFF_OPEN = 0x1D0000        # api.open の結果 (要求の id・時刻) を置く 4 KiB
OFF_REG, OFF_CALL = 0x1A0000, 0x1C0000
# BLEX 3 : 手続きの frame の置き場。OFF_DEPTH + 0x10000 = PIDX (命令の頭ごとの手続きの番号 + 1・1 byte。main = 0)
OFF_FRAMES = 0x260000      # frame の記録 64 byte × 65 (0 = main の分は使わない・呼びごとに 1 つ)
OFF_FSTK = 0x270000        # frame ごとの stack (1 KiB = 256 個) × 65。frame k の底 = OFF_FSTK + (k + 1) * 0x400 (下へ伸びる)
OFF_LOCS = 0x290000        # frame ごとの局所 128 byte × 65 (frame 0 = data の LOC)
OFF_LIBBIN = 0x2A0000      # lib の binary (起動で 1 度だけ検証して置く) 128 KiB
OFF_FAKE = 0x2C0000        # 試験用の偽の環境: CALL の結果の列の文字列
MAX_FRAMES = 64
STK_SIZE = 0x400
IN_MAX = 0x100000 - 16
ANS_MAX = 0x3FFF0


def _primes(n):
    ps, c = [], 2
    while len(ps) < n:
        if all(c % p for p in ps):
            ps.append(c)
        c += 1
    return ps


def _icbrt(n):
    lo, hi = 0, 1 << ((n.bit_length() // 3) + 2)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid ** 3 <= n:
            lo = mid
        else:
            hi = mid - 1
    return lo


K256 = [_icbrt(p << 96) & 0xFFFFFFFF for p in _primes(64)]
H0 = [math.isqrt(p << 64) & 0xFFFFFFFF for p in _primes(8)]

# 命令の表: op -> (長さ, 要る深さ, 深さの増減, 種別)。FORMAT.md の定義から (vm.wat の表と同じ内容を、自分で書き直した)
OPDEF = {
    0x01: (3, 0, 0, 1), 0x02: (3, 1, -1, 2), 0x03: (3, 1, -1, 2), 0x04: (1, 3, -3, 8), 0x05: (1, 1, -1, 8),
    0x06: (5, 0, 1, 0), 0x07: (1, 1, -1, 0), 0x08: (1, 1, 1, 0), 0x09: (1, 2, 0, 0), 0x0A: (2, 0, 1, 3), 0x0B: (2, 1, -1, 3),
    **{o: (1, 2, -1, 0) for o in range(0x0C, 0x19)},
    0x19: (1, 1, 0, 0), 0x1A: (5, 1, 0, 4), 0x1B: (5, 1, 0, 5), 0x1C: (5, 2, -2, 4), 0x1D: (5, 2, -2, 5),
    0x1E: (2, 2, -1, 6), 0x1F: (3, 2, -1, 7), 0x20: (1, 3, -2, 0),
    # BLEX 2 で足した 5 命令: RESC (結果の列を読む)・CPY (領域の中の写し)・MEQ (領域の中の比べ)・TXC (確定)・TXR (取り消し)
    0x21: (1, 3, -2, 0), 0x22: (1, 3, -3, 0), 0x23: (1, 3, -2, 0), 0x24: (1, 0, 1, 0), 0x25: (1, 0, 1, 0),
    0x26: (3, 2, -1, 7),      # CALLC: CALL と同じ形 (式の番号の operand)。呼びと確定を 1 回の往復で
    # BLEX 3 : MORE は 0x27 に移した (この build では実行を止める 105。MORE の実装は の rt.py から取り込む)・手続き
    0x27: (1, 3, -3, 0),
    0x28: (3, 0, 0, 9),       # PROC nin nout (種別 9)
    0x29: (3, 0, 0, 10),      # PCALL target (種別 10・要る深さと増減は飛び先の署名から)
    0x2A: (1, 0, 0, 11),      # PRET (種別 11)
    0x2B: (3, 0, 0, 12),      # LCALL libproc (種別 12・署名は式の表の取り込みの行から)
}


def optab():
    out = bytearray()
    for op in range(0x2C):
        l, n, d, c = OPDEF.get(op, (0, 0, 0, 0))
        out += struct.pack('<BBbB', l, n, d, c)
    return bytes(out)


class Data:
    def __init__(self):
        self.b = bytearray()
        self.labels = {}

    def add(self, name, content, align=8):
        while len(self.b) % align:
            self.b.append(0)
        self.labels[name] = len(self.b)
        self.b += content


def RD(name, add=0):
    return RIP(name, add)


def BUF(off):
    return RIP('BUF', off)


ALL_MUTS = {
    'noallow': '(この実行系の土台) 口ごとの式の許可の表の照合を外す',
    'oob_hi': '領域の上限の検査 (LD/ST の ea >= 領域の大きさ) を外す',
    'oob_lo': '領域の下限の検査 (addr + off の 32 bit の回り込み) を外す (64 bit で足す所を 32 bit にする)',
    'nofuel': '燃料を減らさない・尽きても止めない',
    'nozero': '要求ごとの領域の 0 埋めを飛ばす',
    'v10': '検証 10 (hash) を外す', 'v12': '検証 12 (定義に無い命令) を外す', 'v13': '検証 13 (operand が列の外) を外す',
    'v14': '検証 14 (局所の番号) を外す', 'v15': '検証 15 (REQ の種類) を外す', 'v16': '検証 16 (LD/ST の静的な範囲) を外す',
    'v17': '検証 17 (CALL の式が表に無い) を外す', 'v18': '検証 18 (飛び先が列の外) を外す', 'v19': '検証 19 (飛び先が命令の途中) を外す',
    'v20': '検証 20 (stack の不足) を外す', 'v21': '検証 21 (stack の溢れ) を外す', 'v22': '検証 22 (合流で深さが違う) を外す',
    'v23': '検証 23 (辿り着けない命令) を外す', 'v24': '検証 24 (末尾から落ちる) を外す',
    'jz_inv': '条件の飛び (JZ / JNZ) の向きを逆にする',
    'nostmt': '実行の時の式の表の照合 (CALLD の 103・引数の数の 104) を外す',
    'noresp': 'RESP の範囲の検査 (102) を外す',
    'noreq': 'REQ の範囲の検査 (102) を外す',
    'nodiv': 'DIVU / REMU の 0 除算の検査 (106) を外す',
    'noargv': 'CALL の argv・引数の範囲の検査 (102) を外す',
    # ---- BLEX 3  の誤りを入れた版 (試験用) ----
    'nomore': 'MORE の範囲の検査 (cursor が領域の中・長さ 64 以下・待ち 5,000 ms 以下) を外す ',
    'v25': '検証 25 (飛び先の規則: JMP/JZ/JNZ の飛び先・PCALL の飛び先・手続きの頭へ落ちる) を全部外す',
    'v25pcall': '検証 25 のうち PCALL の飛び先が PROC の頭かどうかを見ない (列の中の命令の頭でさえあればよい)',
    'v25jump': '検証 25 のうち JMP/JZ/JNZ の飛び先が同じ手続きの中かどうか (手続きの途中へ・外へ飛ぶ) を見ない',
    'v26': '検証 26 (PRET の位置と深さ) を外す (main の PRET・深さが nout でない PRET を通す)',
    'v26depth': '検証 26 のうち PRET の時点の深さが nout に等しいかを見ない',
    'v27': '検証 27 (PROC の署名が範囲外・PROC が先頭) を外す',
    'v28': '検証 28 (呼び出しの順・手続きの数の上限) を外す',
    'v28self': '検証 28 のうち「自分を呼ぶ・戻って呼ぶ」を通す (飛び先の番号が自分以下でも通す)',
    'v28count': '検証 28 のうち手続きの数の上限 32 を外す',
    'v29': '検証 29 (lib との結び付き) を外す',
    'v29L': '検証 29 のうち「期待する L が実行系の L と違う」を外す',
    'v29sig': '検証 29 のうち「取り込みの署名が lib と違う」を外す',
    'v29fit': '検証 29 のうち「L + data の長さ > 領域」を外す',
    'locshare': '手続きの局所を呼ぶ側と共有する (frame ごとに別にしない・0 で初期化しない)',
    'nolow': '領域の下限 [0, L) への書き込みの検査 (111) を全部外す',
    'nolow_st8': '領域の下限の検査 (111) のうち ST8 を外す',
    'nolow_st32': '領域の下限の検査 (111) のうち ST32 を外す',
    'nolow_cpy': '領域の下限の検査 (111) のうち CPY を外す',
    'nolow_req': '領域の下限の検査 (111) のうち REQ を外す',
    'nolow_resc': '領域の下限の検査 (111) のうち RESC を外す',
    'nodepth': '呼び出しの深さの上限 (110) を外す',
    'deep63': '呼び出しの深さの上限を 63 にする (境目の誤り)',
    'pretcount': 'PRET が戻す値の数を nout でなく 1 つ少なくする',
    'argshort': '手続きを呼ぶ時、呼ぶ側の stack の上の nin 個のうち 1 個を写さない (引数が 1 つ欠ける)',
    'libnodata': 'lib の data を領域の 0 番地へ写さない',
    'nofuel_call': 'PCALL・LCALL・PRET は燃料を数えない (loop で使い切れない)',
    'nolibdirty': 'lib を使わない口が領域を 0 にした後、lib の data を写し直さない',
    'reservedcall': 'CALL/CALLD で予約の行 (取り込み・期待する L) の番号を式として呼べる',
}


def _rep_movsd(self):                     # F3 A5
    self.b += b'\xF3\xA5'
    self.ninstr += 1


Asm.rep_movsd = _rep_movsd


class NVM:
    IMAGE = Image
    def __init__(self, mut=(), gadget=False, lib=None):
        self.mut = set(mut)
        for m in self.mut:
            if m not in ALL_MUTS:
                raise ValueError("unknown mutation %r" % m)
        self.gadget = gadget
        self.lib = lib                  # 共有の部品 (lib) の BLEX の binary (bytes) か None。build の時に data へ埋める
        self.a = Asm()
        self.d = Data()
        self.marks = {}
        self.vstubs = {}

    # ---- 小道具 ----
    def mark(self, name):
        self.marks[name] = (len(self.a.b), self.a.ninstr)

    def vchk(self, code, cc, pck=1):
        """検証 code: 直前の比較の結果が cc なら、番号 code で失敗 (pck=1: pc は ecx・0: pc は 0)。この検査を外す版では何も出さない。"""
        if ('v%d' % code) in self.mut:
            return
        lab = 'vf_%d_%d' % (code, pck)
        self.vstubs[(code, pck)] = lab
        self.a.jcc(cc, lab)

    def vchkm(self, code, cc, pck=1, *names):
        """vchk と同じ。code の全部を外す変異 (v<code>) に加えて、names の変異でも外す"""
        if ('v%d' % code) in self.mut or any(n in self.mut for n in names):
            return
        lab = 'vf_%d_%d' % (code, pck)
        self.vstubs[(code, pck)] = lab
        self.a.jcc(cc, lab)

    def vuncond(self, code, pck=1):
        if ('v%d' % code) in self.mut:
            return None
        lab = 'vf_%d_%d' % (code, pck)
        self.vstubs[(code, pck)] = lab
        return lab

    # ---- データ ----
    def data(self):
        d = self.d
        for n in ('hIn', 'hOut', 'nread', 'nwritten', 'd_rdfail', 'd_fuel0', 'd_mode', 'd_repeat', 'd_binlen', 'd_rs', 'd_nst', 'd_cl',
                  'd_dl', 'd_cb', 'd_vpc', 'd_have_res', 'd_cerr', 'd_resp_p', 'd_resp_l', 'd_status', 'd_outp', 'd_outl', 'd_code',
                  'd_ferr', 'd_used', 'd_ticks', 'd_qpf', 'd_tq0', 'd_tq1', 'd_inlen', 'LENBUF', 'SHA_CUR', 'SHA_NBLK', 'SHA_OUT',
                  'd_binptr', 'd_rep_i', 'd_txn', 'd_ncols', 'd_cwith',
                  # BLEX 3 
                  'd_fake', 'd_Leff', 'd_libL', 'd_nlibp', 'd_libcode', 'd_libdata', 'd_libdirty', 'd_fd', 'd_loc', 'd_np', 'd_seed',
                  'd_vt1', 'd_vt2', 'd_vt3', 'd_vrc',
                  # MORE 
                  'd_more', 'd_delay', 'd_curl', 'd_curp'):
            d.add(n, bytes(8))
        d.add('PROCT', bytes(8 * 160))    # 検証で見つけた手続きの表: (pc u32・nin u8・nout u8) × 32
        d.add('LIBP', bytes(4 * 160))     # lib の手続きの頭の pc (libproc 順)
        lb = self.lib if self.lib else bytes(8)
        d.add('LIBBIN', lb)
        d.add('REQF', bytes(256))
        d.add('COLS', bytes(256))        # 直前の CALL の結果の列 16 本: (番地 8・長さ 8)。長さ 0xFFFFFFFF = NULL
        d.add('LOC', bytes(128))
        d.add('HSAVE', bytes(32))
        d.add('HOUT', bytes(32))
        d.add('SHA_H', bytes(32))
        d.add('SHA_W', bytes(256))
        d.add('SHA_K', struct.pack('<64I', *K256))
        d.add('SHA_IV', struct.pack('<8I', *H0))
        d.add('TAIL', bytes(128))
        d.add('TMP', bytes(160))
        d.add('NUMBUF', bytes(32))
        d.add('OPTAB', optab())
        d.add('s_rej', b'bled-verify: reject ', 1)
        d.add('s_pc', b' pc=', 1)
        d.add('s_vm', b'bled-vm: ', 1)
        d.add('s_denied', b'denied code ', 1)
        d.add('s_bad', b'bad request', 1)

    # ---- 入口と共通 ----
    def build(self):
        self.data()
        self.net_data()
        a = self.a
        self.net_entry()
        # utoa: rdi = 書き先, eax = 値 → rdi が進む (rcx rdx rsi r8 を壊す)
        a.label('utoa')
        a.lea(R8, RD('NUMBUF', 16))
        a.mov_ri32(RCX, 10)
        a.label('ut_lp')
        a.alu_rr(XOR, RDX, RDX, 0)
        a.div_r(RCX)
        a.alu_ri(ADD, RDX, 48, 0)
        a.alu_ri(SUB, R8, 1)
        a.mov_mr8x(M(R8), RDX)
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'ut_lp')
        a.lea(RCX, RD('NUMBUF', 16))
        a.alu_rr(SUB, RCX, R8)
        a.mov_rr(RSI, R8)
        a.rep_movsb()
        a.ret()
        self.sha256()
        self.mark('verify_start')
        self.verify()
        self.mark('verify_end')
        self.mark('interp_start')
        self.interp()
        self.mark('interp_end')
        self.mark('rest_start')
        self.request()
        self.mark('rest_end')
        self.mark('net_start')
        self.net_funcs()
        self.mark('net_end')
        self.jump_table()
        a.resolve_dd()
        img = self.IMAGE(a, self.d.b, self.d.labels, self.imports())      # Windows = x64.Image (PE32+)・Linux = elf.ElfImage
        return img

    # ---------------------------------------------------------------- SHA-256
    def sha256(self):
        a = self.a
        self.mark('sha_start')
        # sha256: rsi = 元, rdx = 長さ, rdi = 出力 (32 byte)。rbx rbp r12〜r15 は保つ
        a.label('sha256')
        for r in (RBX, RBP, R12, R13, R14, R15):
            a.push(r)
        a.mov_mr(RD('SHA_OUT'), RDI)
        a.mov_rr(R10, RSI)
        a.mov_rr(R11, RDX)
        a.lea(RSI, RD('SHA_IV'))
        a.lea(RDI, RD('SHA_H'))
        a.mov_ri32(RCX, 32)
        a.rep_movsb()
        a.mov_rr(RAX, R11)
        a.shift_ri(SHR, RAX, 6, 1)
        a.jcc('e', 'sha_tail')
        a.mov_mr(RD('SHA_CUR'), R10)
        a.mov_mr(RD('SHA_NBLK'), RAX)
        a.push(R10)
        a.push(R11)
        a.call('sha_run')
        a.pop(R11)
        a.pop(R10)
        a.label('sha_tail')
        # 残り = len & 63。TAIL に 0 で埋めた 128 byte を作り、残りを写し、0x80 を置く
        a.mov_rr(R9, R11)
        a.alu_ri(AND, R9, 63, 1)                            # r9 = rem
        a.mov_rr(RSI, R11)
        a.alu_ri(AND, RSI, -64, 1)
        a.alu_rr(ADD, RSI, R10)                             # rsi = 残りの先頭
        a.lea(RDI, RD('TAIL'))
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_ri32(RCX, 128)
        a.rep_stosb()
        a.lea(RDI, RD('TAIL'))
        a.mov_rr(RCX, R9)
        a.rep_movsb()
        a.mov_mi8(M(RDI), 0x80)
        a.lea(RAX, M(R9, 72))
        a.shift_ri(SHR, RAX, 6, 1)                          # rax = 最後の block 数 (1 か 2)
        a.mov_mr(RD('SHA_NBLK'), RAX)
        a.shift_ri(SHL, RAX, 6, 1)
        a.lea(RCX, RD('TAIL'))
        a.alu_rr(ADD, RAX, RCX)                             # rax = TAIL の終わり
        a.mov_rr(RDX, R11)
        a.shift_ri(SHL, RDX, 3, 1)
        a.bswap(RDX, 1)
        a.mov_mr(M(RAX, -8), RDX)
        a.mov_mr(RD('SHA_CUR'), RCX)
        a.call('sha_run')
        a.mov_rm(RDI, RD('SHA_OUT'))
        a.lea(RSI, RD('SHA_H'))
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label('sha_oh')
        a.mov_rm(RAX, M(RSI, 0, RCX, 4), 0)
        a.bswap(RAX, 0)
        a.mov_mr(M(RDI, 0, RCX, 4), RAX, 0)
        a.inc_r(RCX, 0)
        a.alu_ri(CMP, RCX, 8, 0)
        a.jcc('b', 'sha_oh')
        for r in (R15, R14, R13, R12, RBP, RBX):
            a.pop(r)
        a.ret()
        # sha_run: SHA_CUR から SHA_NBLK 個の block を SHA_H に畳む。ほぼ全部の register を壊す
        a.label('sha_run')
        a.label('sha_blk')
        a.mov_rm(RBX, RD('SHA_CUR'))
        a.lea(RSI, RD('SHA_W'))
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label('sha_ld')
        a.mov_rm(RAX, M(RBX, 0, RCX, 4), 0)
        a.bswap(RAX, 0)
        a.mov_mr(M(RSI, 0, RCX, 4), RAX, 0)
        a.inc_r(RCX, 0)
        a.alu_ri(CMP, RCX, 16, 0)
        a.jcc('b', 'sha_ld')
        a.label('sha_ms')
        a.mov_rm(RAX, M(RSI, -60, RCX, 4), 0)
        a.mov_rr(RDX, RAX, 0)
        a.shift_ri(ROR, RAX, 7)
        a.mov_rr(R8, RDX, 0)
        a.shift_ri(ROR, R8, 18)
        a.alu_rr(XOR, RAX, R8, 0)
        a.shift_ri(SHR, RDX, 3)
        a.alu_rr(XOR, RAX, RDX, 0)
        a.mov_rm(RDX, M(RSI, -8, RCX, 4), 0)
        a.mov_rr(R8, RDX, 0)
        a.shift_ri(ROR, RDX, 17)
        a.mov_rr(R9, R8, 0)
        a.shift_ri(ROR, R9, 19)
        a.alu_rr(XOR, RDX, R9, 0)
        a.shift_ri(SHR, R8, 10)
        a.alu_rr(XOR, RDX, R8, 0)
        a.alu_rr(ADD, RAX, RDX, 0)
        a.alu_rm(ADD, RAX, M(RSI, -64, RCX, 4), 0)
        a.alu_rm(ADD, RAX, M(RSI, -28, RCX, 4), 0)
        a.mov_mr(M(RSI, 0, RCX, 4), RAX, 0)
        a.inc_r(RCX, 0)
        a.alu_ri(CMP, RCX, 64, 0)
        a.jcc('b', 'sha_ms')
        regs = [RAX, RBX, RCX, RDX, R8, R9, R10, R11]
        for i, r in enumerate(regs):
            a.mov_rm(r, RD('SHA_H', 4 * i), 0)
        a.lea(R15, RD('SHA_K'))
        a.alu_rr(XOR, RDI, RDI, 0)
        a.label('sha_rnd')
        a.mov_rr(R12, R8, 0)
        a.shift_ri(ROR, R12, 6)
        a.mov_rr(R13, R8, 0)
        a.shift_ri(ROR, R13, 11)
        a.alu_rr(XOR, R12, R13, 0)
        a.mov_rr(R13, R8, 0)
        a.shift_ri(ROR, R13, 25)
        a.alu_rr(XOR, R12, R13, 0)
        a.mov_rr(R13, R8, 0)
        a.alu_rr(AND, R13, R9, 0)
        a.mov_rr(R14, R8, 0)
        a.not_r(R14, 0)
        a.alu_rr(AND, R14, R10, 0)
        a.alu_rr(XOR, R13, R14, 0)
        a.alu_rr(ADD, R12, R13, 0)
        a.alu_rr(ADD, R12, R11, 0)
        a.alu_rm(ADD, R12, M(R15, 0, RDI, 4), 0)
        a.alu_rm(ADD, R12, M(RSI, 0, RDI, 4), 0)
        a.mov_rr(R13, RAX, 0)
        a.shift_ri(ROR, R13, 2)
        a.mov_rr(R14, RAX, 0)
        a.shift_ri(ROR, R14, 13)
        a.alu_rr(XOR, R13, R14, 0)
        a.mov_rr(R14, RAX, 0)
        a.shift_ri(ROR, R14, 22)
        a.alu_rr(XOR, R13, R14, 0)
        a.mov_rr(R14, RAX, 0)
        a.alu_rr(AND, R14, RBX, 0)
        a.mov_rr(RBP, RAX, 0)
        a.alu_rr(AND, RBP, RCX, 0)
        a.alu_rr(XOR, R14, RBP, 0)
        a.mov_rr(RBP, RBX, 0)
        a.alu_rr(AND, RBP, RCX, 0)
        a.alu_rr(XOR, R14, RBP, 0)
        a.alu_rr(ADD, R13, R14, 0)
        a.mov_rr(R11, R10, 0)
        a.mov_rr(R10, R9, 0)
        a.mov_rr(R9, R8, 0)
        a.mov_rr(R8, RDX, 0)
        a.alu_rr(ADD, R8, R12, 0)
        a.mov_rr(RDX, RCX, 0)
        a.mov_rr(RCX, RBX, 0)
        a.mov_rr(RBX, RAX, 0)
        a.mov_rr(RAX, R12, 0)
        a.alu_rr(ADD, RAX, R13, 0)
        a.inc_r(RDI, 1)
        a.alu_ri(CMP, RDI, 64, 1)
        a.jcc('b', 'sha_rnd')
        for i, r in enumerate(regs):
            a.alu_mr(ADD, RD('SHA_H', 4 * i), r, 0)
        a.alu_ri(ADD, RD('SHA_CUR'), 64, 1)
        a.dec_m(RD('SHA_NBLK'), 1)
        a.jcc('ne', 'sha_blk')
        a.ret()
        self.mark('sha_end')

    # ---------------------------------------------------------------- 検証器
    def verify(self):
        a = self.a
        a.label('verify')
        a.lea(RBX, BUF(OFF_BIN))
        a.mov_rm(RAX, RD('d_binlen'), 0)
        a.alu_ri(CMP, RAX, 56, 0)
        self.vchk(1, 'b', 0)
        a.alu_ri(CMP, M(RBX, 0), 0x58454C42, 0)
        self.vchk(2, 'ne', 0)
        a.alu_mi16(CMP, M(RBX, 4), 1)
        self.vchk(3, 'ne', 0)
        a.movzx_rm16(RSI, M(RBX, 6))
        a.alu_ri(CMP, RSI, 240, 0)
        self.vchk(4, 'a', 0)
        a.alu_ri(CMP, M(RBX, 8), 0, 0)
        self.vchk(5, 'e', 0)
        a.mov_rm(R12, M(RBX, 12), 0)
        a.alu_ri(CMP, R12, 64, 0)
        self.vchk(6, 'b', 0)
        a.alu_ri(CMP, R12, 0x20000, 0)
        self.vchk(6, 'a', 0)
        a.test_ri(R12, 3)
        self.vchk(6, 'ne', 0)
        a.mov_rm(R13, M(RBX, 16), 0)
        a.test_rr(R13, R13, 0)
        self.vchk(7, 'e', 0)
        a.alu_ri(CMP, R13, 65536, 0)
        self.vchk(7, 'a', 0)
        a.mov_rm(R14, M(RBX, 20), 0)
        a.alu_ri(CMP, R14, 16384, 0)
        self.vchk(8, 'a', 0)
        a.alu_rr(CMP, R14, R12, 0)
        self.vchk(8, 'a', 0)
        a.mov_rr(RAX, RSI, 0)
        a.shift_ri(SHL, RAX, 2)
        a.alu_ri(ADD, RAX, 56, 0)
        a.alu_rr(ADD, RAX, R13, 0)
        a.alu_rr(ADD, RAX, R14, 0)
        a.alu_rm(CMP, RAX, RD('d_binlen'), 0)
        self.vchk(9, 'ne', 0)
        a.mov_mr(RD('d_rs'), R12)
        a.mov_mr(RD('d_cl'), R13)
        a.mov_mr(RD('d_dl'), R14)
        a.mov_mr(RD('d_nst'), RSI)
        a.lea(R15, M(RBX, 56, RSI, 4))
        a.mov_mr(RD('d_cb'), R15)
        # ---- 10 hash: 頭の hash の欄を 0 にした全体の SHA-256 ----
        a.lea(RSI, M(RBX, 24))
        a.lea(RDI, RD('HSAVE'))
        a.mov_ri32(RCX, 32)
        a.rep_movsb()
        a.lea(RDI, M(RBX, 24))
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_ri32(RCX, 32)
        a.rep_stosb()
        a.mov_rr(RSI, RBX)
        a.mov_rm(RDX, RD('d_binlen'), 0)
        a.lea(RDI, RD('HOUT'))
        a.call('sha256')
        a.lea(RSI, RD('HSAVE'))
        a.lea(RDI, M(RBX, 24))
        a.mov_ri32(RCX, 32)
        a.rep_movsb()                                        # 欄を元に戻す
        a.mov_rm(RAX, RD('HOUT'))
        a.alu_rm(XOR, RAX, RD('HSAVE'))
        for k in (8, 16, 24):
            a.mov_rm(RDX, RD('HOUT', k))
            a.alu_rm(XOR, RDX, RD('HSAVE', k))
            a.alu_rr(OR, RAX, RDX)
        self.vchk(10, 'ne', 0)
        # ---- 11 式の表 (予約の行 = 番号 >= 0xF000 か 0xEFFF は、引数の数の上限 16 の検査の外) ----
        a.mov_rm(RSI, RD('d_nst'))
        a.alu_rr(XOR, R8, R8, 0)
        a.label('t_loop')
        a.alu_rr(CMP, R8, RSI, 0)
        a.jcc('ae', 't_done')
        a.movzx_rm16(RAX, M(RBX, 56, R8, 4))
        a.movzx_rm16(RDX, M(RBX, 58, R8, 4))
        a.test_rr(RAX, RAX, 0)
        self.vchk(11, 'e', 0)
        a.alu_ri(CMP, RAX, 0xEFFF, 0)
        a.jcc('e', 't_res')
        a.alu_ri(CMP, RAX, 0xF000, 0)
        a.jcc('ae', 't_res')
        a.alu_ri(CMP, RDX, 16, 0)
        self.vchk(11, 'a', 0)
        a.label('t_res')
        a.alu_rr(XOR, R9, R9, 0)
        a.label('t_in')
        a.alu_rr(CMP, R9, R8, 0)
        a.jcc('ae', 't_next')
        a.movzx_rm16(RDX, M(RBX, 56, R9, 4))
        a.alu_rr(CMP, RDX, RAX, 0)
        self.vchk(11, 'e', 0)
        a.inc_r(R9, 0)
        a.jmp('t_in')
        a.label('t_next')
        a.inc_r(R8, 0)
        a.jmp('t_loop')
        a.label('t_done')
        # ---- 29 (表だけで決まる分・pc は 0): 取り込みの署名・期待する L・data の収まり ----
        a.mov_mi32(RD('d_vt1'), 0)                           # 取り込みの行が在った
        a.mov_mi32(RD('d_vt2'), 0)                           # 期待する L (0xEFFF) の行が在った
        a.alu_rr(XOR, R8, R8, 0)
        a.label('a29_lp')
        a.alu_rr(CMP, R8, RSI, 0)
        a.jcc('ae', 'a29_done')
        a.movzx_rm16(RAX, M(RBX, 56, R8, 4))
        a.movzx_rm16(RDX, M(RBX, 58, R8, 4))
        a.alu_ri(CMP, RAX, 0xEFFF, 0)
        a.jcc('ne', 'a29_nl')
        a.mov_rr(RAX, RDX, 0)
        a.shift_ri(SHL, RAX, 2, 0)
        a.mov_mr(RD('d_vt3'), RAX)
        a.mov_mi32(RD('d_vt2'), 1)
        a.jmp('a29_nx')
        a.label('a29_nl')
        a.alu_ri(CMP, RAX, 0xF000, 0)
        a.jcc('b', 'a29_nx')
        a.alu_ri(SUB, RAX, 0xF000, 0)                        # libproc
        a.alu_rm(CMP, RAX, RD('d_nlibp'), 0)
        self.vchkm(29, 'ae', 0)                              # lib に無い
        a.lea(R9, RD('LIBP'))
        a.mov_rm(R9, M(R9, 0, RAX, 4), 0)                    # lib の手続きの頭の pc
        a.alu_rm(ADD, R9, RD('d_libcode'))
        a.movzx_rm8(R10, M(R9, 1))                           # nin
        a.shift_ri(SHL, R10, 8, 0)
        a.movzx_rm8(R9, M(R9, 2))                            # nout
        a.alu_rr(OR, R10, R9, 0)
        a.alu_rr(CMP, R10, RDX, 0)
        self.vchkm(29, 'ne', 0, 'v29sig')                    # 署名が lib と違う
        a.mov_mi32(RD('d_vt1'), 1)
        a.label('a29_nx')
        a.inc_r(R8, 0)
        a.jmp('a29_lp')
        a.label('a29_done')
        a.alu_ri(CMP, RD('d_vt2'), 0, 1)
        a.jcc('ne', 'a29_hl')
        a.alu_ri(CMP, RD('d_vt1'), 0, 1)
        self.vchkm(29, 'ne', 0)                              # 取り込みが在るのに期待する L の行が無い
        a.alu_rr(XOR, RAX, RAX, 0)
        a.jmp('a29_fit')
        a.label('a29_hl')
        a.mov_rm(RAX, RD('d_vt3'))
        a.alu_rm(CMP, RAX, RD('d_libL'))
        self.vchkm(29, 'ne', 0, 'v29L')                      # 期待する L が実行系の L と違う
        a.label('a29_fit')
        a.mov_mr(RD('d_Leff'), RAX)
        a.alu_rr(ADD, RAX, R14)
        a.alu_rr(CMP, RAX, R12)
        self.vchkm(29, 'a', 0, 'v29fit')                     # L + data の長さ > 領域
        # ---- 12〜17・27・28・29(LCALL) 命令を先頭から ----
        a.lea(R10, BUF(OFF_DEPTH))
        a.lea(R11, BUF(OFF_WORK))
        a.mov_rr(RDI, R10)
        a.mov_ri32(RAX, 0xFF)
        a.mov_rr(RCX, R13, 0)
        a.rep_stosb()
        a.lea(R9, RD('OPTAB'))
        a.alu_rr(XOR, RCX, RCX, 0)
        a.alu_rr(XOR, R14, R14, 0)                           # R14 = 見つけた手続きの数 (= 今の手続きの番号 + 1・main = 0)
        a.label('dec_loop')
        a.alu_rr(CMP, RCX, R13, 0)
        a.jcc('ae', 'dec_done')
        a.movzx_rm8(RAX, M(R15, 0, RCX, 1))
        a.alu_ri(CMP, RAX, 0x2B, 0)
        self.vchk(12, 'a')
        a.movzx_rm8(R8, M(R9, 0, RAX, 4))
        a.test_rr(R8, R8, 0)
        self.vchk(12, 'e')
        a.mov_rr(RDX, RCX, 0)
        a.alu_rr(ADD, RDX, R8, 0)
        a.alu_rr(CMP, RDX, R13, 0)
        self.vchk(13, 'a')
        a.mov_mi8(M(R10, 0, RCX, 1), 0xFE)
        a.movzx_rm8(RDX, M(R9, 3, RAX, 4))                  # 種別
        a.alu_ri(CMP, RDX, 3, 0)
        a.jcc('ne', 'dc_n3')
        a.alu_mi8(CMP, M(R15, 1, RCX, 1), 31)
        self.vchk(14, 'a')
        a.jmp('d_next')
        a.label('dc_n3')
        a.alu_ri(CMP, RDX, 6, 0)
        a.jcc('ne', 'dc_n6')
        a.alu_mi8(CMP, M(R15, 1, RCX, 1), 9)
        self.vchk(15, 'a')
        a.jmp('d_next')
        a.label('dc_n6')
        a.lea(RAX, M(RDX, -4), 0)
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('a', 'dc_n45')
        a.lea(RSI, M(RAX, 1, RAX, 2), 0)                    # 幅 = 1 + 3 * (種別 - 4)
        a.mov_rm(RDI, M(R15, 1, RCX, 1), 0)
        a.alu_rr(ADD, RDI, RSI)
        a.alu_rr(CMP, RDI, R12)
        self.vchk(16, 'a')
        a.jmp('d_next')
        a.label('dc_n45')
        a.alu_ri(CMP, RDX, 7, 0)
        a.jcc('ne', 'dc_n7')
        a.movzx_rm16(RSI, M(R15, 1, RCX, 1))
        if 'reservedcall' not in self.mut:
            a.alu_ri(CMP, RSI, 0xEFFF, 0)
            self.vchk(17, 'e')                               # 予約の行は式として呼べない (表に無いのと同じ)
            a.alu_ri(CMP, RSI, 0xF000, 0)
            self.vchk(17, 'ae')
        a.call('vrow')
        a.alu_ri(CMP, RAX, -1, 1)
        self.vchk(17, 'e')
        a.jmp('d_next')
        a.label('dc_n7')
        a.alu_ri(CMP, RDX, 9, 0)
        a.jcc('ne', 'dc_n9')
        a.alu_mi8(CMP, M(R15, 1, RCX, 1), 8)
        self.vchk(27, 'a')
        a.alu_mi8(CMP, M(R15, 2, RCX, 1), 8)
        self.vchk(27, 'a')
        a.test_rr(RCX, RCX, 0)
        self.vchk(27, 'e')
        a.alu_ri(CMP, R14, 160, 0)
        self.vchkm(28, 'ae', 1, 'v28count')                  # 手続きの数が 160 を超える 
        a.lea(RAX, RD('PROCT'))
        a.mov_mr(M(RAX, 0, R14, 8), RCX, 0)
        a.movzx_rm8(RDX, M(R15, 1, RCX, 1))
        a.mov_mr8x(M(RAX, 4, R14, 8), RDX)
        a.movzx_rm8(RDX, M(R15, 2, RCX, 1))
        a.mov_mr8x(M(RAX, 5, R14, 8), RDX)
        a.inc_r(R14, 1)
        a.jmp('d_next')
        a.label('dc_n9')
        a.alu_ri(CMP, RDX, 12, 0)
        a.jcc('ne', 'd_next')
        a.movzx_rm16(RSI, M(R15, 1, RCX, 1))
        a.alu_ri(ADD, RSI, 0xF000, 0)
        a.call('vrow')
        a.alu_ri(CMP, RAX, -1, 1)
        self.vchk(29, 'e')                                   # 取り込みの行に無い libproc
        a.label('d_next')
        a.mov_mr8x(M(R10, 0x10000, RCX, 1), R14)              # この命令の手続きの番号 + 1 (PIDX)
        a.alu_rr(ADD, RCX, R8, 0)
        a.jmp('dec_loop')
        a.label('dec_done')
        a.mov_mr(RD('d_np'), R14)
        # ---- 18〜22・24〜26 流れを辿る: main を空になるまで → PROC 0 → PROC 1 ... (手続きごとに別の探索) ----
        a.lea(RDI, RD('OPTAB'))
        a.mov_mi32(RD('d_seed'), 0)
        a.label('fl_seed')
        a.mov_rm(RAX, RD('d_seed'))
        a.alu_rm(CMP, RAX, RD('d_np'))
        a.jcc('a', 'w_alldone')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'fl_proc')
        a.alu_rr(XOR, RCX, RCX, 0)
        a.alu_rr(XOR, RDX, RDX, 0)
        a.jmp('fl_push')
        a.label('fl_proc')
        a.alu_ri(SUB, RAX, 1)
        a.lea(RSI, RD('PROCT'))
        a.mov_rm(RCX, M(RSI, 0, RAX, 8), 0)
        a.movzx_rm8(RDX, M(RSI, 4, RAX, 8))
        a.label('fl_push')
        a.mov_mr8x(M(R10, 0, RCX, 1), RDX)
        a.mov_mr16(M(R11, 0), RCX)
        a.mov_ri32(R14, 1)
        a.inc_r(RD('d_seed'), 1)
        a.label('w_loop')
        a.test_rr(R14, R14, 0)
        a.jcc('e', 'fl_seed')
        a.dec_m(R14, 0)
        a.movzx_rm16(RCX, M(R11, 0, R14, 2))
        a.movzx_rm8(RDX, M(R10, 0, RCX, 1))                 # 深さ d
        a.movzx_rm8(RAX, M(R15, 0, RCX, 1))                 # op
        a.movzx_rm8(R8, M(RDI, 0, RAX, 4))                  # 長さ
        a.movzx_rm8(R9, M(RDI, 3, RAX, 4))                  # 種別
        a.movzx_rm8(R12, M(RDI, 1, RAX, 4))                 # 要る深さ
        a.movsx_rm8(RSI, M(RDI, 2, RAX, 4))                 # 深さの増減
        a.alu_ri(CMP, R9, 10, 0)
        a.jcc('ne', 'w_nopc')
        # PCALL: 飛び先は PROC の頭 (25) → 自分より後ろの手続き (28)。署名は飛び先から
        a.movzx_rm16(RSI, M(R15, 1, RCX, 1))
        a.alu_rr(CMP, RSI, R13, 0)
        self.vchkm(25, 'ae', 1, 'v25pcall')
        a.alu_mi8(CMP, M(R10, 0, RSI, 1), 0xFF)
        self.vchkm(25, 'e', 1, 'v25pcall')
        a.alu_mi8(CMP, M(R15, 0, RSI, 1), 0x28)
        self.vchkm(25, 'ne', 1, 'v25pcall')
        a.movzx_rm8(RAX, M(R10, 0x10000, RSI, 1))
        a.movzx_rm8(R12, M(R10, 0x10000, RCX, 1))
        a.alu_rr(CMP, RAX, R12, 0)
        if 'v28self' in self.mut:
            self.vchkm(28, 'b', 1)
        else:
            self.vchkm(28, 'be', 1)
        a.movzx_rm8(R12, M(R15, 1, RSI, 1))                 # nin
        a.movzx_rm8(RSI, M(R15, 2, RSI, 1))                 # nout
        a.alu_rr(SUB, RSI, R12, 0)
        a.jmp('w_common')
        a.label('w_nopc')
        a.alu_ri(CMP, R9, 12, 0)
        a.jcc('ne', 'w_common')
        # LCALL: 署名は式の表の取り込みの行から
        a.movzx_rm16(RSI, M(R15, 1, RCX, 1))
        a.alu_ri(ADD, RSI, 0xF000, 0)
        a.push(RDX)
        a.call('vrow')
        a.pop(RDX)
        a.movzx_rm16(RSI, M(RBX, 58, RAX, 4))
        a.mov_rr(R12, RSI, 0)
        a.shift_ri(SHR, R12, 8, 0)
        a.alu_ri(AND, RSI, 0xFF, 0)
        a.alu_rr(SUB, RSI, R12, 0)
        a.label('w_common')
        a.alu_rr(CMP, RDX, R12, 0)
        self.vchk(20, 'b')
        a.alu_rr(ADD, RSI, RDX, 0)
        a.alu_ri(CMP, RSI, 250, 0)
        self.vchk(21, 'g')
        a.alu_ri(CMP, R9, 1, 0)
        a.jcc('e', 'w_jump')
        a.alu_ri(CMP, R9, 2, 0)
        a.jcc('ne', 'w_nojump')
        a.label('w_jump')
        a.movzx_rm16(RDX, M(R15, 1, RCX, 1))
        a.alu_rr(CMP, RDX, R13, 0)
        self.vchk(18, 'ae')
        a.alu_mi8(CMP, M(R10, 0, RDX, 1), 0xFF)
        self.vchk(19, 'e')
        a.alu_mi8(CMP, M(R15, 0, RDX, 1), 0x28)
        self.vchkm(25, 'e', 1, 'v25jump')                   # PROC の頭へ飛ぶ
        a.movzx_rm8(RAX, M(R10, 0x10000, RDX, 1))
        a.movzx_rm8(R12, M(R10, 0x10000, RCX, 1))
        a.alu_rr(CMP, RAX, R12, 0)
        self.vchkm(25, 'ne', 1, 'v25jump')                  # 別の手続きの中へ飛ぶ
        a.call('vedge')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'vfail')
        a.label('w_nojump')
        a.alu_ri(CMP, R9, 1, 0)
        a.jcc('e', 'w_loop')
        a.alu_ri(CMP, R9, 8, 0)
        a.jcc('e', 'w_loop')
        a.alu_ri(CMP, R9, 11, 0)
        a.jcc('ne', 'w_fall')
        # PRET: main に在ってはならない (26)・その時点の深さ = その手続きの nout (26)
        a.movzx_rm8(RAX, M(R10, 0x10000, RCX, 1))
        a.test_rr(RAX, RAX, 0)
        self.vchkm(26, 'e')
        a.alu_ri(SUB, RAX, 1, 0)
        a.lea(RDX, RD('PROCT'))
        a.movzx_rm8(RDX, M(RDX, 5, RAX, 8))
        a.alu_rr(CMP, RSI, RDX, 0)
        self.vchkm(26, 'ne', 1, 'v26depth')
        a.jmp('w_loop')
        a.label('w_fall')
        a.mov_rr(RDX, RCX, 0)
        a.alu_rr(ADD, RDX, R8, 0)
        a.alu_rr(CMP, RDX, R13, 0)
        self.vchk(24, 'ae')
        a.alu_mi8(CMP, M(R15, 0, RDX, 1), 0x28)
        self.vchkm(25, 'e')                                  # 手続きの頭へ落ちる
        a.call('vedge')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'vfail')
        a.jmp('w_loop')
        a.label('w_alldone')
        # ---- 23 辿り着けない命令 ----
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label('u_loop')
        a.alu_rr(CMP, RCX, R13, 0)
        a.jcc('ae', 'u_done')
        a.alu_mi8(CMP, M(R10, 0, RCX, 1), 0xFE)
        self.vchk(23, 'e')
        a.movzx_rm8(RAX, M(R15, 0, RCX, 1))
        a.movzx_rm8(R8, M(RDI, 0, RAX, 4))
        a.alu_rr(ADD, RCX, R8, 0)
        a.jmp('u_loop')
        a.label('u_done')
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_mi32(RD('d_vpc'), 0)
        a.ret()
        # vrow: esi = 式の番号 → rax = 式の表の行の番号 (無ければ -1)。rax rdx を壊す
        a.label('vrow')
        a.alu_rr(XOR, RAX, RAX, 0)
        a.label('vr_lp')
        a.alu_rm(CMP, RAX, RD('d_nst'))
        a.jcc('ae', 'vr_nf')
        a.movzx_rm16(RDX, M(RBX, 56, RAX, 4))
        a.alu_rr(CMP, RDX, RSI, 0)
        a.jcc('e', 'vr_ret')
        a.inc_r(RAX, 1)
        a.jmp('vr_lp')
        a.label('vr_nf')
        a.mov_ri64(RAX, -1)
        a.label('vr_ret')
        a.ret()
        # vedge: edx = 行き先, esi = 深さ, ecx = pc → eax = 0 (よい) か 22
        a.label('vedge')
        a.movzx_rm8(RAX, M(R10, 0, RDX, 1))
        a.alu_ri(CMP, RAX, 0xFE, 0)
        a.jcc('ne', 've1')
        a.mov_mr8x(M(R10, 0, RDX, 1), RSI)
        a.mov_mr16(M(R11, 0, R14, 2), RDX)
        a.inc_r(R14, 0)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.ret()
        a.label('ve1')
        a.alu_ri(CMP, RAX, 0xFF, 0)
        a.jcc('e', 've_ok')
        if 'v22' not in self.mut:
            a.movzx_rr8(RDX, RSI)
            a.alu_rr(CMP, RAX, RDX, 0)
            a.jcc('ne', 've_bad')
        a.label('ve_ok')
        a.alu_rr(XOR, RAX, RAX, 0)
        a.ret()
        a.label('ve_bad')
        a.mov_ri32(RAX, 22)
        a.ret()
        a.label('vfail')
        a.mov_mr(RD('d_vpc'), RCX)
        a.ret()
        for (code, pck), lab in sorted(self.vstubs.items()):
            a.label(lab)
            if pck == 0:
                a.alu_rr(XOR, RCX, RCX, 0)
            a.mov_ri32(RAX, code)
            a.jmp('vfail')

    # ---------------------------------------------------------------- 実行器
    def interp(self):
        a = self.a
        m = self.mut
        a.label('interp')
        a.alu_ri(SUB, RSP, 8)
        a.lea(R12, BUF(OFF_REG))
        a.mov_rm(R13, RD('d_rs'))
        a.mov_rm(R14, RD('d_fuel0'))
        a.mov_rm(R15, RD('d_cb'))
        a.mov_rr(RBX, R15)
        a.lea(RBP, BUF(OFF_FSTK + 0x400))
        a.mov_mi32(RD('d_fd'), 0)
        a.lea(RAX, RD('LOC'))
        a.mov_mr(RD('d_loc'), RAX)
        a.label('next')
        if 'nofuel' not in m:
            a.alu_ri(SUB, R14, 1)
            a.jcc('b', 'fuel_out')
        a.movzx_rm8(RAX, M(RBX, 0))
        a.lea(RCX, RD('JT'))
        a.movsxd(RAX, M(RCX, 0, RAX, 4))
        a.alu_rr(ADD, RAX, RCX)
        a.jmp_r(RAX)
        # --- 止める ---
        a.label('fuel_out')
        a.alu_rr(XOR, R14, R14, 0)
        a.label('stop101')
        a.mov_ri32(RAX, 101)
        a.jmp('stop')
        a.label('stop102')
        a.mov_ri32(RAX, 102)
        a.jmp('stop')
        a.label('stop106')
        a.mov_ri32(RAX, 106)
        a.jmp('stop')
        a.label('stop107')
        a.mov_ri32(RAX, 107)
        a.jmp('stop')
        a.label('stop108')
        a.mov_ri32(RAX, 108)
        a.jmp('stop')
        a.label('stop110')
        a.mov_ri32(RAX, 110)
        a.jmp('stop')
        a.label('stop111')
        a.mov_ri32(RAX, 111)
        a.jmp('stop')
        a.label('h_bad')
        a.mov_ri32(RAX, 105)
        a.label('stop')
        a.mov_mr(RD('d_code'), RAX)
        a.label('run_done')
        a.mov_rm(RAX, RD('d_fuel0'))
        a.alu_rr(SUB, RAX, R14)
        a.mov_mr(RD('d_used'), RAX)
        a.alu_ri(ADD, RSP, 8)
        a.ret()

        def nxt(n):
            a.alu_ri(ADD, RBX, n)
            a.jmp('next')

        def H(op):
            a.label('h_%02X' % op)

        # JMP
        H(0x01)
        a.movzx_rm16(RAX, M(RBX, 1))
        a.lea(RBX, M(R15, 0, RAX, 1))
        a.jmp('next')
        # JZ / JNZ
        for op, cc in ((0x02, 'ne'), (0x03, 'e')):
            H(op)
            if 'jz_inv' in m:
                cc = 'e' if cc == 'ne' else 'ne'
            a.mov_rm(RAX, M(RBP, 0), 0)
            a.alu_ri(ADD, RBP, 4)
            a.test_rr(RAX, RAX, 0)
            a.jcc(cc, 'jfall_%02X' % op)                     # JZ: 0 でなければ落ちる / JNZ: 0 なら落ちる
            a.movzx_rm16(RAX, M(RBX, 1))
            a.lea(RBX, M(R15, 0, RAX, 1))
            a.jmp('next')
            a.label('jfall_%02X' % op)
            nxt(3)
        # RESP [status ptr len]
        H(0x04)
        a.mov_rm(RCX, M(RBP, 0), 0)
        a.mov_rm(RAX, M(RBP, 4), 0)
        a.mov_rm(RDX, M(RBP, 8), 0)
        a.alu_ri(ADD, RBP, 12)
        if 'noresp' not in m:
            a.lea(RSI, M(RAX, 0, RCX, 1))
            a.alu_rr(CMP, RSI, R13)
            a.jcc('a', 'stop102')
        a.alu_ri(SUB, RDX, 100, 0)
        a.alu_ri(CMP, RDX, 499, 0)
        a.jcc('a', 'stop107')
        a.alu_ri(ADD, RDX, 100, 0)
        a.mov_mr(RD('d_status'), RDX)
        a.lea(RSI, M(R12, 0, RAX, 1))
        a.mov_mr(RD('d_outp'), RSI)
        a.mov_mr(RD('d_outl'), RCX)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.jmp('stop')
        # RESPDB [status]
        H(0x05)
        a.mov_rm(RDX, M(RBP, 0), 0)
        a.alu_ri(ADD, RBP, 4)
        a.alu_ri(CMP, RD('d_have_res'), 0, 1)
        a.jcc('e', 'stop108')
        a.alu_ri(SUB, RDX, 100, 0)
        a.alu_ri(CMP, RDX, 499, 0)
        a.jcc('a', 'stop107')
        a.alu_ri(ADD, RDX, 100, 0)
        a.alu_ri(CMP, RD('d_cerr'), 0, 0)
        a.jcc('ne', 'respdb_err')
        a.mov_mr(RD('d_status'), RDX)
        a.mov_rm(RAX, RD('d_resp_p'))
        a.mov_mr(RD('d_outp'), RAX)
        a.mov_rm(RAX, RD('d_resp_l'))
        a.mov_mr(RD('d_outl'), RAX)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.jmp('stop')
        a.label('respdb_err')
        a.lea(RDI, RD('TMP'))
        a.lea(RSI, RD('s_denied'))
        a.mov_ri32(RCX, 12)
        a.rep_movsb()
        a.mov_rm(RAX, RD('d_cerr'), 0)
        a.call('utoa')
        a.lea(RAX, RD('TMP'))
        a.alu_rr(SUB, RDI, RAX)
        a.mov_mr(RD('d_outl'), RDI)
        a.mov_mr(RD('d_outp'), RAX)
        a.mov_mi32(RD('d_status'), 500)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.jmp('stop')
        # PUSH
        H(0x06)
        a.mov_rm(RAX, M(RBX, 1), 0)
        a.alu_ri(SUB, RBP, 4)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(5)
        # DROP
        H(0x07)
        a.alu_ri(ADD, RBP, 4)
        nxt(1)
        # DUP
        H(0x08)
        a.mov_rm(RAX, M(RBP, 0), 0)
        a.alu_ri(SUB, RBP, 4)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(1)
        # SWAP
        H(0x09)
        a.mov_rm(RAX, M(RBP, 0), 0)
        a.mov_rm(RCX, M(RBP, 4), 0)
        a.mov_mr(M(RBP, 0), RCX, 0)
        a.mov_mr(M(RBP, 4), RAX, 0)
        nxt(1)
        # LGET
        H(0x0A)
        a.movzx_rm8(RAX, M(RBX, 1))
        a.mov_rm(RCX, RD('d_loc'))
        a.mov_rm(RAX, M(RCX, 0, RAX, 4), 0)
        a.alu_ri(SUB, RBP, 4)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(2)
        # LSET
        H(0x0B)
        a.movzx_rm8(RAX, M(RBX, 1))
        a.mov_rm(RCX, RD('d_loc'))
        a.mov_rm(RDX, M(RBP, 0), 0)
        a.mov_mr(M(RCX, 0, RAX, 4), RDX, 0)
        a.alu_ri(ADD, RBP, 4)
        nxt(2)
        # 2 項の演算 (a b → a∘b): ecx = b (上)・[rbp] = a
        def binop(op, body):
            H(op)
            a.mov_rm(RCX, M(RBP, 0), 0)
            a.alu_ri(ADD, RBP, 4)
            body()
            nxt(1)
        binop(0x0C, lambda: a.alu_mr(ADD, M(RBP, 0), RCX, 0))
        binop(0x0D, lambda: a.alu_mr(SUB, M(RBP, 0), RCX, 0))

        def mul():
            a.mov_rm(RAX, M(RBP, 0), 0)
            a.imul_rr(RAX, RCX)
            a.mov_mr(M(RBP, 0), RAX, 0)
        binop(0x0E, mul)

        def divrem(rem):
            def f():
                if 'nodiv' not in m:
                    a.test_rr(RCX, RCX, 0)
                    a.jcc('e', 'stop106')
                a.mov_rm(RAX, M(RBP, 0), 0)
                a.alu_rr(XOR, RDX, RDX, 0)
                a.div_r(RCX)
                a.mov_mr(M(RBP, 0), RDX if rem else RAX, 0)
            return f
        binop(0x0F, divrem(False))
        binop(0x10, divrem(True))
        binop(0x11, lambda: a.alu_mr(AND, M(RBP, 0), RCX, 0))
        binop(0x12, lambda: a.alu_mr(OR, M(RBP, 0), RCX, 0))
        binop(0x13, lambda: a.alu_mr(XOR, M(RBP, 0), RCX, 0))
        binop(0x14, lambda: a.shift_cl(SHL, M(RBP, 0), 0))
        binop(0x15, lambda: a.shift_cl(SHR, M(RBP, 0), 0))
        binop(0x16, lambda: a.shift_cl(ROR, M(RBP, 0), 0))

        def cmpset(cc):
            def f():
                a.mov_rm(RAX, M(RBP, 0), 0)
                a.alu_rr(CMP, RAX, RCX, 0)
                a.setcc(cc, RAX)
                a.movzx_rr8(RAX, RAX)
                a.mov_mr(M(RBP, 0), RAX, 0)
            return f
        binop(0x17, cmpset('e'))
        binop(0x18, cmpset('b'))
        # EQZ
        H(0x19)
        a.mov_rm(RAX, M(RBP, 0), 0)
        a.test_rr(RAX, RAX, 0)
        a.setcc('e', RAX)
        a.movzx_rr8(RAX, RAX)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(1)

        # LD / ST: ea = addr + off (64 bit)。上限 = ea (+幅) が領域の大きさを超えたら 102
        def ea_calc(addr_off):
            a.mov_rm(RAX, M(RBP, addr_off), 0)
            a.mov_rm(RCX, M(RBX, 1), 0)
            a.alu_rr(ADD, RAX, RCX, 0 if 'oob_lo' in m else 1)

        def ea_check(width):
            if 'oob_hi' in m:
                return
            if width == 1:
                a.alu_rr(CMP, RAX, R13)
                a.jcc('ae', 'stop102')
            else:
                a.lea(RDX, M(RAX, 4))
                a.alu_rr(CMP, RDX, R13)
                a.jcc('a', 'stop102')
        def low_check(reg=RAX, site=''):
            """領域の下限 [0, L) への書き込みを止める (111)。102 の検査の後・書く直前。reg = 書き先の先頭。site = 変異 nolow_<site> で個別に外せる"""
            if 'nolow' in m or ('nolow_' + site) in m:
                return
            a.alu_rm(CMP, reg, RD('d_Leff'))
            a.jcc('b', 'stop111')
        H(0x1A)
        ea_calc(0)
        ea_check(1)
        a.movzx_rm8(RAX, M(R12, 0, RAX, 1))
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(5)
        H(0x1B)
        ea_calc(0)
        ea_check(4)
        a.mov_rm(RAX, M(R12, 0, RAX, 1), 0)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(5)
        H(0x1C)
        ea_calc(4)
        ea_check(1)
        low_check(RAX, 'st8')
        a.mov_rm(RDX, M(RBP, 0), 0)
        a.mov_mr8x(M(R12, 0, RAX, 1), RDX)
        a.alu_ri(ADD, RBP, 8)
        nxt(5)
        H(0x1D)
        ea_calc(4)
        ea_check(4)
        low_check(RAX, 'st32')
        a.mov_rm(RDX, M(RBP, 0), 0)
        a.mov_mr(M(R12, 0, RAX, 1), RDX, 0)
        a.alu_ri(ADD, RBP, 8)
        nxt(5)
        # REQ [dst cap] → [len]
        H(0x1E)
        a.mov_rm(RCX, M(RBP, 0), 0)
        a.mov_rm(RAX, M(RBP, 4), 0)
        a.alu_ri(ADD, RBP, 4)
        if 'noreq' not in m:
            a.lea(RDX, M(RAX, 0, RCX, 1))
            a.alu_rr(CMP, RDX, R13)
            a.jcc('a', 'stop102')
        a.movzx_rm8(RDX, M(RBX, 1))
        a.lea(RDX, M(RDX, 0, RDX, 2))
        a.lea(RSI, RD('REQF'))
        a.lea(RSI, M(RSI, 0, RDX, 8))
        a.alu_ri(CMP, M(RSI, 0), 0, 1)
        a.jcc('e', 'req_absent')
        a.mov_rm(R8, M(RSI, 16))
        a.alu_rr(CMP, R8, RCX)
        a.jcc('a', 'req_big')
        a.test_rr(R8, R8)
        a.jcc('e', 'req_cp')
        low_check(RAX, 'req')
        a.label('req_cp')
        a.lea(RDI, M(R12, 0, RAX, 1))
        a.mov_rr(RCX, R8)
        a.mov_rm(RSI, M(RSI, 8))
        a.rep_movsb()
        a.mov_mr(M(RBP, 0), R8, 0)
        nxt(2)
        a.label('req_absent')
        a.mov_mi32(M(RBP, 0), 0xFFFFFFFF, 0)
        nxt(2)
        a.label('req_big')
        a.mov_mi32(M(RBP, 0), 0xFFFFFFFE, 0)
        nxt(2)
        # CALL stmt [argv nargs] → [status]
        H(0x1F)
        a.movzx_rm16(RDI, M(RBX, 1))
        a.mov_rm(RDX, M(RBP, 0), 0)
        a.mov_rm(RSI, M(RBP, 4), 0)
        a.alu_ri(ADD, RBP, 4)
        a.call('do_call')
        a.alu_ri(CMP, RD('d_ferr'), 0, 0)
        a.jcc('ne', 'call_stop')
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(3)
        # CALLD [stmt argv nargs] → [status]
        H(0x20)
        a.mov_rm(RDX, M(RBP, 0), 0)
        a.mov_rm(RSI, M(RBP, 4), 0)
        a.mov_rm(RDI, M(RBP, 8), 0)
        a.alu_ri(ADD, RBP, 8)
        a.call('do_call')
        a.alu_ri(CMP, RD('d_ferr'), 0, 0)
        a.jcc('ne', 'call_stop')
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(1)

        # RESC [col dst cap] → [len]: 直前の CALL の結果の col 番目の列を領域の dst に最大 cap byte。NULL / 列が無い = 0xFFFFFFFF・cap を超える = 0xFFFFFFFE
        H(0x21)
        a.mov_rm(RCX, M(RBP, 0), 0)
        a.mov_rm(RAX, M(RBP, 4), 0)
        a.mov_rm(RDX, M(RBP, 8), 0)
        a.alu_ri(ADD, RBP, 8)
        if 'noresc' not in m:
            a.lea(RSI, M(RAX, 0, RCX, 1))
            a.alu_rr(CMP, RSI, R13)
            a.jcc('a', 'stop102')
        a.alu_rm(CMP, RDX, RD('d_ncols'))
        a.jcc('ae', 'resc_null')
        a.shift_ri(SHL, RDX, 4, 1)
        a.lea(RSI, RD('COLS'))
        a.alu_rr(ADD, RSI, RDX)
        a.mov_rm(R8, M(RSI, 8), 0)
        a.alu_ri(CMP, R8, -1, 0)
        a.jcc('e', 'resc_null')
        a.alu_rr(CMP, R8, RCX, 0)
        a.jcc('a', 'resc_big')
        a.test_rr(R8, R8)
        a.jcc('e', 'resc_cp')
        low_check(RAX, 'resc')
        a.label('resc_cp')
        a.mov_rm(RSI, M(RSI, 0))
        a.lea(RDI, M(R12, 0, RAX, 1))
        a.mov_rr(RCX, R8, 0)
        a.rep_movsb()
        a.mov_mr(M(RBP, 0), R8, 0)
        nxt(1)
        a.label('resc_null')
        a.mov_mi32(M(RBP, 0), 0xFFFFFFFF, 0)
        nxt(1)
        a.label('resc_big')
        a.mov_mi32(M(RBP, 0), 0xFFFFFFFE, 0)
        nxt(1)
        # CPY [dst src n] → []: 領域の中の写し (前から 1 byte ずつ)。範囲が領域を出たら 102
        H(0x22)
        a.mov_rm(RCX, M(RBP, 0), 0)
        a.mov_rm(RSI, M(RBP, 4), 0)
        a.mov_rm(RDI, M(RBP, 8), 0)
        a.alu_ri(ADD, RBP, 12)
        if 'nocpy' not in m:
            a.lea(RAX, M(RSI, 0, RCX, 1))
            a.alu_rr(CMP, RAX, R13)
            a.jcc('a', 'stop102')
            a.lea(RAX, M(RDI, 0, RCX, 1))
            a.alu_rr(CMP, RAX, R13)
            a.jcc('a', 'stop102')
        a.test_rr(RCX, RCX)
        a.jcc('e', 'cpy_go')
        low_check(RDI, 'cpy')
        a.label('cpy_go')
        a.lea(RSI, M(R12, 0, RSI, 1))
        a.lea(RDI, M(R12, 0, RDI, 1))
        a.rep_movsb()
        nxt(1)
        # MEQ [a b n] → [eq]: 領域の 2 つの範囲が n byte 等しいか (n = 0 は 1)
        H(0x23)
        a.mov_rm(RCX, M(RBP, 0), 0)
        a.mov_rm(RDI, M(RBP, 4), 0)
        a.mov_rm(RSI, M(RBP, 8), 0)
        a.alu_ri(ADD, RBP, 8)
        if 'nomeq' not in m:
            a.lea(RAX, M(RSI, 0, RCX, 1))
            a.alu_rr(CMP, RAX, R13)
            a.jcc('a', 'stop102')
            a.lea(RAX, M(RDI, 0, RCX, 1))
            a.alu_rr(CMP, RAX, R13)
            a.jcc('a', 'stop102')
        a.lea(RSI, M(R12, 0, RSI, 1))
        a.lea(RDI, M(R12, 0, RDI, 1))
        a.alu_rr(CMP, RCX, RCX, 0)
        a.repe_cmpsb()
        a.setcc('e', RAX)
        a.movzx_rr8(RAX, RAX)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(1)
        # TXC [] → [status]: 確定 (監査の検査 → COMMIT)。status 0 = 確定した・それ以外 = 5 DB の拒否・6 通信・7 規約違反・12 既に閉じている
        H(0x24)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.alu_ri(CMP, RD('d_fake'), 0, 1)
        a.jcc('ne', 'txc_fk')
        a.call('db_txc')
        a.label('txc_fk')
        a.alu_ri(SUB, RBP, 4)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(1)
        # TXR [] → [status]: 取り消し (ROLLBACK)。以後の CALL は status 12
        H(0x25)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.alu_ri(CMP, RD('d_fake'), 0, 1)
        a.jcc('ne', 'txr_fk')
        a.call('db_txr')
        a.label('txr_fk')
        a.alu_ri(SUB, RBP, 4)
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(1)
        # CALLC stmt [argv nargs] → [status]: CALL + その式の応答と一緒に COMMIT を送る (往復を 1 回に)。確定が断られたら status 5
        H(0x26)
        a.movzx_rm16(RDI, M(RBX, 1))
        a.mov_rm(RDX, M(RBP, 0), 0)
        a.mov_rm(RSI, M(RBP, 4), 0)
        a.alu_ri(ADD, RBP, 4)
        a.mov_mi32(RD('d_cwith'), 1)
        a.call('do_call')
        a.mov_mi32(RD('d_cwith'), 0)
        a.alu_ri(CMP, RD('d_ferr'), 0, 0)
        a.jcc('ne', 'call_stop')
        a.mov_mr(M(RBP, 0), RAX, 0)
        nxt(3)
        a.label('call_stop')
        a.mov_rm(RAX, RD('d_ferr'), 0)
        a.jmp('stop')

        # MORE [cptr clen delay] → []  (続きが在る印。cursor = 領域の [cptr, cptr+clen)・clen <= 64・delay <= 5000 ms。RESP / RESPDB で止める前に置く)
        # もう 1 つの rt.py の H(0x27) と同じ
        H(0x27)
        a.mov_rm(RCX, M(RBP, 0), 0)                          # delay
        a.mov_rm(RDX, M(RBP, 4), 0)                          # clen
        a.mov_rm(RAX, M(RBP, 8), 0)                          # cptr
        a.alu_ri(ADD, RBP, 12)
        if 'nomore' not in m:
            a.alu_ri(CMP, RCX, 5000, 0)
            a.jcc('a', 'stop102')
            a.alu_ri(CMP, RDX, 64, 0)
            a.jcc('a', 'stop102')
            a.lea(RSI, M(RAX, 0, RDX, 1))
            a.alu_rr(CMP, RSI, R13)
            a.jcc('a', 'stop102')
        a.mov_mr(RD('d_delay'), RCX)
        a.mov_mr(RD('d_curl'), RDX)
        a.lea(RSI, M(R12, 0, RAX, 1))
        a.mov_mr(RD('d_curp'), RSI)
        a.mov_mi32(RD('d_more'), 1)
        nxt(1)

        # ---- 手続き (BLEX 3): PROC・PCALL・PRET・LCALL ----
        # PROC nin nout: 実行では何もしない
        H(0x28)
        nxt(3)
        def nofuel():
            if 'nofuel_call' in m:
                a.alu_ri(ADD, R14, 1, 1)
        # PCALL target: 同じ file の手続きを呼ぶ。rsi = 飛び先の PROC の命令・r8 = nin・r9 = nout・rdx = 戻る番地・r10 = 飛び先の code の底
        H(0x29)
        nofuel()
        if 'nodepth' not in m:
            a.alu_ri(CMP, RD('d_fd'), 63 if 'deep63' in m else MAX_FRAMES, 1)
            a.jcc('ae', 'stop110')
        a.movzx_rm16(RAX, M(RBX, 1))
        a.lea(RSI, M(R15, 0, RAX, 1))
        a.movzx_rm8(R8, M(RSI, 1))
        a.movzx_rm8(R9, M(RSI, 2))
        a.lea(RDX, M(RBX, 3))
        a.mov_rr(R10, R15, 1)
        a.jmp('do_enter')
        # LCALL libproc: 共有の部品 (lib) の手続きを呼ぶ
        H(0x2B)
        nofuel()
        if 'nodepth' not in m:
            a.alu_ri(CMP, RD('d_fd'), 63 if 'deep63' in m else MAX_FRAMES, 1)
            a.jcc('ae', 'stop110')
        a.movzx_rm16(RAX, M(RBX, 1))
        a.lea(RCX, RD('LIBP'))
        a.mov_rm(RAX, M(RCX, 0, RAX, 4), 0)
        a.mov_rm(R10, RD('d_libcode'))
        a.lea(RSI, M(R10, 0, RAX, 1))
        a.movzx_rm8(R8, M(RSI, 1))
        a.movzx_rm8(R9, M(RSI, 2))
        a.lea(RDX, M(RBX, 3))
        a.label('do_enter')
        a.mov_rr(R11, RSI, 1)                                 # 飛び先
        a.mov_rm(RAX, RD('d_fd'))
        a.shift_ri(SHL, RAX, 6, 1)
        a.lea(RDI, BUF(OFF_FRAMES))
        a.alu_rr(ADD, RDI, RAX)                               # この呼びの記録
        a.lea(RCX, M(RBP, 0, R8, 4))                          # 呼ぶ側の stack (引数を取り除いた後)
        a.mov_mr(M(RDI, 0), RDX)                              # 戻る番地
        a.mov_mr(M(RDI, 8), RCX)
        a.mov_mr(M(RDI, 16), R15)                             # 呼ぶ側の code の底
        a.mov_rm(RCX, RD('d_loc'))
        a.mov_mr(M(RDI, 24), RCX)                             # 呼ぶ側の局所
        a.mov_mr(M(RDI, 32), R9)                              # この手続きの nout
        a.alu_ri(ADD, RD('d_fd'), 1, 1)
        if 'locshare' not in m:
            a.mov_rm(RCX, RD('d_fd'))
            a.shift_ri(SHL, RCX, 7, 1)
            a.lea(RDI, BUF(OFF_LOCS))
            a.alu_rr(ADD, RDI, RCX)
            a.mov_mr(RD('d_loc'), RDI)                        # 新しい frame の局所 (0 で初期化)
            a.alu_rr(XOR, RAX, RAX, 0)
            a.mov_ri32(RCX, 32)
            a.rep_stosd()
        a.mov_rm(RCX, RD('d_fd'))
        a.shift_ri(SHL, RCX, 10, 1)
        a.lea(RDI, BUF(OFF_FSTK + 0x400))
        a.alu_rr(ADD, RDI, RCX)
        a.mov_rr(RAX, R8, 1)
        a.shift_ri(SHL, RAX, 2, 1)
        a.alu_rr(SUB, RDI, RAX)                               # 新しい frame の stack の頂 (引数 nin 個分を空ける)
        a.mov_rr(RAX, RDI, 1)
        a.mov_rr(RSI, RBP, 1)
        a.mov_rr(RCX, R8, 1)
        if 'argshort' in m:
            a.test_rr(RCX, RCX)
            a.jcc('e', 'argshort_0')
            a.alu_ri(SUB, RCX, 1, 1)
            a.label('argshort_0')
        a.rep_movsd()                                         # 呼ぶ側の stack の上の nin 個を、順序を保って写す
        a.mov_rr(RBP, RAX, 1)
        a.mov_rr(R15, R10, 1)
        a.mov_rr(RBX, R11, 1)
        a.jmp('next')
        # PRET: 上の nout 個を呼んだ側の stack へ戻して、戻る番地へ
        H(0x2A)
        nofuel()
        a.mov_rm(RAX, RD('d_fd'))
        a.test_rr(RAX, RAX, 1)
        a.jcc('e', 'h_bad')                                   # main の PRET (検証が通った file では起きない)
        a.alu_ri(SUB, RAX, 1, 1)
        a.mov_mr(RD('d_fd'), RAX)
        a.shift_ri(SHL, RAX, 6, 1)
        a.lea(R10, BUF(OFF_FRAMES))
        a.alu_rr(ADD, R10, RAX)
        a.mov_rm(R9, M(R10, 32))
        if 'pretcount' in m:
            a.alu_ri(SUB, R9, 1, 1)
        a.mov_rm(RAX, M(R10, 8))
        a.mov_rr(RCX, R9, 1)
        a.shift_ri(SHL, RCX, 2, 1)
        a.alu_rr(SUB, RAX, RCX)                               # 戻した後の呼ぶ側の stack の頂
        a.mov_rr(RSI, RBP, 1)
        a.mov_rr(RDI, RAX, 1)
        a.mov_rr(RCX, R9, 1)
        a.rep_movsd()
        a.mov_rr(RBP, RAX, 1)
        a.mov_rm(RBX, M(R10, 0))
        a.mov_rm(R15, M(R10, 16))
        a.mov_rm(RCX, M(R10, 24))
        a.mov_mr(RD('d_loc'), RCX)
        a.jmp('next')
        # do_call: edi = 式, esi = argv, edx = 引数の数 → eax = status (0 = 成功)。d_ferr に止める番号
        a.label('do_call')
        a.alu_ri(SUB, RSP, 8)
        a.mov_rr(R11, RDI, 0)
        a.mov_rm(R8, RD('d_nst'), 0)
        a.lea(R9, BUF(OFF_BIN + 56))
        a.alu_rr(XOR, RAX, RAX, 0)
        a.label('dc_find')
        a.alu_rr(CMP, RAX, R8, 0)
        a.jcc('ae', 'dc_nf')
        a.movzx_rm16(R10, M(R9, 0, RAX, 4))
        a.alu_rr(CMP, R10, RDI, 0)
        a.jcc('ne', 'dc_fnext')
        if 'reservedcall' not in m:
            a.alu_ri(CMP, RDI, 0xEFFF, 0)                    # 予約の行 (取り込み・期待する L) は式として呼べない
            a.jcc('e', 'dc_nf')
            a.alu_ri(CMP, RDI, 0xF000, 0)
            a.jcc('ae', 'dc_nf')
        a.jmp('dc_found')
        a.label('dc_fnext')
        a.inc_r(RAX, 0)
        a.jmp('dc_find')
        a.label('dc_nf')
        if 'nostmt' not in m:
            a.mov_mi32(RD('d_ferr'), 103)
            a.alu_rr(XOR, RAX, RAX, 0)
            a.alu_ri(ADD, RSP, 8)
            a.ret()
        a.label('dc_found')
        if 'nostmt' not in m:
            a.movzx_rm16(R10, M(R9, 2, RAX, 4))
            a.alu_rr(CMP, R10, RDX, 0)
            a.jcc('ne', 'dc_104')
        if 'noargv' not in m:
            a.lea(RAX, M(RSI, 0, RDX, 8))
            a.alu_rr(CMP, RAX, R13)
            a.jcc('a', 'dc_102')
        # --- 土台 (この実行系) が持つ、口ごとの式の許可の表 (口の id・式の番号・引数の数) との照合 ---
        if 'noallow' not in m:
            a.alu_ri(CMP, RD('d_fake'), 0, 1)                # 試験用の経路 (/_run) は許可の表を見ない
            a.jcc('ne', 'al_ok')
            a.mov_rm(RAX, BUF(OFF_BIN + 8), 0)               # 口の id (検証が 0 でない事を確かめた)
            a.lea(R9, RD('ALLOW'))
            a.label('al_loop')
            a.mov_rm(R10, M(R9, 0), 0)
            a.test_rr(R10, R10, 0)
            a.jcc('e', 'dc_109')
            a.alu_rr(CMP, R10, RAX, 0)
            a.jcc('ne', 'al_next')
            a.movzx_rm16(R10, M(R9, 4))
            a.alu_rr(CMP, R10, RDI, 0)
            a.jcc('ne', 'al_next')
            a.movzx_rm16(R10, M(R9, 6))
            a.alu_rr(CMP, R10, RDX, 0)
            a.jcc('e', 'al_ok')
            a.label('al_next')
            a.alu_ri(ADD, R9, 8)
            a.jmp('al_loop')
            a.label('al_ok')
        a.lea(R9, M(R12, 0, RSI, 1))                        # argv の実際の番地
        a.mov_rr(R8, RDX, 0)
        a.label('dc_arg')
        a.test_rr(R8, R8, 0)
        a.jcc('e', 'dc_args_done')
        a.mov_rm(RAX, M(R9, 0), 0)
        a.mov_rm(RCX, M(R9, 4), 0)
        if 'noargv' not in m:
            a.lea(R10, M(RAX, 0, RCX, 1))
            a.alu_rr(CMP, R10, R13)
            a.jcc('a', 'dc_102')
        a.alu_ri(ADD, R9, 8)
        a.dec_m(R8, 0)
        a.jmp('dc_arg')
        a.label('dc_args_done')
        a.mov_mr(RD('d_stmt'), R11)
        a.mov_mr(RD('d_nargs'), RDX)
        a.lea(RAX, M(R12, 0, RSI, 1))
        a.mov_mr(RD('d_argv'), RAX)
        a.alu_ri(CMP, RD('d_fake'), 0, 1)
        a.jcc('ne', 'dc_fake')
        a.call('db_call')
        a.label('dc_fk_ret')
        a.mov_rm(RAX, RD('d_cerr'), 0)
        a.alu_ri(ADD, RSP, 8)
        a.ret()
        a.label('dc_fake')
        a.call('fake_call')
        a.jmp('dc_fk_ret')
        a.label('dc_109')
        a.mov_mi32(RD('d_ferr'), 109)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.alu_ri(ADD, RSP, 8)
        a.ret()
        a.label('dc_104')
        a.mov_mi32(RD('d_ferr'), 104)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.alu_ri(ADD, RSP, 8)
        a.ret()
        a.label('dc_102')
        a.mov_mi32(RD('d_ferr'), 102)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.alu_ri(ADD, RSP, 8)
        a.ret()

    # ---------------------------------------------------------------- 要求の処理
    def request(self):
        a = self.a
        # ---- 1 回分: 検証 → (領域の用意) → 実行 ----
        a.label('one_pass')
        a.alu_ri(SUB, RSP, 8)
        a.mov_mi32(RD('d_have_res'), 0)
        a.mov_mi32(RD('d_cerr'), 0)
        a.mov_mi32(RD('d_ferr'), 0)
        a.mov_mi32(RD('d_cwith'), 0)
        a.mov_mi32(RD('d_resp_p'), 0)
        a.mov_mi32(RD('d_resp_l'), 0)
        a.mov_mi32(RD('d_code'), 0)
        a.mov_mi32(RD('d_more'), 0)
        a.mov_mi32(RD('d_ncols'), 0)
        a.call('verify')
        a.mov_mr(RD('d_vrc'), RAX)
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'op_rejected')
        a.alu_ri(CMP, RD('d_mode'), 1)
        a.jcc('e', 'op_vonly')
        # 領域の用意: lib を使う口 (L > 0) は [L, 領域の大きさ) だけ 0 で埋める (lib の data は [0, L) にそのまま残っている)。
        # lib を使わない口 (L = 0) は全部を 0 で埋めて data を 0 番地に置く (その時 lib の data は消える → 印を立て、次の L > 0 の要求の前に 1 度だけ写し直す)
        a.alu_ri(CMP, RD('d_Leff'), 0, 1)
        a.jcc('ne', 'op_lib')
        if 'nozero' not in self.mut:
            a.lea(RDI, BUF(OFF_REG))
            a.mov_rm(RCX, RD('d_rs'))
            a.alu_rr(XOR, RAX, RAX, 0)
            a.rep_stosb()
        a.mov_rm(RSI, RD('d_cb'))
        a.alu_rm(ADD, RSI, RD('d_cl'))
        a.lea(RDI, BUF(OFF_REG))
        a.mov_rm(RCX, RD('d_dl'))
        a.rep_movsb()
        a.alu_ri(CMP, RD('d_libL'), 0, 1)
        a.jcc('e', 'op_reg_done')
        a.mov_mi32(RD('d_libdirty'), 1)
        a.jmp('op_reg_done')
        a.label('op_lib')
        a.alu_ri(CMP, RD('d_libdirty'), 0, 1)
        a.jcc('e', 'op_lib_ok')
        if 'nolibdirty' not in self.mut:
            a.mov_rm(RSI, RD('d_libdata'))
            a.lea(RDI, BUF(OFF_REG))
            a.mov_rm(RCX, RD('d_libL'))
            a.rep_movsb()
        a.mov_mi32(RD('d_libdirty'), 0)
        a.label('op_lib_ok')
        if 'nozero' not in self.mut:
            a.lea(RDI, BUF(OFF_REG))
            a.alu_rm(ADD, RDI, RD('d_Leff'))
            a.mov_rm(RCX, RD('d_rs'))
            a.alu_rm(SUB, RCX, RD('d_Leff'))
            a.alu_rr(XOR, RAX, RAX, 0)
            a.rep_stosb()
        a.mov_rm(RSI, RD('d_cb'))
        a.alu_rm(ADD, RSI, RD('d_cl'))
        a.lea(RDI, BUF(OFF_REG))
        a.alu_rm(ADD, RDI, RD('d_Leff'))
        a.mov_rm(RCX, RD('d_dl'))
        a.rep_movsb()
        a.label('op_reg_done')
        a.lea(RDI, RD('LOC'))
        a.mov_ri32(RCX, 32)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.rep_stosd()
        a.call('interp')
        a.alu_ri(CMP, RD('d_fake'), 0, 1)
        a.jcc('ne', 'op_done')
        a.mov_rm(RAX, RD('d_code'))
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'op_done')
        a.lea(RDI, RD('TMP'))
        a.lea(RSI, RD('s_vm'))
        a.mov_ri32(RCX, 9)
        a.rep_movsb()
        a.mov_rm(RAX, RD('d_code'), 0)
        a.call('utoa')
        a.jmp('op_text')
        a.label('op_rejected')
        a.alu_ri(CMP, RD('d_fake'), 0, 1)
        a.jcc('ne', 'op_done')                                # 試験用の経路 (/_run) は、番号を d_vrc・d_vpc から自分で書く
        a.mov_rr(R9, RAX, 0)
        a.lea(RDI, RD('TMP'))
        a.lea(RSI, RD('s_rej'))
        a.mov_ri32(RCX, 20)
        a.rep_movsb()
        a.mov_rr(RAX, R9, 0)
        a.call('utoa')
        a.lea(RSI, RD('s_pc'))
        a.mov_ri32(RCX, 4)
        a.rep_movsb()
        a.mov_rm(RAX, RD('d_vpc'), 0)
        a.call('utoa')
        a.mov_mi32(RD('d_used'), 0)
        a.label('op_text')
        a.lea(RAX, RD('TMP'))
        a.alu_rr(SUB, RDI, RAX)
        a.mov_mr(RD('d_outl'), RDI)
        a.mov_mr(RD('d_outp'), RAX)
        a.mov_mi32(RD('d_status'), 500)
        a.jmp('op_done')
        a.label('op_vonly')
        a.mov_mi32(RD('d_status'), 200)
        a.mov_mi32(RD('d_outl'), 0)
        a.mov_mi32(RD('d_used'), 0)
        a.label('op_done')
        a.alu_ri(ADD, RSP, 8)
        a.ret()
        self.lib_funcs()

    def lib_funcs(self):
        """lib の install (起動で 1 度だけ)・試験用の偽の CALL"""
        a = self.a
        # fake_call: 試験用の偽の環境の CALL / CALLD / CALLC (本物の DB には繋がない)。結果 = 列 0 空・列 1..3 = "s<式の番号>c<i>n<引数の数>"・列 4 以降は NULL
        a.label('fake_call')
        a.alu_ri(SUB, RSP, 8)
        a.mov_mi32(RD('d_have_res'), 1)
        a.mov_mi32(RD('d_cerr'), 0)
        a.lea(RDI, BUF(OFF_FAKE))
        a.lea(RAX, RD('COLS'))
        a.mov_mr(M(RAX, 0), RDI)
        a.mov_mi32(M(RAX, 8), 0)
        a.mov_ri32(R10, 1)
        a.label('fk_lp')
        a.alu_ri(CMP, R10, 4, 0)
        a.jcc('ae', 'fk_done')
        a.mov_rr(R9, RDI, 1)
        a.mov_mi8(M(RDI, 0), 0x73)                            # 's'
        a.alu_ri(ADD, RDI, 1, 1)
        a.mov_rm(RAX, RD('d_stmt'), 0)
        a.call('utoa')
        a.mov_mi8(M(RDI, 0), 0x63)                            # 'c'
        a.mov_rr(RAX, R10, 0)
        a.alu_ri(ADD, RAX, 48, 0)
        a.mov_mr8x(M(RDI, 1), RAX)
        a.mov_mi8(M(RDI, 2), 0x6E)                            # 'n'
        a.alu_ri(ADD, RDI, 3, 1)
        a.mov_rm(RAX, RD('d_nargs'), 0)
        a.call('utoa')
        a.lea(RAX, RD('COLS'))
        a.mov_rr(RDX, R10, 1)
        a.shift_ri(SHL, RDX, 4, 1)
        a.alu_rr(ADD, RAX, RDX)
        a.mov_mr(M(RAX, 0), R9)
        a.mov_rr(RDX, RDI, 1)
        a.alu_rr(SUB, RDX, R9)
        a.mov_mr(M(RAX, 8), RDX)
        a.inc_r(R10, 0)
        a.jmp('fk_lp')
        a.label('fk_done')
        a.mov_mi32(RD('d_ncols'), 4)
        a.lea(RAX, RD('COLS'))
        a.mov_rm(RDX, M(RAX, 16))
        a.mov_mr(RD('d_resp_p'), RDX)
        a.mov_rm(RDX, M(RAX, 24))
        a.mov_mr(RD('d_resp_l'), RDX)
        a.alu_ri(ADD, RSP, 8)
        a.ret()
        # lib_install: 組み込まれた lib の binary を、この実行系自身の検証器で 1 度だけ検証 (lib なし = d_nlibp 0・d_libL 0 の状態) し、
        # 命令の列を固定の場所 (OFF_LIBBIN) に置き、手続きの頭の表 LIBP を作り、data を領域の 0 番地へ写す。eax = 0 (lib 無しも 0)・それ以外 = 検証の番号
        a.label('lib_install')
        a.alu_ri(SUB, RSP, 8)
        a.mov_mi32(RD('d_nlibp'), 0)
        a.mov_mi32(RD('d_libL'), 0)
        a.mov_mi32(RD('d_libdirty'), 0)
        a.mov_mi32(RD('d_libcode'), 0)
        a.mov_mi32(RD('d_Leff'), 0)
        if not self.lib:
            a.alu_rr(XOR, RAX, RAX, 0)
            a.alu_ri(ADD, RSP, 8)
            a.ret()
            return
        n = len(self.lib)
        a.lea(RSI, RD('LIBBIN'))
        a.lea(RDI, BUF(OFF_BIN))
        a.mov_ri32(RCX, n)
        a.mov_mr(RD('d_binlen'), RCX)
        a.rep_movsb()
        a.call('verify')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'li_ret')
        a.mov_rm(R15, RD('d_cb'))
        a.mov_rm(R13, RD('d_cl'))
        a.alu_rr(XOR, RCX, RCX, 0)
        a.alu_rr(XOR, R8, R8, 0)
        a.lea(R9, RD('OPTAB'))
        a.lea(R10, RD('LIBP'))
        a.label('li_scan')
        a.alu_rr(CMP, RCX, R13, 0)
        a.jcc('ae', 'li_scanned')
        a.movzx_rm8(RAX, M(R15, 0, RCX, 1))
        a.movzx_rm8(RDX, M(R9, 0, RAX, 4))
        a.alu_ri(CMP, RAX, 0x28, 0)
        a.jcc('ne', 'li_nx')
        a.mov_mr(M(R10, 0, R8, 4), RCX, 0)
        a.inc_r(R8, 0)
        a.label('li_nx')
        a.alu_rr(ADD, RCX, RDX, 0)
        a.jmp('li_scan')
        a.label('li_scanned')
        a.mov_mr(RD('d_nlibp'), R8)
        a.lea(RSI, BUF(OFF_BIN))
        a.lea(RDI, BUF(OFF_LIBBIN))
        a.mov_rm(RCX, RD('d_binlen'))
        a.rep_movsb()
        a.mov_rm(RAX, RD('d_cb'))
        a.lea(RDX, BUF(OFF_BIN))
        a.alu_rr(SUB, RAX, RDX)
        a.lea(RDX, BUF(OFF_LIBBIN))
        a.alu_rr(ADD, RAX, RDX)
        a.mov_mr(RD('d_libcode'), RAX)                        # lib の命令の列の先頭
        a.mov_rr(RSI, RAX)
        a.alu_rm(ADD, RSI, RD('d_cl'))
        a.mov_mr(RD('d_libdata'), RSI)                        # lib の data の先頭
        a.mov_rm(RCX, RD('d_dl'))
        a.mov_mr(RD('d_libL'), RCX)
        if 'libnodata' not in self.mut:
            a.lea(RDI, BUF(OFF_REG))
            a.rep_movsb()
        a.alu_rr(XOR, RAX, RAX, 0)
        a.label('li_ret')
        a.alu_ri(ADD, RSP, 8)
        a.ret()

    def jump_table(self):
        a = self.a
        a.align(4)
        a.label('JT')
        for op in range(256):
            lab = 'h_%02X' % op
            a.dd_rel(lab if lab in a.labels else 'h_bad', 'JT')


def build_exe(path, mut=(), gadget=False):
    n = NVM(mut=mut, gadget=gadget)
    img = n.build()
    exe, info = img.build()
    info['data_labels'] = dict(n.d.labels)
    info['off_reg'] = OFF_REG
    m = n.marks
    info['verify_bytes'] = m['verify_end'][0] - m['verify_start'][0]
    info['verify_instr'] = m['verify_end'][1] - m['verify_start'][1]
    info['interp_bytes'] = m['interp_end'][0] - m['interp_start'][0]
    info['interp_instr'] = m['interp_end'][1] - m['interp_start'][1]
    info['sha_bytes'] = m['sha_end'][0] - m['sha_start'][0]
    info['sha_instr'] = m['sha_end'][1] - m['sha_start'][1]
    info['rest_bytes'] = m['rest_end'][0] - m['rest_start'][0]
    info['rest_instr'] = m['rest_end'][1] - m['rest_start'][1]
    with open(path, 'wb') as f:
        f.write(exe)
    return info


if __name__ == '__main__':
    import os
    from bled.runtime import osplat
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bin', osplat.P.exe('blex_exec'))
    print(build_exe(out))
