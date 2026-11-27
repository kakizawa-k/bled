# ed25519_asm.py -- Ed25519 (RFC 8032 5.1.7・pure・context なし) の「検証」だけを、自前の x86-64 の機械語で書く。署名 (秘密鍵を使う側) は作らない。
#
# ABI (固定):  ed_verify
#   RCX = 公開鍵 32 byte の番地・RDX = 署名 64 byte の番地 (R の 32 byte + S の 32 byte)・R8 = 文の番地・R9 = 文の長さ
#   RAX = 0 (正しい署名) / 1 (正しくない: S >= L・公開鍵の復号に失敗・R の符号化が合わない・長さが 3000 を超える)
#   rbx rbp r12〜r15 は保つ (rsi rdi rcx rdx r8〜r11 は壊す)。API は呼ばない。再入しない (作業の memory は ED_ の data)。
#
# 作り: host (self) が a (Asm)・d (Data)・fn(name, save=True)・endfn(save=True) を持つ (HashMixin と同じ)。ed_data() が data、ed_funcs() が関数を出す。
#   ED_STRICT = True (既定): RFC 8032 の通り、y >= p の公開鍵・x = 0 で符号の bit が 1 の公開鍵を、不正とする。False: この 2 つの検査を外す (ref10 = OpenSSL の復号と同じ)。
# 内部の関数 (ed_fe_* ed_pt_add ed_sha512 ed_decode) は、frame を持たない。rdi/rsi/rdx = 引数・rax rcx rdx rsi rdi r8〜r11 は壊す・rbx rbp r12〜r15 は保つ (使う物は push/pop)。
import math
import struct

from bled.runtime.x64y import *

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P
SQRTM1 = pow(2, (P - 1) // 4, P)
MASK64 = (1 << 64) - 1


def _recover_x(y, sign):
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P:
        x = x * SQRTM1 % P
    assert (x * x - x2) % P == 0
    if x & 1 != sign:
        x = P - x
    return x


BY = 4 * pow(5, P - 2, P) % P
BX = _recover_x(BY, 0)
assert (BY | ((BX & 1) << 255)).to_bytes(32, 'little') == b'\x58' + b'\x66' * 31      # RFC 8032 の B の符号化


def _primes(n):
    out, k = [], 2
    while len(out) < n:
        if all(k % q for q in out if q * q <= k):
            out.append(k)
        k += 1
    return out


def _icbrt(n):
    x = 1 << ((n.bit_length() + 2) // 3)
    while True:
        y = (2 * x + n // (x * x)) // 3
        if y >= x:
            return x
        x = y


SHA_K = [_icbrt(p << 192) & MASK64 for p in _primes(80)]
SHA_IV = [math.isqrt(p << 128) & MASK64 for p in _primes(8)]


def RD(name, add=0):
    return RIP(name, add)


class Ed25519Mixin:
    ED_STRICT = True

    # ------------------------------------------------------------ data
    def ed_data(self):
        d = self.d
        le = lambda x: x.to_bytes(32, 'little')
        d.add('ED_P', le(P))
        d.add('ED_L', le(L))
        d.add('ED_D', le(D))
        d.add('ED_D2', le(2 * D % P))
        d.add('ED_I', le(SQRTM1))
        d.add('ED_ONE', le(1))
        d.add('ED_ZERO', bytes(32))
        d.add('ED_EINV', le(P - 2))                 # 逆元の指数
        d.add('ED_ESQ', le((P + 3) // 8))           # 平方根の指数
        d.add('ED_IV', b''.join(struct.pack('<Q', v) for v in SHA_IV))
        d.add('ED_K512', b''.join(struct.pack('<Q', v) for v in SHA_K))
        d.add('ED_TAB', bytes(128) + le(BX) + le(BY) + le(1) + le(BX * BY % P) + bytes(256))   # [0] 未使用 [1] = B [2] = -A [3] = B + (-A)  (X Y Z T)
        d.add('ED_ACC', bytes(128))
        d.add('ED_SC', bytes(32 * 12))              # 体の作業 (点の加算・復号で使う)
        d.add('ED_T', bytes(64))                    # fe_mul の積 (512 bit)
        d.add('ED_PW', bytes(32))                   # fe_pow の途中
        d.add('ED_MSG', bytes(3200))                # R || A || M と padding (64 + 3000 + padding <= 3200)
        d.add('ED_KB', bytes(96))                   # SHA-512 の出力 64 byte + k mod L の作業 32 byte
        d.add('ED_HST', bytes(64))
        d.add('ED_S', bytes(64))
        d.add('ED_W', bytes(640))

    # ------------------------------------------------------------ 道具
    def _ed_fe(self, fn, dst, x, y):
        a = self.a
        a.lea(RDI, dst)
        a.lea(RSI, x)
        a.lea(RDX, y)
        a.call(fn)

    @staticmethod
    def _sc(n):
        return RD('ED_SC', 32 * n)

    def _ror3(self, dst, src, tmp, r1, r2, r3):
        a = self.a
        a.mov_rr(dst, src)
        a.shift_ri(ROR, dst, r1, 1)
        for r in (r2, r3):
            a.mov_rr(tmp, src)
            a.shift_ri(ROR, tmp, r, 1)
            a.alu_rr(XOR, dst, tmp)

    # ------------------------------------------------------------ 関数
    def ed_funcs(self):
        self._ed_fe_funcs()
        self._ed_sha_funcs()
        self._ed_pt_funcs()
        self._ed_decode_func()
        self._ed_verify_func()

    # ---- 体 GF(2^255-19): 4 x 64 bit の limb・値は [0, 2^256) のゆるい形 (2^256 = 38)
    def _ed_fe_funcs(self):
        a = self.a
        # ed_fe_add: [rdi] = [rsi] + [rdx]
        a.label('ed_fe_add')
        a.mov_rm(RAX, M(RSI, 0))
        a.alu_rm(ADD, RAX, M(RDX, 0))
        for i, r in ((1, R8), (2, R9), (3, R10)):
            a.mov_rm(r, M(RSI, 8 * i))
            a.alu_rm(ADC, r, M(RDX, 8 * i))
        for _ in range(2):                                   # 桁あふれの 38 を 2 度足す (3 度目は起きない)
            a.alu_rr(SBB, RCX, RCX)
            a.alu_ri(AND, RCX, 38, 0)
            a.alu_rr(ADD, RAX, RCX)
            for r in (R8, R9, R10):
                a.alu_ri(ADC, r, 0)
        self._ed_store4()
        # ed_fe_sub: [rdi] = [rsi] - [rdx]
        a.label('ed_fe_sub')
        a.mov_rm(RAX, M(RSI, 0))
        a.alu_rm(SUB, RAX, M(RDX, 0))
        for i, r in ((1, R8), (2, R9), (3, R10)):
            a.mov_rm(r, M(RSI, 8 * i))
            a.alu_rm(SBB, r, M(RDX, 8 * i))
        for _ in range(2):
            a.alu_rr(SBB, RCX, RCX)
            a.alu_ri(AND, RCX, 38, 0)
            a.alu_rr(SUB, RAX, RCX)
            for r in (R8, R9, R10):
                a.alu_ri(SBB, r, 0)
        self._ed_store4()
        # ed_fe_mul: [rdi] = [rsi] * [rdx]  (別名でもよい)
        a.label('ed_fe_mul')
        a.push(RDI)
        a.lea(RDI, RD('ED_T'))
        a.alu_rr(XOR, RAX, RAX)
        a.mov_ri32(RCX, 8)
        a.rep_stosq()
        a.lea(RDI, RD('ED_T'))
        a.mov_rr(R8, RDX)
        a.alu_rr(XOR, R11, R11, 0)
        row, col, red, fold = [a.new(s) for s in ('mrow', 'mcol', 'mred', 'mfold')]
        a.label(row)
        a.mov_rm(R9, M(R8, 0, R11, 8))
        a.alu_rr(XOR, R10, R10, 0)
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label(col)
        a.mov_rm(RAX, M(RSI, 0, RCX, 8))
        a.mul_r(R9)
        a.alu_rm(ADD, RAX, M(RDI, 0, RCX, 8))
        a.alu_ri(ADC, RDX, 0)
        a.alu_rr(ADD, RAX, R10)
        a.alu_ri(ADC, RDX, 0)
        a.mov_mr(M(RDI, 0, RCX, 8), RAX)
        a.mov_rr(R10, RDX)
        a.inc_r(RCX, 1)
        a.alu_ri(CMP, RCX, 4)
        a.jcc('b', col)
        a.mov_mr(M(RDI, 32), R10)
        a.alu_ri(ADD, RDI, 8)
        a.inc_r(R11, 1)
        a.alu_ri(CMP, R11, 4)
        a.jcc('b', row)
        a.lea(RSI, RD('ED_T'))                               # 上の 256 bit x 38 を下に足す
        a.mov_ri32(R9, 38)
        a.alu_rr(XOR, R10, R10, 0)
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label(red)
        a.mov_rm(RAX, M(RSI, 32, RCX, 8))
        a.mul_r(R9)
        a.alu_rm(ADD, RAX, M(RSI, 0, RCX, 8))
        a.alu_ri(ADC, RDX, 0)
        a.alu_rr(ADD, RAX, R10)
        a.alu_ri(ADC, RDX, 0)
        a.mov_mr(M(RSI, 0, RCX, 8), RAX)
        a.mov_rr(R10, RDX)
        a.inc_r(RCX, 1)
        a.alu_ri(CMP, RCX, 4)
        a.jcc('b', red)
        a.label(fold)                                        # 残りの桁あふれ x 38 を足す (繰り返す)
        a.imul_rri(RAX, R10, 38)
        a.alu_rr(XOR, R10, R10, 0)
        a.alu_mr(ADD, M(RSI, 0), RAX)
        for i in (1, 2, 3):
            a.alu_ri(ADC, M(RSI, 8 * i), 0)
        a.alu_ri(ADC, R10, 0)
        a.jcc('ne', fold)
        a.pop(RDI)
        a.mov_ri32(RCX, 4)
        a.rep_movsq()
        a.ret()
        # ed_fe_canon: [rdi] を [0, p) の形に (p を引ける間引く)
        a.label('ed_fe_canon')
        cl, dn = a.new('cn'), a.new('cnd')
        a.label(cl)
        a.mov_rm(RAX, M(RDI, 0))
        a.mov_rm(RCX, M(RDI, 8))
        a.mov_rm(RDX, M(RDI, 16))
        a.mov_rm(R8, M(RDI, 24))
        for r, i, op in ((RAX, 0, SUB), (RCX, 1, SBB), (RDX, 2, SBB), (R8, 3, SBB)):
            a.alu_rm(op, r, RD('ED_P', 8 * i))
        a.jcc('b', dn)
        for r, i in ((RAX, 0), (RCX, 1), (RDX, 2), (R8, 3)):
            a.mov_mr(M(RDI, 8 * i), r)
        a.jmp(cl)
        a.label(dn)
        a.ret()
        # ed_fe_iszero: [rdi] を canon にして、rax = 4 つの limb の OR (0 なら 0 の値)
        a.label('ed_fe_iszero')
        a.call('ed_fe_canon')
        a.mov_rm(RAX, M(RDI, 0))
        for i in (1, 2, 3):
            a.alu_rm(OR, RAX, M(RDI, 8 * i))
        a.ret()
        # ed_fe_pow: [rdi] = [rsi] ^ [rdx]  (指数は 256 bit の定数・上の bit から square-and-multiply)
        a.label('ed_fe_pow')
        for r in (RBX, R12, R13, R14):
            a.push(r)
        a.mov_rr(R12, RDX)
        a.mov_rr(R13, RSI)
        a.mov_rr(R14, RDI)
        a.lea(RDI, RD('ED_PW'))
        a.alu_rr(XOR, RAX, RAX)
        a.mov_ri32(RCX, 4)
        a.rep_stosq()
        a.mov_mi32(RD('ED_PW'), 1)
        a.mov_ri32(RBX, 255)
        lp, sk = a.new('pw'), a.new('pws')
        a.label(lp)
        a.lea(RDI, RD('ED_PW'))
        a.mov_rr(RSI, RDI)
        a.mov_rr(RDX, RDI)
        a.call('ed_fe_mul')
        a.mov_rr(RCX, RBX)
        a.shift_ri(SHR, RCX, 6, 1)
        a.mov_rm(RAX, M(R12, 0, RCX, 8))
        a.mov_rr(RCX, RBX)
        a.shift_cl(SHR, RAX, 1)
        a.test_ri(RAX, 1)
        a.jcc('e', sk)
        a.lea(RDI, RD('ED_PW'))
        a.mov_rr(RSI, RDI)
        a.mov_rr(RDX, R13)
        a.call('ed_fe_mul')
        a.label(sk)
        a.alu_ri(SUB, RBX, 1)
        a.jcc('ae', lp)
        a.mov_rr(RDI, R14)
        a.lea(RSI, RD('ED_PW'))
        a.mov_ri32(RCX, 4)
        a.rep_movsq()
        for r in (R14, R13, R12, RBX):
            a.pop(r)
        a.ret()

    def _ed_store4(self):
        a = self.a
        for r, i in ((RAX, 0), (R8, 1), (R9, 2), (R10, 3)):
            a.mov_mr(M(RDI, 8 * i), r)
        a.ret()

    # ---- SHA-512 (標準どおり)
    def _ed_sha_funcs(self):
        a = self.a
        # ed_sha512: rdi = 出力 (64 byte)・rsi = 入力の buffer (n byte が入っていて、後ろに padding の余白 144 byte)・rdx = n。buffer の中で padding する
        a.label('ed_sha512')
        for r in (RBX, R12, R13, R14):
            a.push(r)
        a.mov_rr(R12, RDI)
        a.mov_rr(R13, RSI)
        a.lea(RBX, M(RDX, 144))
        a.alu_ri(AND, RBX, -128)                              # 全体の長さ = ((n + 144) >> 7) << 7
        a.lea(R14, M(RSI, 0, RBX, 1))
        a.lea(RDI, M(RSI, 0, RDX, 1))
        a.mov_rr(RCX, RBX)
        a.alu_rr(SUB, RCX, RDX)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.rep_stosb()
        a.mov_mi8(M(RSI, 0, RDX, 1), 0x80)
        a.shift_ri(SHL, RDX, 3, 1)
        a.bswap(RDX, 1)
        a.mov_mr(M(R14, -8), RDX)
        a.lea(RSI, RD('ED_IV'))
        a.lea(RDI, RD('ED_HST'))
        a.mov_ri32(RCX, 8)
        a.rep_movsq()
        lp, ol = a.new('shl'), a.new('sho')
        a.label(lp)
        a.mov_rr(RSI, R13)
        a.call('ed_sha_blk')
        a.alu_ri(ADD, R13, 128)
        a.alu_rr(CMP, R13, R14)
        a.jcc('b', lp)
        a.lea(RSI, RD('ED_HST'))
        a.mov_rr(RDI, R12)
        a.mov_ri32(RCX, 8)
        a.label(ol)
        a.mov_rm(RAX, M(RSI, 0))
        a.bswap(RAX, 1)
        a.mov_mr(M(RDI, 0), RAX)
        a.alu_ri(ADD, RSI, 8)
        a.alu_ri(ADD, RDI, 8)
        a.dec_r(RCX, 0)
        a.jcc('ne', ol)
        for r in (R14, R13, R12, RBX):
            a.pop(r)
        a.ret()
        # ed_sha_blk: rsi = 128 byte の block。ED_HST を進める。rbx rcx rdx rsi rdi r8〜r11 rax を壊す
        a.label('ed_sha_blk')
        l1, l2, rnd, l3 = [a.new(s) for s in ('sb1', 'sb2', 'sbr', 'sb3')]
        a.lea(RDI, RD('ED_W'))
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label(l1)
        a.mov_rm(RAX, M(RSI, 0, RCX, 8))
        a.bswap(RAX, 1)
        a.mov_mr(M(RDI, 0, RCX, 8), RAX)
        a.inc_r(RCX, 1)
        a.alu_ri(CMP, RCX, 16)
        a.jcc('b', l1)
        a.label(l2)                                           # W[t] = s1(W[t-2]) + W[t-7] + s0(W[t-15]) + W[t-16]
        a.mov_rm(RAX, M(RDI, -16, RCX, 8))
        a.mov_rr(RDX, RAX)
        a.shift_ri(ROR, RDX, 19, 1)
        a.mov_rr(R8, RAX)
        a.shift_ri(ROR, R8, 61, 1)
        a.alu_rr(XOR, RDX, R8)
        a.shift_ri(SHR, RAX, 6, 1)
        a.alu_rr(XOR, RAX, RDX)
        a.alu_rm(ADD, RAX, M(RDI, -56, RCX, 8))
        a.mov_rm(RDX, M(RDI, -120, RCX, 8))
        a.mov_rr(R8, RDX)
        a.shift_ri(ROR, R8, 1, 1)
        a.mov_rr(R9, RDX)
        a.shift_ri(ROR, R9, 8, 1)
        a.alu_rr(XOR, R8, R9)
        a.shift_ri(SHR, RDX, 7, 1)
        a.alu_rr(XOR, RDX, R8)
        a.alu_rr(ADD, RAX, RDX)
        a.alu_rm(ADD, RAX, M(RDI, -128, RCX, 8))
        a.mov_mr(M(RDI, 0, RCX, 8), RAX)
        a.inc_r(RCX, 1)
        a.alu_ri(CMP, RCX, 80)
        a.jcc('b', l2)
        a.lea(RSI, RD('ED_HST'))
        a.lea(RDI, RD('ED_S'))
        a.mov_ri32(RCX, 8)
        a.rep_movsq()
        a.alu_rr(XOR, RBX, RBX, 0)
        S = lambda i: RD('ED_S', 8 * i)
        a.label(rnd)
        a.mov_rm(RAX, S(4))                                   # e
        self._ror3(R11, RAX, RDX, 14, 18, 41)                 # Sigma1(e)
        a.mov_rm(RDX, S(5))
        a.mov_rm(R8, S(6))
        a.alu_rr(XOR, RDX, R8)
        a.alu_rr(AND, RDX, RAX)
        a.alu_rr(XOR, RDX, R8)                                # Ch = g ^ (e & (f ^ g))
        a.alu_rr(ADD, R11, RDX)
        a.alu_rm(ADD, R11, S(7))
        a.lea(R10, RD('ED_K512'))
        a.alu_rm(ADD, R11, M(R10, 0, RBX, 8))
        a.lea(R10, RD('ED_W'))
        a.alu_rm(ADD, R11, M(R10, 0, RBX, 8))                 # T1
        a.mov_rm(RAX, S(0))                                   # a
        self._ror3(RDX, RAX, R8, 28, 34, 39)                  # Sigma0(a)
        a.mov_rm(R8, S(1))
        a.mov_rm(R9, S(2))
        a.mov_rr(R10, RAX)
        a.alu_rr(OR, R10, R8)
        a.alu_rr(AND, R10, R9)
        a.alu_rr(AND, R8, RAX)
        a.alu_rr(OR, R10, R8)                                 # Maj
        a.alu_rr(ADD, RDX, R10)
        a.alu_rr(ADD, RDX, R11)                               # 新しい a = T1 + T2
        a.lea(RSI, S(6))
        a.lea(RDI, S(7))
        a.mov_ri32(RCX, 7)
        a.std()
        a.rep_movsq()                                         # S[1..7] = S[0..6]
        a.cld()
        a.alu_mr(ADD, S(4), R11)                              # 新しい e = d + T1
        a.mov_mr(S(0), RDX)
        a.inc_r(RBX, 1)
        a.alu_ri(CMP, RBX, 80)
        a.jcc('b', rnd)
        a.lea(RSI, RD('ED_S'))
        a.lea(RDI, RD('ED_HST'))
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label(l3)
        a.mov_rm(RAX, M(RSI, 0, RCX, 8))
        a.alu_mr(ADD, M(RDI, 0, RCX, 8), RAX)
        a.inc_r(RCX, 1)
        a.alu_ri(CMP, RCX, 8)
        a.jcc('b', l3)
        a.ret()

    # ---- 点 (拡張座標 X Y Z T・a = -1)・統一の加算 (add-2008-hwcd-3)・2 倍にも使う
    def _ed_pt_funcs(self):
        a = self.a
        a.label('ed_pt_add')                                  # rdi = 結果・rsi = P・rdx = Q (別名でもよい)
        for r in (RBX, RBP, R12):
            a.push(r)
        a.mov_rr(R12, RDI)
        a.mov_rr(RBX, RSI)
        a.mov_rr(RBP, RDX)
        sc = self._sc
        Pn = lambda k: M(RBX, 32 * k)
        Qn = lambda k: M(RBP, 32 * k)
        Dn = lambda k: M(R12, 32 * k)
        f = self._ed_fe
        f('ed_fe_sub', sc(8), Pn(1), Pn(0))
        f('ed_fe_sub', sc(9), Qn(1), Qn(0))
        f('ed_fe_mul', sc(0), sc(8), sc(9))                   # A = (Y1-X1)(Y2-X2)
        f('ed_fe_add', sc(8), Pn(1), Pn(0))
        f('ed_fe_add', sc(9), Qn(1), Qn(0))
        f('ed_fe_mul', sc(1), sc(8), sc(9))                   # B = (Y1+X1)(Y2+X2)
        f('ed_fe_mul', sc(8), Pn(3), Qn(3))
        f('ed_fe_mul', sc(2), sc(8), RD('ED_D2'))             # C = T1 * 2d * T2
        f('ed_fe_mul', sc(8), Pn(2), Qn(2))
        f('ed_fe_add', sc(3), sc(8), sc(8))                   # D = 2 Z1 Z2
        f('ed_fe_sub', sc(4), sc(1), sc(0))                   # E = B - A
        f('ed_fe_sub', sc(5), sc(3), sc(2))                   # F = D - C
        f('ed_fe_add', sc(6), sc(3), sc(2))                   # G = D + C
        f('ed_fe_add', sc(7), sc(1), sc(0))                   # H = B + A
        f('ed_fe_mul', Dn(0), sc(4), sc(5))                   # X3 = E F
        f('ed_fe_mul', Dn(1), sc(6), sc(7))                   # Y3 = G H
        f('ed_fe_mul', Dn(3), sc(4), sc(7))                   # T3 = E H
        f('ed_fe_mul', Dn(2), sc(5), sc(6))                   # Z3 = F G
        for r in (R12, RBP, RBX):
            a.pop(r)
        a.ret()

    # ---- 公開鍵 A の復号。r12 = A の番地。結果 = -A (X Y Z T) を ED_TAB[2] へ。rax = 0 (できた) / 1 (不正)。rbp を壊す
    def _ed_decode_func(self):
        a = self.a
        sc = self._sc
        f = self._ed_fe
        strict = self.ED_STRICT
        bad, ok, nz, keep, dn = [a.new(s) for s in ('dcb', 'dco', 'dcz', 'dck', 'dcd')]
        a.label('ed_decode')
        a.mov_rm(RBP, M(R12, 24))
        a.shift_ri(SHR, RBP, 63, 1)                           # 符号の bit
        a.lea(RDI, sc(0))
        a.mov_rr(RSI, R12)
        a.mov_ri32(RCX, 4)
        a.rep_movsq()                                         # y
        a.mov_rm(RAX, RD('ED_SC', 24))
        a.shift_ri(SHL, RAX, 1, 1)
        a.shift_ri(SHR, RAX, 1, 1)
        a.mov_mr(RD('ED_SC', 24), RAX)
        if strict:                                            # y >= p は不正
            a.mov_rm(RAX, sc(0))
            a.mov_rm(RCX, RD('ED_SC', 8))
            a.mov_rm(RDX, RD('ED_SC', 16))
            a.mov_rm(R8, RD('ED_SC', 24))
            for r, i, op in ((RAX, 0, SUB), (RCX, 1, SBB), (RDX, 2, SBB), (R8, 3, SBB)):
                a.alu_rm(op, r, RD('ED_P', 8 * i))
            a.jcc('ae', bad)
        f('ed_fe_mul', sc(1), sc(0), sc(0))                   # y^2
        f('ed_fe_sub', sc(2), sc(1), RD('ED_ONE'))            # u = y^2 - 1
        f('ed_fe_mul', sc(8), RD('ED_D'), sc(1))
        f('ed_fe_add', sc(3), sc(8), RD('ED_ONE'))            # v = d y^2 + 1
        f('ed_fe_pow', sc(4), sc(3), RD('ED_EINV'))           # 1/v
        f('ed_fe_mul', sc(5), sc(2), sc(4))                   # x2 = u / v
        f('ed_fe_pow', sc(6), sc(5), RD('ED_ESQ'))            # x = x2^((p+3)/8)
        f('ed_fe_mul', sc(7), sc(6), sc(6))
        f('ed_fe_sub', sc(8), sc(7), sc(5))
        a.lea(RDI, sc(8))
        a.call('ed_fe_iszero')
        a.test_rr(RAX, RAX)
        a.jcc('e', ok)                                        # x^2 = x2
        f('ed_fe_add', sc(8), sc(7), sc(5))
        a.lea(RDI, sc(8))
        a.call('ed_fe_iszero')
        a.test_rr(RAX, RAX)
        a.jcc('ne', bad)                                      # x^2 = -x2 でもない = 平方根が無い
        f('ed_fe_mul', sc(6), sc(6), RD('ED_I'))
        a.label(ok)
        a.lea(RDI, sc(6))
        a.call('ed_fe_iszero')                                # x を canon にして rax = (x の limb の OR)
        a.mov_rm(RCX, sc(6))
        a.alu_ri(AND, RCX, 1, 0)                              # x の偶奇
        if strict:
            a.test_rr(RAX, RAX)
            a.jcc('ne', nz)
            a.test_rr(RBP, RBP)                               # x = 0 で符号の bit が 1 は不正
            a.jcc('ne', bad)
            a.label(nz)
        a.alu_rr(CMP, RCX, RBP)
        a.jcc('ne', keep)
        f('ed_fe_sub', RD('ED_TAB', 256), RD('ED_ZERO'), sc(6))      # 偶奇が符号と同じ: x はそのまま x。-A の X = -x
        a.jmp(dn)
        a.label(keep)                                         # 違う: x = p - x にするので、-A の X = x
        a.lea(RDI, RD('ED_TAB', 256))
        a.lea(RSI, sc(6))
        a.mov_ri32(RCX, 4)
        a.rep_movsq()
        a.label(dn)
        a.lea(RDI, RD('ED_TAB', 288))
        a.lea(RSI, sc(0))
        a.mov_ri32(RCX, 4)
        a.rep_movsq()                                         # Y
        a.lea(RSI, RD('ED_ONE'))
        a.mov_ri32(RCX, 4)
        a.rep_movsq()                                         # Z = 1
        f('ed_fe_mul', RD('ED_TAB', 352), RD('ED_TAB', 256), RD('ED_TAB', 288))   # T = X Y
        a.alu_rr(XOR, RAX, RAX, 0)
        a.ret()
        a.label(bad)
        a.mov_ri32(RAX, 1)
        a.ret()

    # ---- ed_verify
    def _ed_verify_func(self):
        a = self.a
        sc = self._sc
        f = self._ed_fe
        bad, okk = a.new('vbad'), a.new('vok')
        self.fn('ed_verify', save=True)
        a.mov_rr(R12, RCX)                                    # A
        a.mov_rr(R13, RDX)                                    # 署名 (R の 32 byte + S の 32 byte)
        a.mov_rr(R14, R8)                                     # 文
        a.mov_rr(R15, R9)                                     # 文の長さ
        a.alu_ri(CMP, R15, 3000)
        a.jcc('a', bad)
        # S < L
        a.mov_rm(RAX, M(R13, 32))
        a.mov_rm(RCX, M(R13, 40))
        a.mov_rm(RDX, M(R13, 48))
        a.mov_rm(R8, M(R13, 56))
        for r, i, op in ((RAX, 0, SUB), (RCX, 1, SBB), (RDX, 2, SBB), (R8, 3, SBB)):
            a.alu_rm(op, r, RD('ED_L', 8 * i))
        a.jcc('ae', bad)                                      # 借りが無い = S >= L
        a.call('ed_decode')
        a.test_rr(RAX, RAX)
        a.jcc('ne', bad)
        # 文の組み立て: R || A || M・SHA-512
        a.lea(RDI, RD('ED_MSG'))
        a.mov_rr(RSI, R13)
        a.mov_ri32(RCX, 4)
        a.rep_movsq()
        a.mov_rr(RSI, R12)
        a.mov_ri32(RCX, 4)
        a.rep_movsq()
        a.mov_rr(RSI, R14)
        a.mov_rr(RCX, R15)
        a.rep_movsb()
        a.lea(RDI, RD('ED_KB'))
        a.lea(RSI, RD('ED_MSG'))
        a.lea(RDX, M(R15, 64))
        a.call('ed_sha512')
        # k = SHA-512 (512 bit・little endian) mod L: 768 bit の並び [hash 8 limb | r 4 limb] を 1 bit ずつ左へ送り、r >= L なら L を引く
        a.lea(RDI, RD('ED_KB', 64))
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_ri32(RCX, 4)
        a.rep_stosq()
        a.mov_ri32(RBX, 512)
        ml, ml2, sk = a.new('ml'), a.new('ml2'), a.new('mls')
        a.label(ml)
        a.lea(RSI, RD('ED_KB'))
        a.mov_ri32(RCX, 12)
        a.clc()
        a.label(ml2)
        a.shift1(RCL, M(RSI, 0))
        a.lea(RSI, M(RSI, 8))
        a.dec_r(RCX, 0)
        a.jcc('ne', ml2)
        for r, i in ((R8, 0), (R9, 1), (R10, 2), (R11, 3)):
            a.mov_rm(r, RD('ED_KB', 64 + 8 * i))
        for r, i, op in ((R8, 0, SUB), (R9, 1, SBB), (R10, 2, SBB), (R11, 3, SBB)):
            a.alu_rm(op, r, RD('ED_L', 8 * i))
        a.jcc('b', sk)
        for r, i in ((R8, 0), (R9, 1), (R10, 2), (R11, 3)):
            a.mov_mr(RD('ED_KB', 64 + 8 * i), r)
        a.label(sk)
        a.alu_ri(SUB, RBX, 1)
        a.jcc('ne', ml)
        # TAB[3] = B + (-A)
        a.lea(RDI, RD('ED_TAB', 384))
        a.lea(RSI, RD('ED_TAB', 128))
        a.lea(RDX, RD('ED_TAB', 256))
        a.call('ed_pt_add')
        # ACC = 単位元 (0 1 1 0)
        a.lea(RDI, RD('ED_ACC'))
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_ri32(RCX, 16)
        a.rep_stosq()
        a.mov_mi32(RD('ED_ACC', 32), 1)
        a.mov_mi32(RD('ED_ACC', 64), 1)
        # [S]B + [k](-A): 上の bit (252) から下へ。S < L・k < L < 2^253
        a.mov_ri32(RBX, 252)
        lp, nx = a.new('vlp'), a.new('vnx')
        a.label(lp)
        a.lea(RDI, RD('ED_ACC'))
        a.mov_rr(RSI, RDI)
        a.mov_rr(RDX, RDI)
        a.call('ed_pt_add')
        a.mov_rr(RCX, RBX)
        a.shift_ri(SHR, RCX, 6, 1)
        a.mov_rm(RAX, M(R13, 32, RCX, 8))                     # S の limb
        a.lea(RDX, RD('ED_KB', 64))
        a.mov_rm(RDX, M(RDX, 0, RCX, 8))                      # k の limb
        a.mov_rr(RCX, RBX)
        a.shift_cl(SHR, RAX, 1)
        a.shift_cl(SHR, RDX, 1)
        a.alu_ri(AND, RAX, 1, 0)
        a.alu_ri(AND, RDX, 1, 0)
        a.lea(RAX, M(RAX, 0, RDX, 2))                         # 番号 = S の bit + 2 * k の bit
        a.test_rr(RAX, RAX)
        a.jcc('e', nx)
        a.shift_ri(SHL, RAX, 7, 1)
        a.lea(RDX, RD('ED_TAB'))
        a.alu_rr(ADD, RDX, RAX)
        a.lea(RDI, RD('ED_ACC'))
        a.mov_rr(RSI, RDI)
        a.call('ed_pt_add')
        a.label(nx)
        a.alu_ri(SUB, RBX, 1)
        a.jcc('ae', lp)
        # 符号化して R と比べる
        f('ed_fe_pow', sc(0), RD('ED_ACC', 64), RD('ED_EINV'))
        f('ed_fe_mul', sc(1), RD('ED_ACC', 0), sc(0))
        f('ed_fe_mul', sc(2), RD('ED_ACC', 32), sc(0))
        a.lea(RDI, sc(1))
        a.call('ed_fe_canon')
        a.lea(RDI, sc(2))
        a.call('ed_fe_canon')
        a.mov_rm(RAX, sc(1))
        a.shift_ri(SHL, RAX, 63, 1)
        a.alu_mr(OR, RD('ED_SC', 32 * 2 + 24), RAX)
        a.mov_rm(RAX, RD('ED_SC', 64))
        a.alu_rm(XOR, RAX, M(R13, 0))
        for i in (1, 2, 3):
            a.mov_rm(RCX, RD('ED_SC', 64 + 8 * i))
            a.alu_rm(XOR, RCX, M(R13, 8 * i))
            a.alu_rr(OR, RAX, RCX)
        a.jcc('ne', bad)
        a.alu_rr(XOR, RAX, RAX, 0)
        self.endfn(save=True)
        a.label(bad)
        a.mov_ri32(RAX, 1)
        self.endfn(save=True)
