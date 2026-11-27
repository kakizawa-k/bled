# seal_asm.py -- 判 (seal) を、実行系の機械語で確かめる。起動の時に、働き手ごとに 1 度だけ。製品の語は持たない。
# 判 (184 byte) = 中身 120 byte ('BSL1' | 版 u64 BE | 床 u64 BE | 束の SHA-256 | lib の SHA-256 | 式の SQL の指紋 | 口の数 u32 BE) + 署名 64 byte (Ed25519)。
# 公開鍵 (32 byte) は、build が実行 file のデータに埋める (秘密鍵はどこにも無い)。床の即値 (FLOOR_IMM) は、build が code に入れる (環境変数は見ない)。
# 確かめる順と、落ちた時の終了コード:
#   31 判が無い・形が違う ('BSL1' でない)   34 署名が合わない (Ed25519)   35 版 < 判の中の床 か 版 < code の中の床   33 束 (経路の表・経路の文字列・口の binary・許可の表) か lib の SHA-256 が、判と違う
# 束 = 実行系のデータの 1 区画 (ROUTES から 許可の表の終わりまで) を、そのまま 1 つにした物。区画の長さは、build が code に入れる。
# 変異 (試験用・cfg['sl_mut'] に入れた名前): sig_skip (署名を見ない)・floor_skip (床を見ない)・bundle_skip (束の hash を見ない)・lib_skip (lib の hash を見ない)・magic_skip・floor_imm_skip (code の床だけ見ない)・sig_only_ret (署名の戻りを見ない)
import struct

import os
from pathlib import Path

from bled.runtime.x64x import *
from bled.runtime.rt import BUF, RD

def _seal_trust(trust_dir="trust"):
    """build が埋める信頼の根 = (公開鍵 32 byte, 床 (整数))。置き場は、build を呼ぶ側が引数で決める (環境変数は読まない: 床を下げる・鍵を替える向きの上書きの道を作らない)。判の入力 (manifest) からは読まない。"""
    d = Path(trust_dir)
    return (d / "seal.pub").read_bytes(), int((d / "FLOOR").read_text().strip())


def host_check(seal_path, bundle_path, lib_bytes, trust_dir="trust", skip=False):
    """build の道具 (Python) の側の、先の確かめ。実行 file を作る前に、判を独立の実装 (OpenSSL) で確かめ、落ちたら作らない。
    (実行系の機械語の確かめは、これとは別に、起動の時にもう 1 度走る。skip = 機械語の確かめだけを試す時の試験用の引数: 実行 file の確かめは外れない。)"""
    if skip:
        return
    from bled.seal import seal as SEAL
    pub, floor = _seal_trust(trust_dir)
    code, why = SEAL.verify_py(Path(seal_path).read_bytes(), pub, Path(bundle_path).read_bytes(), lib_bytes, floor)
    if code:
        raise SystemExit("判の確かめに落ちた (build しない): %d %s" % (code, why))


class SealMixin:
    def sl_data(self, seal, pubkey, bundle_len):
        d = self.d
        if len(seal) != 184 or len(pubkey) != 32:
            raise ValueError("the seal must be 184 bytes and the public key 32 bytes (got %d and %d)" % (len(seal), len(pubkey)))
        d.add('SEAL', seal)
        d.add('SL_PUB', pubkey)
        d.add('SL_TMP', bytes(32))
        self.sl_bundle_len = bundle_len

    def _sl_cmp32(self, lbl_tmp, off_seal, fail):
        """SL_TMP (32 byte) と SEAL + off_seal の 32 byte を比べ、違えば fail へ"""
        a = self.a
        a.mov_rm(RAX, RD(lbl_tmp))
        a.alu_rm(XOR, RAX, RD('SEAL', off_seal))
        for i in (1, 2, 3):
            a.mov_rm(RCX, RD(lbl_tmp, 8 * i))
            a.alu_rm(XOR, RCX, RD('SEAL', off_seal + 8 * i))
            a.alu_rr(OR, RAX, RCX)
        a.test_rr(RAX, RAX)
        a.jcc('ne', fail)

    def sl_funcs(self):
        a = self.a
        mut = self.cfg.get('sl_mut') or set()
        floor_imm = int(self.cfg['sl_floor'])
        self.fn('seal_check', save=True)
        if 'magic_skip' not in mut:
            a.mov_rm(RAX, RD('SEAL'), 0)
            a.alu_ri(CMP, RAX, 0x314C5342, 0)                # 'BSL1' (little endian)
            a.jcc('ne', 'sl_b31')
        if 'sig_skip' not in mut:
            a.lea(RCX, RD('SL_PUB'))
            a.lea(RDX, RD('SEAL', 120))
            a.lea(R8, RD('SEAL'))
            a.mov_ri32(R9, 120)
            a.call('ed_verify')
            if 'sig_only_ret' not in mut:
                a.test_rr(RAX, RAX)
                a.jcc('ne', 'sl_b34')
        a.mov_rm(RAX, RD('SEAL', 4))
        a.bswap(RAX, 1)                                    # 版
        if 'floor_skip' not in mut:
            a.mov_rm(RCX, RD('SEAL', 12))
            a.bswap(RCX, 1)                                # 判の中の床
            a.alu_rr(CMP, RAX, RCX)
            a.jcc('b', 'sl_b35')
        if 'floor_imm_skip' not in mut and 'floor_skip' not in mut:
            a.mov_ri64(RDX, floor_imm)                     # code の中の床 (環境変数ではない)
            a.alu_rr(CMP, RAX, RDX)
            a.jcc('b', 'sl_b35')
        if 'bundle_skip' not in mut:
            a.lea(RSI, RD('ROUTES'))
            a.mov_ri32(RDX, self.sl_bundle_len)
            a.lea(RDI, RD('SL_TMP'))
            a.call('sha256')
            self._sl_cmp32('SL_TMP', 20, 'sl_b33')
        if 'lib_skip' not in mut:
            a.lea(RSI, RD('LIBBIN'))
            a.mov_ri32(RDX, len(self.lib) if self.lib else 0)
            a.lea(RDI, RD('SL_TMP'))
            a.call('sha256')
            self._sl_cmp32('SL_TMP', 52, 'sl_b33')
        a.alu_rr(XOR, RAX, RAX)
        self.endfn(save=True)
        for k in (31, 33, 34, 35):
            a.label('sl_b%d' % k)
            a.mov_ri32(RAX, k)
            self.endfn(save=True)
