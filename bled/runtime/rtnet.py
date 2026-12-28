# rtnet.py -- 自前の実行系 (HTTP を受ける・PostgreSQL と話す・経路の表・働き手の 1 本分) を、機械語の bytes で直接組む。
# 検証器・実行器・SHA-256 は rt.py (式の呼び出しの所だけ、実行系の側で差し替える) にある。
# compiler・assembler・linker・既製の assembler の library は通らない。Python は「どの命令をどの順に並べるか」を決めて bytes を file に書くだけ。
#
# 1 つの exe = 働き手 1 本。親 (sup.py) が開いた待ち受けの socket を標準入力として受け取り、accept → 1 本の接続の要求を順に処理する。
# DB (PgBouncer) への接続は働き手ごとに 1 本、要求をまたいで持ち続ける。
import struct
import sys
from pathlib import Path

from bled.runtime.rt import *            # NVM・BUF・RD・OFF_*・ANS_MAX ...
from bled.runtime import rt as _rt
from bled.runtime import asm as BLEXASM
import sys as _sys, os as _os
from bled.runtime import manifest as MS            # k8 の mouthset +  の口 (数・流れ・悪い口): 口の binary・経路の表・式の許可の表

# ---------------------------------------------------------------- 足す物: 命令の符号化 (repe cmpsb)
def _repe_cmpsb(self):                    # F3 A6
    self.b += b'\xF3\xA6'
    self.ninstr += 1
Asm.repe_cmpsb = _repe_cmpsb

from bled.runtime.rtev import *          # BUF の配置・slot・事象の輪・少しずつ返す (EvMixin)
from bled.runtime.seal_asm import SealMixin, _seal_trust, host_check as _host_check          # 判の確かめ (起動の時だけ)
from bled.runtime.ed25519_asm import Ed25519Mixin    # 公開鍵の署名 Ed25519 (RFC 8032) の検証 (機械語)
from bled.runtime.winos import WinOS                # OS の呼び出し (Windows の IAT)。lxos.LxOS と同じ口

# ---------------------------------------------------------------- 設定 (build の時に決める)
DEF = dict(
    dbport=6464, dbname=b'bled', dbuser=b'bled_port',
    hdr_max=8192, body_max=262144, uri_max=2048, max_hdrs=64,
    idle_ms=10000, req_ms=3000, db_rcv_ms=12000, snd_ms=5000, linger_ms=150, stream_max_ms=120000, info=True,
    lib=None,          # 共有の部品 (lib) の BLEX の binary (bytes)。build の時に実行系へ埋め、起動で 1 度だけ検証して置く 。None = mouthset_m5 が持つ lib (B の書き直した口が在る時)
    testrun=False,     # 試験の build だけ: POST /_run?fuel=N (口の binary を検証 → 偽の環境で実行して結果を返す)。本物の DB には繋がない。本番の既定の build には入れない
)

# 試験用の経路 (/_run) の偽の環境の REQ (種類 k → 文字列)
FAKE_REQ = {0: b'R0:/p?x=1&y=2', 1: b'R1:TICKET', 2: b'R2:body-bytes', 3: b'R3:idem', 4: b'R4:POST', 5: b'R5:application/json',
            6: b'R6:10.0.0.1', 7: b'R7:req-id', 8: b'R8:2026-11-26T00:00:00', 9: b'R9:cursor'}

REASONS = [(200, b'OK'), (400, b'Bad Request'), (404, b'Not Found'), (405, b'Method Not Allowed'), (408, b'Request Timeout'),
           (413, b'Payload Too Large'), (414, b'URI Too Long'), (417, b'Expectation Failed'), (431, b'Request Header Fields Too Large'),
           (500, b'Internal Server Error'), (501, b'Not Implemented'), (503, b'Service Unavailable'), (505, b'HTTP Version Not Supported')]
HDRNAMES = [(1, b'content-length'), (2, b'x-bled-ticket'), (3, b'x-bled-idem'), (4, b'connection'), (5, b'transfer-encoding'), (6, b'expect'), (7, b'content-type'), (8, b'x-forwarded-for')]

# 口 (経路の表) = (method, path, 口の名前, flags)。method 0xFFFFFFFF = どの method でも・flags bit1 = 前方一致 (口が残りの経路を自分で読む)。mouthset.py が契約から作る
ROUTE_DEFS = MS.route_defs()
# 土台 (この実行系) が持つ、口ごとに呼んでよい式の表 (口の id・式の番号・引数の数)。口の頭の表とは別に、同じ契約から作る
ALLOW_DEFS = MS.allow_defs()


def mouth_binaries():
    return MS.binaries()


def tokchars():
    t = bytearray(256)
    for c in b"!#$%&'*+-.^_`|~0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ":
        t[c] = 1
    return bytes(t)


# ---------------------------------------------------------------- 引数の置き方
def I(v):
    return ('i', v)


def V(n, off=0):
    return ('v', n, off)


def V4(n, off=0):
    return ('v4', n, off)


def A(n, off=0):
    return ('a', n, off)


def B(off):
    return ('b', off)


def R(r):
    return ('r', r)


class RT(WinOS, SealMixin, Ed25519Mixin, EvMixin, NVM):          # WinOS = OS の呼び出し (api)。Linux は lxos.LxOS が同じ口
    def __init__(self, mut=(), debug=False, prof=False, **kw):
        cfg = dict(DEF)
        cfg.update(kw)
        _m = MS._load()
        # 実行 file は、封の在る束だけを読み、起きる時に自分で封を確かめる。封の無い manifest からは、どう呼んでも作らない (この道に、封の確かめを外す引数・環境変数は無い)
        if not _m.get('seal') or not _m.get('bundle'):
            raise SystemExit("判の確かめに落ちた (build しない): 31 the manifest has no seal and bundle: this tool builds executables for sealed bundles only")
        if _m.get('mouths'):
            raise SystemExit("判の確かめに落ちた (build しない): 31 a sealed manifest takes its mouths from the sealed bundle: remove 'mouths' from the manifest")
        if cfg.get('lib') is None and not kw.get('nolib'):
            _lb0 = MS.lib_binary()
            cfg['lib'] = _lb0[0] if _lb0 else None
        _host_check(_m['seal'], _m['bundle'], cfg.get('lib') or b'', cfg.get('trust_dir') or 'trust', skip=not cfg.get('hostcheck', True))
        cfg.update(sl_on=True, sl_floor=_seal_trust(cfg.get('trust_dir') or 'trust')[1])
        self.cfg = cfg
        self.debug = debug
        # prof = 測り用の build (引数だけ。環境変数では入らない): QueryPerformanceCounter で 要求の中の時間を数える (/_stats)
        self.prof = prof
        if cfg.get('lib') is None and not kw.get('nolib'):
            _lb = MS.lib_binary()
            cfg['lib'] = _lb[0] if _lb else None
        super().__init__(mut=set(m for m in mut if m in _rt.ALL_MUTS), lib=cfg.get('lib'))
        self.rtmut = set(mut) - set(self.mut)
        for m in self.rtmut:
            if m not in RT_MUTS:
                raise ValueError("unknown runtime mutation %r" % m)

    # ---- 小道具 ----
    def load(self, reg, arg):
        a = self.a
        k = arg[0]
        if k == 'i':
            v = arg[1]
            if v < 0:
                a.mov_ri64(reg, v)
            else:
                a.mov_ri32(reg, v) if v < (1 << 32) else a.mov_ri64(reg, v)
        elif k == 'v':
            a.mov_rm(reg, RD(arg[1], arg[2]))
        elif k == 'v4':
            a.mov_rm(reg, RD(arg[1], arg[2]), 0)
        elif k == 'a':
            a.lea(reg, RD(arg[1], arg[2]))
        elif k == 'b':
            a.lea(reg, BUF(arg[1]))
        elif k == 'r':
            if arg[1] != reg:
                a.mov_rr(reg, arg[1])
        else:
            raise ValueError(arg)

    def fn(self, name, save=False):
        a = self.a
        a.label(name)
        if save:
            for r in (RBX, RBP, R12, R13, R14, R15):
                a.push(r)
        a.alu_ri(SUB, RSP, 0x48)

    def endfn(self, save=False):
        a = self.a
        a.alu_ri(ADD, RSP, 0x48)
        if save:
            for r in (R15, R14, R13, R12, RBP, RBX):
                a.pop(r)
        a.ret()

    def retv(self, v, save=False):
        """eax = v を返して戻る (fn の epilogue をその場に出す)"""
        self.a.mov_ri32(RAX, v)
        self.endfn(save)

    def copy_str(self, label, n):
        """rdi に、data の文字列 label (n byte) を写して rdi を進める (rsi rcx を壊す)"""
        a = self.a
        a.lea(RSI, RD(label))
        a.mov_ri32(RCX, n)
        a.rep_movsb()

    def pstart(self, slot):
        if self.prof:
            self.api('QueryPerformanceCounter', A('p_t', 8 * slot))

    def pend(self, slot, acc):
        """計測の build (prof) だけ: QueryPerformanceCounter の差を p_acc[acc] に足す (rax は保つ)"""
        if not self.prof:
            return
        a = self.a
        a.mov_mr(RD('p_save'), RAX)
        self.api('QueryPerformanceCounter', A('p_tx'))
        a.mov_rm(RAX, RD('p_tx'))
        a.alu_rm(SUB, RAX, RD('p_t', 8 * slot))
        a.alu_mr(ADD, RD('p_acc', 8 * acc), RAX)
        a.mov_rm(RAX, RD('p_save'))

    def trace(self, ch):
        """DEBUG の build の時だけ、標準エラー出力へ 1 文字を書く"""
        if not self.debug:
            return
        a = self.a
        a.mov_mi8(RD('DBGCH'), ord(ch))
        self.api('WriteFile', V('hErr'), A('DBGCH'), I(1), A('nwritten'), I(0))

    # ---------------------------------------------------------------- データ
    def net_data(self):
        d = self.d
        c = self.cfg
        for n in ('hListen', 'hErr', 'sCli', 'sDb') + self.OS_OPTV8 + ('d_rbn', 'd_scan', 'd_hend', 'd_reqlen', 'd_method', 'd_close', 'd_clen',
                  'd_pathp', 'd_pathl', 'd_pathq', 'd_tkp', 'd_tkl', 'd_hastk', 'd_idp', 'd_idl', 'd_hasid', 'd_conn', 'd_te', 'd_ex',
                  'd_hcount', 'd_deadline', 'd_rto', 'd_rlen', 'd_stmt', 'd_nargs', 'd_argv', 'd_forge', 'd_route', 'd_ver10',
                  'd_dbrn', 'd_dbrp', 'd_mtype', 'd_mptr', 'd_mlen', 'd_nrows', 'd_dberr', 'd_dbgot', 'd_fresh', 'd_retry', 'd_dbwlen',
                  'r_status', 'r_bodyp', 'r_bodyl', 'r_ctype', 'd_nreq', 'd_ndbconn', 'd_ndbio', 'd_hascl', 'd_cur', 'd_cur2', 'd_bind0', 'd_ppos', 'DBGCH', 'p_tx', 'p_save', 'p_n',
                  'd_mthl', 'd_hasct', 'd_ctp', 'd_ctl', 'd_hasxf', 'd_xfp', 'd_xfl', 'd_sendres', 'd_dbwp', 'd_nsets', 'd_si', 'd_anyerr', 'd_xrows',
                  'd_rowdst', 'd_rowend', 'd_colstab', 'd_ncols_cur', 'd_sv_stmt', 'd_sv_nargs', 'd_batch_begin', 'd_dbclosed'):
            d.add(n, bytes(8))
        self.os_net_data()                          # Windows = WSADATA 416 byte・Linux = OPTV 16 byte (timeval)
        d.add('KINDS', bytes(64))
        d.add('COLSO', bytes(256))
        d.add('COLSF', bytes(256))
        d.add('SA_DB', struct.pack('<HH4s8s', 2, ((c['dbport'] & 255) << 8) | (c['dbport'] >> 8), bytes([127, 0, 0, 1]), bytes(8)))
        d.add('TOKTAB', tokchars())
        d.add('HEXD', b'0123456789abcdef')
        # 経路の表の中の文字列・口の binary は、表の先頭 (ROUTES) からの差で参照する (再配置が要らない)
        bins = mouth_binaries()
        names = sorted(set(r[2] for r in ROUTE_DEFS))
        self.mouth_ids = {}
        blob = {}
        for n in names:
            if len(bins[n]) > 0xC000:
                raise ValueError("the mouth binary %s is larger than 49152 bytes" % n)
            self.mouth_ids[n] = int.from_bytes(bins[n][8:12], 'little')
        if c.get('sl_on'):
            _bundle = Path(MS._load()['bundle']).read_bytes()      # 束 = 経路の表・文字列・口の binary・許可の表 (契約から作った物。判が、この束の SHA-256 を押している)
            d.add('ROUTES', _bundle, 8)
        else:
            d.add('ROUTES', bytes(32 * (len(ROUTE_DEFS) + 1)))
        base = d.labels['ROUTES']
        rt = bytearray()
        for k, (meth, path, mname, flags) in enumerate(ROUTE_DEFS):
            d.add('RP_%d' % k, path, 1)
        for n in names:
            d.add('RB_' + n, bins[n], 8)
        for k, (meth, path, mname, flags) in enumerate(ROUTE_DEFS):
            rt += struct.pack('<IIIIIII4x', meth, len(path), d.labels['RP_%d' % k] - base, len(bins[mname]), d.labels['RB_' + mname] - base,
                              self.mouth_ids[mname], flags)
        rt += bytes(32)
        if c.get('sl_on'):
            from bled.seal import seal as _SEAL                    # 許可の表の位置は、束の中 (封が覆う所) から読む。manifest や BUNDLE.json (封の外) の値は使わない
            d.labels['ALLOW'] = base + _SEAL.bundle_allow_off(_bundle)
            _m = MS._load()
            self.sl_data(Path(_m['seal']).read_bytes(), _seal_trust(c.get('trust_dir') or 'trust')[0], len(_bundle))
            self.ed_data()
        else:
            d.b[base:base + len(rt)] = rt
            al = b''.join(struct.pack('<IHH', mid, st, na) for mid, st, na in ALLOW_DEFS) + bytes(8)
            d.add('ALLOW', al)
        # 応答
        d.add('s_http', b'HTTP/1.1 ', 1)
        d.add('s_ct_text', b'\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: ', 1)
        d.add('s_ct_json', b'\r\nContent-Type: application/json\r\nContent-Length: ', 1)
        d.add('s_ka', b'\r\nConnection: keep-alive\r\n\r\n', 1)
        d.add('s_cl', b'\r\nConnection: close\r\n\r\n', 1)
        rec = b''
        for code, txt in REASONS:
            assert len(txt) <= 56
            rec += struct.pack('<II', code, len(txt)) + txt.ljust(56, b'\0')
        rec += bytes(64)
        d.add('REASONS', rec)
        d.add('s_other_ok', b'OK', 1)
        d.add('s_other_cli', b'Client Error', 1)
        d.add('s_other_srv', b'Server Error', 1)
        d.add('s_badstatus', b'bled-rt: bad status', 1)
        d.add('s_errtext', b'bled-rt: error\n', 1)
        hr = b''
        hm = MS.headers()
        fixed = {n for _i, n in HDRNAMES if _i not in (2, 3)}
        if set(hm.values()) & fixed:
            raise ValueError("券・冪等の鍵の header の名前が、実行系が使う名前と重なる: %s" % sorted(set(hm.values()) & fixed))
        for i, n in [(i, hm["ticket"] if i == 2 else hm["idem"] if i == 3 else n) for i, n in HDRNAMES]:
            hr += struct.pack('<II', len(n), i) + n.ljust(24, b'\0')
        hr += bytes(32)
        d.add('HDRTAB', hr)
        d.add('s_forge', b'variant=forge', 1)
        d.add('s_runpath', b'/_run', 1)
        fr = b''
        self.fakereq_off = []
        for k in range(10):
            self.fakereq_off.append((len(fr), len(FAKE_REQ[k])))
            fr += FAKE_REQ[k]
        d.add('FAKEREQ', fr, 1)
        d.add('s_t_v0', b'verify=0\nexec=', 1)
        d.add('s_t_fuel', b' fuel=', 1)
        d.add('s_t_status', b' status=', 1)
        d.add('s_t_body', b' body=', 1)
        d.add('s_t_rej', b'verify=', 1)
        d.add('s_t_pc', b' pc=', 1)
        # PostgreSQL の message (定数)
        payload = b'user\0' + c['dbuser'] + b'\0database\0' + c['dbname'] + b'\0\0'
        startup = struct.pack('>II', 8 + len(payload), 196608) + payload
        d.add('PG_STARTUP', startup, 1)
        self.startup_len = len(startup)
        q = b'select * from api.call($1, $2::int, $3::jsonb)\0'
        if c.get('devdb_routes'):
            q = b'select * from devdb.call($1, $2::int, $3::jsonb, $4::bigint)\0'
        parse = b'P' + struct.pack('>I', 4 + 1 + len(q) + 2) + b'\0' + q + struct.pack('>H', 0)
        d.add('PG_PARSE', parse, 1)
        self.parse_len = len(parse)
        execsync = b'E' + struct.pack('>I', 9) + b'\0' + struct.pack('>I', 0) + b'S' + struct.pack('>I', 4)
        d.add('PG_EXECSYNC', execsync, 1)
        self.execsync_len = len(execsync)
        for nm, txt in (('Q_BEGIN', b'BEGIN'), ('Q_COMMIT', b'COMMIT'), ('Q_ROLLBACK', b'ROLLBACK')):
            m_ = b'Q' + struct.pack('>I', 4 + len(txt) + 1) + txt + b'\0'
            d.add(nm, m_, 1)
            setattr(self, nm.lower() + '_len', len(m_))
        d.add('HDRSEEN', bytes(16))
        d.add('p_t', bytes(64))
        d.add('p_acc', bytes(64))
        d.add('s_stats_path', b'/_stats', 1)
        for k in ('parse', 'vm', 'db', 'resp', 'n', 'rt', 'qpf'):
            d.add('s_k_' + k, (k + '=').encode(), 1)
        self.ev_data()
        self.os_net_data_tail()                     # Linux = lx_data・sb_data・atk_data (Windows は何もしない)

    def imports(self):
        k = ['GetStdHandle', 'ExitProcess', 'GetTickCount64', 'Sleep', 'GetCurrentProcessId', 'CreateMutexW', 'WaitForSingleObject', 'ReleaseMutex']
        if self.debug:
            k.append('WriteFile')
        if self.prof:
            k += ['QueryPerformanceCounter', 'QueryPerformanceFrequency']
        return {'kernel32.dll': k,
                'ws2_32.dll': ['WSAStartup', 'WSAGetLastError', 'socket', 'connect', 'accept', 'recv', 'send', 'closesocket', 'setsockopt', 'shutdown', 'select', 'ioctlsocket']}

    # ---------------------------------------------------------------- header の解析 (葉の関数・stack の枠なし)
    def f_parse_head(self):
        a = self.a
        c = self.cfg
        RBP_ = RBP

        def fail(code):
            a.mov_ri32(RAX, code)
            a.ret()

        a.label('parse_head')
        # 初期化
        for n in ('d_method', 'd_clen', 'd_hastk', 'd_hasid', 'd_conn', 'd_te', 'd_ex', 'd_hcount', 'd_hascl', 'd_tkl', 'd_idl', 'd_ver10', 'd_mthl', 'd_hasct', 'd_ctl', 'd_hasxf', 'd_xfl'):
            a.mov_mi32(RD(n), 0)
        a.mov_rm(RSI, RD('d_rb'))
        a.mov_rm(RDI, RD('d_hend'))
        a.mov_rm(RAX, RD('d_rb'))
        a.alu_rr(ADD, RDI, RAX)                              # rdi = head の終わり (CRLFCRLF の後ろ)
        # ---- method ----
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label('pm_lp')
        a.movzx_rm8(RAX, M(RSI, 0, RCX, 1))
        a.alu_ri(CMP, RAX, 0x20, 0)
        a.jcc('e', 'pm_done')
        a.alu_ri(SUB, RAX, 65, 0)
        a.alu_ri(CMP, RAX, 25, 0)
        a.jcc('a', 'pm_400')
        a.inc_r(RCX, 0)
        a.alu_ri(CMP, RCX, 16, 0)
        a.jcc('b', 'pm_lp')
        a.label('pm_400')
        fail(400)
        a.label('pm_done')
        a.test_rr(RCX, RCX, 0)
        a.jcc('e', 'pm_400')
        a.mov_mr(RD('d_mthl'), RCX)
        a.mov_rm(RAX, M(RSI, 0))
        # method の符号: GET 1・POST 2・DELETE 3・PUT 4・PATCH 5 (それ以外 0)
        for ln, name, code, mask in ((3, b'GET', 1, 0xFFFFFF), (3, b'PUT', 4, 0xFFFFFF), (4, b'POST', 2, 0xFFFFFFFF), (5, b'PATCH', 5, 0xFFFFFFFFFF), (6, b'DELETE', 3, 0xFFFFFFFFFFFF)):
            lab = 'pmx_%s' % name.decode()
            a.alu_ri(CMP, RCX, ln, 0)
            a.jcc('ne', lab)
            a.mov_ri64(RDX, mask)
            a.alu_rr(AND, RDX, RAX)
            a.mov_ri64(R8, int.from_bytes(name, 'little'))
            a.alu_rr(CMP, RDX, R8)
            a.jcc('ne', lab)
            a.mov_mi32(RD('d_method'), code)
            a.jmp('pm_set')
            a.label(lab)
        a.label('pm_set')
        a.lea(RSI, M(RSI, 1, RCX, 1))                        # 空白の次
        # ---- target ----
        a.mov_mr(RD('d_pathp'), RSI)
        a.alu_mi8(CMP, M(RSI, 0), 0x2F)
        a.jcc('ne', 'pm_400')
        a.alu_rr(XOR, RCX, RCX, 0)
        a.mov_mi32(RD('d_pathq'), 0xFFFFFFFF, 0)
        a.label('pt_lp')
        a.movzx_rm8(RAX, M(RSI, 0, RCX, 1))
        a.alu_ri(CMP, RAX, 0x20, 0)
        a.jcc('e', 'pt_done')
        a.alu_ri(CMP, RAX, 0x21, 0)
        a.jcc('b', 'pm_400')
        a.alu_ri(CMP, RAX, 0x7E, 0)
        a.jcc('a', 'pm_400')
        a.alu_ri(CMP, RAX, 0x3F, 0)
        a.jcc('ne', 'pt_nq')
        a.mov_rm(RDX, RD('d_pathq'), 0)
        a.alu_ri(CMP, RDX, -1, 0)
        a.jcc('ne', 'pt_nq')
        a.mov_mr(RD('d_pathq'), RCX, 0)
        a.label('pt_nq')
        a.inc_r(RCX, 0)
        if 'uricap' not in self.rtmut:
            a.alu_ri(CMP, RCX, c['uri_max'], 0)
            a.jcc('be', 'pt_lp')
        else:
            a.jmp('pt_lp')
        fail(414)
        a.label('pt_done')
        a.mov_mr(RD('d_pathl'), RCX)
        a.mov_rm(RDX, RD('d_pathq'), 0)
        a.alu_ri(CMP, RDX, -1, 0)
        a.jcc('ne', 'pt_hasq')
        a.mov_rr(RDX, RCX, 0)
        a.label('pt_hasq')
        a.mov_mr(RD('d_pathq'), RDX)                         # '?' の位置 (無ければ全長) = 経路だけの長さ
        a.lea(RSI, M(RSI, 1, RCX, 1))
        # ---- version ----
        a.mov_ri64(RAX, 0x312E312F50545448)                  # "HTTP/1.1"
        a.alu_rm(CMP, RAX, M(RSI, 0))
        a.jcc('e', 'pv_ok')
        a.mov_ri64(RAX, 0x302E312F50545448)                  # "HTTP/1.0"
        a.alu_rm(CMP, RAX, M(RSI, 0))
        a.jcc('ne', 'pv_bad')
        a.mov_mi32(RD('d_ver10'), 1)
        a.jmp('pv_ok')
        a.label('pv_bad')
        a.alu_ri(CMP, M(RSI, 0), 0x50545448, 0)
        a.jcc('ne', 'pm_400')
        a.alu_mi8(CMP, M(RSI, 4), 0x2F)
        a.jcc('ne', 'pm_400')
        a.label('pv_505')
        fail(505)
        a.label('pv_ok')
        a.movzx_rm16(RAX, M(RSI, 8))
        a.alu_ri(CMP, RAX, 0x0A0D, 0)
        a.jcc('ne', 'pm_400')
        a.alu_ri(ADD, RSI, 10)
        # ---- header の行 ----
        a.label('ph_loop')
        a.movzx_rm16(RAX, M(RSI, 0))
        a.alu_ri(CMP, RAX, 0x0A0D, 0)
        a.jcc('e', 'ph_end')
        a.alu_ri(ADD, RD('d_hcount'), 1, 1)
        if 'hdrcount' not in self.rtmut:
            a.alu_ri(CMP, RD('d_hcount'), c['max_hdrs'], 1)
            a.jcc('g', 'ph_431')
        a.mov_rr(R8, RSI)
        a.label('pn_lp')
        a.movzx_rm8(RAX, M(RSI, 0))
        a.alu_ri(CMP, RAX, 0x3A, 0)
        a.jcc('e', 'pn_done')
        a.lea(RCX, RD('TOKTAB'))
        a.movzx_rm8(RDX, M(RCX, 0, RAX, 1))
        a.test_rr(RDX, RDX, 0)
        a.jcc('e', 'pm_400')
        a.alu_ri(ADD, RSI, 1)
        a.jmp('pn_lp')
        a.label('pn_done')
        a.mov_rr(R9, RSI)
        a.alu_rr(SUB, R9, R8)                                # r9 = 名前の長さ
        a.jcc('e', 'pm_400')
        a.alu_ri(ADD, RSI, 1)
        a.label('po_lp')
        a.movzx_rm8(RAX, M(RSI, 0))
        a.alu_ri(CMP, RAX, 0x20, 0)
        a.jcc('e', 'po_skip')
        a.alu_ri(CMP, RAX, 9, 0)
        a.jcc('ne', 'po_done')
        a.label('po_skip')
        a.alu_ri(ADD, RSI, 1)
        a.jmp('po_lp')
        a.label('po_done')
        a.mov_rr(R10, RSI)                                   # r10 = 値の始め
        a.label('pv_lp')
        a.movzx_rm8(RAX, M(RSI, 0))
        a.alu_ri(CMP, RAX, 0x0D, 0)
        a.jcc('e', 'pv_end')
        a.alu_ri(CMP, RAX, 9, 0)
        a.jcc('e', 'pv_adv')
        if 'ctlchar' not in self.rtmut:
            a.alu_ri(CMP, RAX, 0x20, 0)
            a.jcc('b', 'pm_400')
            a.alu_ri(CMP, RAX, 0x7F, 0)
            a.jcc('e', 'pm_400')
        a.label('pv_adv')
        a.alu_ri(ADD, RSI, 1)
        a.jmp('pv_lp')
        a.label('pv_end')
        a.alu_mi8(CMP, M(RSI, 1), 0x0A)
        a.jcc('ne', 'pm_400')
        a.mov_rr(R11, RSI)                                   # r11 = 値の終わり (空白を除く)
        a.label('pe_lp')
        a.alu_rr(CMP, R11, R10)
        a.jcc('be', 'pe_done')
        a.movzx_rm8(RAX, M(R11, -1))
        a.alu_ri(CMP, RAX, 0x20, 0)
        a.jcc('e', 'pe_trim')
        a.alu_ri(CMP, RAX, 9, 0)
        a.jcc('ne', 'pe_done')
        a.label('pe_trim')
        a.alu_ri(SUB, R11, 1)
        a.jmp('pe_lp')
        a.label('pe_done')
        a.alu_ri(ADD, RSI, 2)
        # ---- 名前の照合 (大文字小文字を区別しない) ----
        a.lea(RBX, RD('HDRTAB'))
        a.label('hn_lp')
        a.mov_rm(RAX, M(RBX, 0), 0)
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'ph_loop')                                # 知らない header
        a.alu_rr(CMP, RAX, R9, 0)
        a.jcc('ne', 'hn_next')
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label('hn_cmp')
        a.alu_rr(CMP, RCX, R9, 0)
        a.jcc('ae', 'hn_match')
        a.movzx_rm8(RAX, M(R8, 0, RCX, 1))
        a.alu_ri(OR, RAX, 0x20, 0)
        a.movzx_rm8(RDX, M(RBX, 8, RCX, 1))
        a.alu_rr(CMP, RAX, RDX, 0)
        a.jcc('ne', 'hn_next')
        a.inc_r(RCX, 0)
        a.jmp('hn_cmp')
        a.label('hn_next')
        a.alu_ri(ADD, RBX, 32)
        a.jmp('hn_lp')
        a.label('hn_match')
        a.mov_rm(RAX, M(RBX, 4), 0)
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('e', 'h_cl')
        a.alu_ri(CMP, RAX, 2, 0)
        a.jcc('e', 'h_tk')
        a.alu_ri(CMP, RAX, 3, 0)
        a.jcc('e', 'h_id')
        a.alu_ri(CMP, RAX, 4, 0)
        a.jcc('e', 'h_conn')
        a.alu_ri(CMP, RAX, 5, 0)
        a.jcc('e', 'h_te')
        a.alu_ri(CMP, RAX, 7, 0)
        a.jcc('e', 'h_ct')
        a.alu_ri(CMP, RAX, 8, 0)
        a.jcc('e', 'h_xf')
        a.mov_mi32(RD('d_ex'), 1)
        a.jmp('ph_loop')
        a.label('h_ct')
        a.alu_ri(CMP, RD('d_hasct'), 0, 1)
        a.jcc('ne', 'ph_loop')
        a.mov_mi32(RD('d_hasct'), 1)
        a.mov_mr(RD('d_ctp'), R10)
        a.alu_rr(SUB, R11, R10)
        a.mov_mr(RD('d_ctl'), R11)
        a.jmp('ph_loop')
        a.label('h_xf')
        a.alu_ri(CMP, RD('d_hasxf'), 0, 1)
        a.jcc('ne', 'ph_loop')
        a.mov_mi32(RD('d_hasxf'), 1)
        a.mov_mr(RD('d_xfp'), R10)
        a.alu_rr(SUB, R11, R10)
        a.mov_mr(RD('d_xfl'), R11)
        a.jmp('ph_loop')
        a.label('h_te')
        a.mov_mi32(RD('d_te'), 1)
        a.jmp('ph_loop')
        a.label('h_tk')
        a.alu_ri(CMP, RD('d_hastk'), 0, 1)
        a.jcc('ne', 'pm_400')                                # 券の header が 2 つ = 取り違えの元
        a.mov_mi32(RD('d_hastk'), 1)
        a.mov_mr(RD('d_tkp'), R10)
        a.alu_rr(SUB, R11, R10)
        a.mov_mr(RD('d_tkl'), R11)
        a.jmp('ph_loop')
        a.label('h_id')
        a.alu_ri(CMP, RD('d_hasid'), 0, 1)
        a.jcc('ne', 'pm_400')
        a.mov_mi32(RD('d_hasid'), 1)
        a.mov_mr(RD('d_idp'), R10)
        a.alu_rr(SUB, R11, R10)
        a.mov_mr(RD('d_idl'), R11)
        a.jmp('ph_loop')
        a.label('h_conn')
        # "close" (5) か "keep-alive" (10)
        a.alu_rr(SUB, R11, R10)
        a.alu_ri(CMP, R11, 5)
        a.jcc('ne', 'hc_ka')
        a.mov_ri64(RAX, 0x2020202020)
        a.movzx_rm8(RCX, M(R10, 4))
        a.shift_ri(SHL, RCX, 32, 1)
        a.mov_rm(RDX, M(R10, 0), 0)
        a.alu_rr(OR, RDX, RCX)
        a.alu_rr(OR, RDX, RAX)                               # 小文字にそろえる ('c''l''o''s''e')
        a.mov_ri64(RAX, 0x65736F6C63)
        a.alu_rr(CMP, RDX, RAX)
        a.jcc('ne', 'ph_loop')
        a.mov_mi32(RD('d_conn'), 1)
        a.jmp('ph_loop')
        a.label('hc_ka')
        a.alu_ri(CMP, R11, 10)
        a.jcc('ne', 'ph_loop')
        a.mov_ri64(RAX, 0x2020202020202020)
        a.mov_rm(RDX, M(R10, 0))
        a.alu_rr(OR, RDX, RAX)
        a.mov_ri64(RCX, int.from_bytes(b'keep-ali', 'little') | 0x2020202020202020)   # '-' (0x2D) は |0x20 で変わらない
        a.alu_rr(CMP, RDX, RCX)
        a.jcc('ne', 'ph_loop')
        a.movzx_rm16(RDX, M(R10, 8))
        a.alu_ri(OR, RDX, 0x2020, 0)
        a.alu_ri(CMP, RDX, int.from_bytes(b've', 'little'), 0)
        a.jcc('ne', 'ph_loop')
        a.mov_mi32(RD('d_conn'), 2)
        a.jmp('ph_loop')
        # content-length: 数字だけ・1〜9 桁・2 回目は断る
        a.label('h_cl')
        if 'clmulti' not in self.rtmut:
            a.alu_ri(CMP, RD('d_hascl'), 0, 1)
            a.jcc('ne', 'pm_400')
        a.mov_mi32(RD('d_hascl'), 1)
        a.alu_rr(SUB, R11, R10)
        a.jcc('e', 'pm_400')
        a.alu_ri(CMP, R11, 9)
        a.jcc('a', 'pm_400')
        a.alu_rr(XOR, RAX, RAX, 0)
        a.alu_rr(XOR, RCX, RCX, 0)
        a.label('cl_lp')
        a.alu_rr(CMP, RCX, R11)
        a.jcc('ae', 'cl_done')
        a.movzx_rm8(RDX, M(R10, 0, RCX, 1))
        a.alu_ri(SUB, RDX, 48, 0)
        a.alu_ri(CMP, RDX, 9, 0)
        a.jcc('a', 'pm_400')
        a.lea(RAX, M(RAX, 0, RAX, 4))
        a.lea(RAX, M(RDX, 0, RAX, 2))
        a.inc_r(RCX, 0)
        a.jmp('cl_lp')
        a.label('cl_done')
        a.mov_mr(RD('d_clen'), RAX)
        if 'bodycap' not in self.rtmut:
            a.alu_ri(CMP, RAX, c['body_max'], 0)
            a.jcc('a', 'ph_413')
        a.jmp('ph_loop')
        a.label('ph_413')
        fail(413)
        a.label('ph_431')
        fail(431)
        # ---- 終わり ----
        a.label('ph_end')
        a.alu_ri(ADD, RSI, 2)
        a.alu_rr(CMP, RSI, RDI)
        a.jcc('ne', 'ph_500')
        a.alu_ri(CMP, RD('d_te'), 0, 1)
        a.jcc('e', 'ph_te_ok')
        if 'tecl' not in self.rtmut:
            a.alu_ri(CMP, RD('d_hascl'), 0, 1)
            a.jcc('ne', 'pm_400')
        fail(501)
        a.label('ph_te_ok')
        a.alu_ri(CMP, RD('d_ex'), 0, 1)
        a.jcc('e', 'ph_ex_ok')
        fail(417)
        a.label('ph_ex_ok')
        # 接続を続けるか: HTTP/1.1 = 続ける (close と言われなければ)・HTTP/1.0 = 閉じる (keep-alive と言われなければ)
        a.alu_ri(CMP, RD('d_ver10'), 0, 1)
        a.jcc('ne', 'ph_10')
        a.alu_ri(CMP, RD('d_conn'), 1, 1)
        a.setcc('e', RAX)
        a.jmp('ph_setc')
        a.label('ph_10')
        a.alu_ri(CMP, RD('d_conn'), 2, 1)
        a.setcc('ne', RAX)
        a.label('ph_setc')
        a.movzx_rr8(RAX, RAX)
        a.mov_mr(RD('d_close'), RAX)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.ret()
        a.label('ph_500')
        fail(500)

    # ---------------------------------------------------------------- 試験用の経路 POST /_run?fuel=N (testrun の build だけ)
    def f_runtest(self):
        a = self.a
        self.fn('run_test')
        a.mov_rm(RAX, RD('d_clen'))
        a.alu_ri(CMP, RAX, 0xF000, 1)
        a.jcc('a', 'rtt_big')
        a.mov_rm(RSI, RD('d_rb'))
        a.alu_rm(ADD, RSI, RD('d_hend'))
        a.lea(RDI, BUF(OFF_BIN))
        a.mov_mr(RD('d_binlen'), RAX)
        a.mov_rr(RCX, RAX)
        a.rep_movsb()
        # fuel の解析: query が "?fuel=<数>" なら (上限 0xFFFFFFFF)・無ければ 30,000,000
        a.mov_ri32(R8, 30000000)
        a.mov_rm(RAX, RD('d_pathl'))
        a.alu_rm(SUB, RAX, RD('d_pathq'))
        a.alu_ri(CMP, RAX, 6, 1)
        a.jcc('b', 'rtt_fz')
        a.mov_rm(RSI, RD('d_pathp'))
        a.alu_rm(ADD, RSI, RD('d_pathq'))
        a.alu_ri(CMP, M(RSI, 1), 0x6C657566, 0)               # "fuel"
        a.jcc('ne', 'rtt_fz')
        a.alu_mi8(CMP, M(RSI, 5), 0x3D)
        a.jcc('ne', 'rtt_fz')
        a.alu_ri(ADD, RSI, 6, 1)
        a.alu_ri(SUB, RAX, 6, 1)
        a.alu_rr(XOR, R8, R8, 0)
        a.label('rtt_fl')
        a.test_rr(RAX, RAX)
        a.jcc('e', 'rtt_fz')
        a.movzx_rm8(RDX, M(RSI, 0))
        a.alu_ri(SUB, RDX, 48, 0)
        a.alu_ri(CMP, RDX, 9, 0)
        a.jcc('a', 'rtt_fz')
        a.lea(R8, M(R8, 0, R8, 4))
        a.lea(R8, M(RDX, 0, R8, 2))
        a.mov_ri32(RCX, 0xFFFFFFFF)
        a.alu_rr(CMP, R8, RCX)
        a.jcc('be', 'rtt_fok')
        a.mov_rr(R8, RCX)
        a.jmp('rtt_fz')
        a.label('rtt_fok')
        a.alu_ri(ADD, RSI, 1, 1)
        a.alu_ri(SUB, RAX, 1, 1)
        a.jmp('rtt_fl')
        a.label('rtt_fz')
        a.mov_mr(RD('d_fuel0'), R8)
        # 偽の環境: REQ の種類 0〜9
        a.lea(RDI, RD('REQF'))
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_ri32(RCX, 256)
        a.rep_stosb()
        for k, (off, ln) in enumerate(self.fakereq_off):
            a.mov_mi32(RD('REQF', 24 * k), 1)
            a.lea(RAX, RD('FAKEREQ', off))
            a.mov_mr(RD('REQF', 24 * k + 8), RAX)
            a.mov_mi32(RD('REQF', 24 * k + 16), ln)
        a.mov_mi32(RD('d_txn'), 0)
        a.mov_mi32(RD('d_mode'), 0)
        a.mov_mi32(RD('d_fake'), 1)
        a.call('one_pass')
        a.mov_mi32(RD('d_fake'), 0)
        # 結果の文字列
        a.lea(RDI, BUF(OFF_ANS))
        a.alu_ri(CMP, RD('d_vrc'), 0, 1)
        a.jcc('ne', 'rtt_rej')
        self.copy_str('s_t_v0', 14)
        a.mov_rm(RAX, RD('d_code'), 0)
        a.call('utoa')
        self.copy_str('s_t_fuel', 6)
        a.mov_rm(RAX, RD('d_used'), 0)
        a.call('utoa')
        self.copy_str('s_t_status', 8)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.alu_ri(CMP, RD('d_code'), 0, 1)
        a.jcc('ne', 'rtt_st0')
        a.mov_rm(RAX, RD('d_status'), 0)
        a.label('rtt_st0')
        a.call('utoa')
        self.copy_str('s_t_body', 6)
        a.alu_ri(CMP, RD('d_code'), 0, 1)
        a.jcc('ne', 'rtt_nl')
        a.mov_rm(RSI, RD('d_outp'))
        a.mov_rm(RCX, RD('d_outl'))
        a.alu_ri(CMP, RCX, 4096, 1)
        a.jcc('be', 'rtt_hl0')
        a.mov_ri32(RCX, 4096)
        a.label('rtt_hl0')
        a.lea(R8, RD('HEXD'))
        a.label('rtt_hx')
        a.test_rr(RCX, RCX)
        a.jcc('e', 'rtt_nl')
        a.movzx_rm8(RAX, M(RSI, 0))
        a.mov_rr(RDX, RAX, 0)
        a.shift_ri(SHR, RAX, 4, 0)
        a.movzx_rm8(RAX, M(R8, 0, RAX, 1))
        a.mov_mr8x(M(RDI, 0), RAX)
        a.alu_ri(AND, RDX, 15, 0)
        a.movzx_rm8(RDX, M(R8, 0, RDX, 1))
        a.mov_mr8x(M(RDI, 1), RDX)
        a.alu_ri(ADD, RDI, 2, 1)
        a.alu_ri(ADD, RSI, 1, 1)
        a.alu_ri(SUB, RCX, 1, 1)
        a.jmp('rtt_hx')
        a.label('rtt_rej')
        self.copy_str('s_t_rej', 7)
        a.mov_rm(RAX, RD('d_vrc'), 0)
        a.call('utoa')
        self.copy_str('s_t_pc', 4)
        a.mov_rm(RAX, RD('d_vpc'), 0)
        a.call('utoa')
        a.label('rtt_nl')
        a.mov_mi8(M(RDI, 0), 10)
        a.alu_ri(ADD, RDI, 1, 1)
        a.lea(RAX, BUF(OFF_ANS))
        a.alu_rr(SUB, RDI, RAX)
        a.mov_mr(RD('r_bodyl'), RDI)
        a.mov_mr(RD('r_bodyp'), RAX)
        a.mov_mi32(RD('r_status'), 200)
        a.mov_mi32(RD('r_ctype'), 0)
        a.call('send_response')
        self.endfn()
        a.label('rtt_big')
        a.mov_mi32(RD('r_status'), 413)
        a.lea(RAX, RD('s_errtext'))
        a.mov_mr(RD('r_bodyp'), RAX)
        a.mov_mi32(RD('r_bodyl'), 15)
        a.mov_mi32(RD('r_ctype'), 0)
        a.call('send_response')
        self.endfn()

    # ---------------------------------------------------------------- 経路を引いて、口を動かす
    def f_dispatch(self):
        a = self.a
        c = self.cfg
        # dispatch: eax = 0 (接続を続ける) / 1 (閉じる)
        self.fn('dispatch')
        if self.cfg['info']:
            self.info_branch()
        self.os_dispatch_extra()                    # Linux = atk_branch (cfg attacks の試験の build だけ・Windows は何もしない)
        if c.get('testrun'):
            a.alu_ri(CMP, RD('d_pathq'), 5, 1)
            a.jcc('ne', 'dp_notest')
            a.alu_ri(CMP, RD('d_method'), 2, 1)
            a.jcc('ne', 'dp_notest')
            a.mov_rm(RSI, RD('d_pathp'))
            a.lea(RDI, RD('s_runpath'))
            a.mov_ri32(RCX, 5)
            a.repe_cmpsb()
            a.jcc('ne', 'dp_notest')
            a.call('run_test')
            a.alu_rm(OR, RAX, RD('d_close'))
            self.endfn()
            a.label('dp_notest')
        if self.prof:
            a.alu_ri(CMP, RD('d_pathl'), 7, 1)
            a.jcc('ne', 'dp_nostats')
            a.mov_rm(RSI, RD('d_pathp'))
            a.lea(RDI, RD('s_stats_path'))
            a.mov_ri32(RCX, 7)
            a.repe_cmpsb()
            a.jcc('ne', 'dp_nostats')
            a.lea(RDI, BUF(OFF_ANS))
            for k, var in (('parse', ('p_acc', 0)), ('vm', ('p_acc', 8)), ('db', ('p_acc', 16)), ('resp', ('p_acc', 24)), ('n', ('p_n', 0)), ('rt', ('d_ndbio', 0)), ('qpf', ('d_qpf', 0))):
                self.copy_str('s_k_' + k, len(k) + 1)
                a.mov_rm(RAX, RD(var[0], var[1]))
                if k not in ('n', 'rt'):
                    a.shift_ri(SHR, RAX, 4, 1)               # 時間 (tick) は 16 で割って 32 bit に収める。要求の数はそのまま
                a.call('utoa')
                a.mov_mi8(M(RDI, 0), 10)
                a.alu_ri(ADD, RDI, 1)
            a.lea(RAX, BUF(OFF_ANS))
            a.alu_rr(SUB, RDI, RAX)
            a.mov_mr(RD('r_bodyl'), RDI)
            a.mov_mr(RD('r_bodyp'), RAX)
            a.mov_mi32(RD('r_status'), 200)
            a.mov_mi32(RD('r_ctype'), 0)
            a.call('send_response')
            a.alu_rm(OR, RAX, RD('d_close'))
            self.endfn()
            a.label('dp_nostats')
        a.lea(RBX, RD('ROUTES'))
        a.alu_rr(XOR, R12, R12, 0)
        a.label('rt_loop')
        a.mov_rm(RAX, M(RBX, 4), 0)
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'rt_end')
        a.mov_rm(RCX, RD('d_pathq'), 0)
        a.mov_rm(RDX, M(RBX, 24), 0)
        a.test_ri(RDX, 4)
        a.jcc('e', 'rt_nopat')
        # flags 4 = 経路の型 (bled.chain.onemap.wire の byte 列): 決まった byte は一致・1 (WILD) は「/ を含まない 1 byte 以上」・両方が同時に尽きる (onemap.match_wire と同じ手順)
        a.mov_rm(RSI, RD('d_pathp'))
        a.mov_rr(R8, RSI)
        a.alu_rr(ADD, R8, RCX)                               # R8 = 要求の経路の終わり
        a.lea(RDI, RD('ROUTES'))
        a.mov_rm(R9, M(RBX, 8), 0)
        a.alu_rr(ADD, RDI, R9)                               # RDI = 行の経路の型
        a.mov_rr(R9, RDI)
        a.alu_rr(ADD, R9, RAX)                               # R9 = 型の終わり
        a.label('pm_loop')
        a.alu_rr(CMP, RDI, R9)
        a.jcc('e', 'pm_end')
        a.movzx_rm8(RAX, M(RDI, 0))
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('e', 'pm_wild')
        a.alu_rr(CMP, RSI, R8)
        a.jcc('e', 'rt_next')
        a.movzx_rm8(RDX, M(RSI, 0))
        a.alu_rr(CMP, RAX, RDX, 0)
        a.jcc('ne', 'rt_next')
        a.alu_ri(ADD, RDI, 1)
        a.alu_ri(ADD, RSI, 1)
        a.jmp('pm_loop')
        a.label('pm_wild')
        a.alu_ri(ADD, RDI, 1)
        a.alu_rr(CMP, RSI, R8)
        a.jcc('e', 'rt_next')
        a.movzx_rm8(RDX, M(RSI, 0))
        a.alu_ri(CMP, RDX, 47, 0)
        a.jcc('e', 'rt_next')
        a.label('pm_wl')
        a.alu_ri(ADD, RSI, 1)
        a.alu_rr(CMP, RSI, R8)
        a.jcc('e', 'pm_loop')
        a.movzx_rm8(RDX, M(RSI, 0))
        a.alu_ri(CMP, RDX, 47, 0)
        a.jcc('ne', 'pm_wl')
        a.jmp('pm_loop')
        a.label('pm_end')
        a.alu_rr(CMP, RSI, R8)
        a.jcc('ne', 'rt_next')
        a.jmp('rt_matched')
        a.label('rt_nopat')
        a.test_ri(RDX, 2)
        a.jcc('ne', 'rt_pref')
        a.alu_rr(CMP, RAX, RCX, 0)
        if 'prefix' in self.rtmut:
            a.jcc('a', 'rt_next')                            # 誤り: 前方一致 (経路の表の方が短ければ通す)
        else:
            a.jcc('ne', 'rt_next')
        a.jmp('rt_cmp')
        a.label('rt_pref')                                   # 前方一致の経路: 要求の経路が表の経路より短ければ外れ
        a.alu_rr(CMP, RCX, RAX, 0)
        a.jcc('b', 'rt_next')
        a.label('rt_cmp')
        a.mov_rm(RSI, RD('d_pathp'))
        a.lea(RDI, RD('ROUTES'))
        a.mov_rm(RCX, M(RBX, 8), 0)
        a.alu_rr(ADD, RDI, RCX)
        a.mov_rr(RCX, RAX, 0)
        a.repe_cmpsb()
        a.jcc('ne', 'rt_next')
        a.label('rt_matched')
        a.mov_ri32(R12, 1)
        if 'method' not in self.rtmut:
            a.mov_rm(RAX, M(RBX, 0), 0)
            a.alu_ri(CMP, RAX, -1, 0)
            a.jcc('e', 'rt_found')                           # method = 0xFFFFFFFF: どの method でも口に渡す
            a.alu_rm(CMP, RAX, RD('d_method'), 0)
            a.jcc('ne', 'rt_next')
        a.jmp('rt_found')
        a.label('rt_next')
        a.alu_ri(ADD, RBX, 32)
        a.jmp('rt_loop')
        a.label('rt_end')
        a.test_rr(R12, R12)
        a.jcc('ne', 'dp_405')
        a.mov_ri32(RAX, 404)
        a.jmp('dp_err')
        a.label('dp_405')
        a.mov_ri32(RAX, 405)
        a.label('dp_err')
        a.mov_mr(RD('r_status'), RAX)
        a.lea(RAX, RD('s_errtext'))
        a.mov_mr(RD('r_bodyp'), RAX)
        a.mov_mi32(RD('r_bodyl'), 15)
        a.mov_mi32(RD('r_ctype'), 0)
        a.call('send_response')
        a.alu_rm(OR, RAX, RD('d_close'))
        self.endfn()
        a.label('rt_found')
        a.mov_mr(RD('d_route'), RBX)
        a.mov_mi32(RD('d_callno'), 0)
        a.call('run_mouth')
        a.mov_rm(RAX, RD('d_status'))
        a.mov_rm(RCX, RD('d_outp'))
        a.mov_rm(RDX, RD('d_outl'))
        a.alu_ri(CMP, RD('d_more'), 0, 1)
        a.jcc('e', 'dp_plain')
        a.alu_ri(CMP, RAX, 200)
        a.jcc('ne', 'dp_plain')
        a.mov_mr(RD('r_bodyp'), RCX)
        a.mov_mr(RD('r_bodyl'), RDX)
        a.call('stream_begin')
        a.mov_mr(RD('d_sendres'), RAX)
        a.call('tx_cleanup')                                 # 口が閉じなかった transaction (流れの 1 つ目の塊が DB を引いた時) は取り消す
        a.mov_rm(RAX, RD('d_sendres'))
        self.endfn()
        a.label('dp_plain')
        # 結果 → 応答
        a.mov_rm(RAX, RD('d_status'))
        a.mov_rm(RCX, RD('d_outp'))
        a.mov_rm(RDX, RD('d_outl'))
        a.alu_ri(CMP, RAX, 200)
        if 'status' in self.rtmut:
            a.jmp('dp_st_ok')                                # 誤り: 口が返した 1xx をそのまま返す
        a.jcc('ae', 'dp_st_ok')
        a.mov_ri32(RAX, 500)
        a.lea(RCX, RD('s_badstatus'))
        a.mov_ri32(RDX, 19)
        a.label('dp_st_ok')
        a.mov_mr(RD('r_status'), RAX)
        a.mov_mr(RD('r_bodyp'), RCX)
        a.mov_mr(RD('r_bodyl'), RDX)
        a.mov_mi32(RD('r_ctype'), 0)
        a.test_rr(RDX, RDX)
        a.jcc('e', 'dp_ct_done')
        a.movzx_rm8(RAX, M(RCX, 0))
        a.alu_ri(CMP, RAX, 0x5B, 0)
        a.jcc('e', 'dp_ct_json')
        a.alu_ri(CMP, RAX, 0x7B, 0)
        a.jcc('ne', 'dp_ct_done')
        a.label('dp_ct_json')
        a.mov_mi32(RD('r_ctype'), 1)
        a.label('dp_ct_done')
        a.call('send_response')
        a.mov_mr(RD('d_sendres'), RAX)
        a.call('tx_cleanup')
        a.mov_rm(RAX, RD('d_sendres'))
        a.alu_rm(OR, RAX, RD('d_close'))
        self.endfn()

    # ---------------------------------------------------------------- 応答を組んで送る
    def f_response(self):
        a = self.a
        # send_response: r_status・r_bodyp・r_bodyl・r_ctype (0 = text・1 = json)・d_close から応答を組んで送る。eax = 0 送れた・1 送れなかった
        if self.prof:
            self.fn('send_response')
            self.pstart(3)
            a.call('send_response_i')
            self.pend(3, 3)
            self.endfn()
        self.fn('send_response_i' if self.prof else 'send_response')
        a.mov_rm(RAX, RD('d_cs'))
        a.mov_rm(RCX, M(RAX, 0))
        a.alu_rm(CMP, RCX, RD('sCli'))
        a.jcc('e', 'sr_same')
        a.alu_ri(ADD, RD('d_cmis'), 1)
        a.label('sr_same')
        a.lea(RDI, BUF(OFF_RSP))
        self.copy_str('s_http', 9)
        a.mov_rm(RAX, RD('r_status'), 0)
        a.alu_rr(XOR, RDX, RDX, 0)
        a.mov_ri32(RCX, 100)
        a.div_r(RCX)
        a.alu_ri(ADD, RAX, 48, 0)
        a.mov_mr8x(M(RDI, 0), RAX)
        a.mov_rr(RAX, RDX, 0)
        a.alu_rr(XOR, RDX, RDX, 0)
        a.mov_ri32(RCX, 10)
        a.div_r(RCX)
        a.alu_ri(ADD, RAX, 48, 0)
        a.mov_mr8x(M(RDI, 1), RAX)
        a.alu_ri(ADD, RDX, 48, 0)
        a.mov_mr8x(M(RDI, 2), RDX)
        a.mov_mi8(M(RDI, 3), 0x20)
        a.alu_ri(ADD, RDI, 4)
        # 理由の句
        a.mov_rm(RAX, RD('r_status'), 0)
        a.lea(RBX, RD('REASONS'))
        a.label('rs_lp')
        a.mov_rm(RCX, M(RBX, 0), 0)
        a.test_rr(RCX, RCX, 0)
        a.jcc('e', 'rs_other')
        a.alu_rr(CMP, RCX, RAX, 0)
        a.jcc('e', 'rs_found')
        a.alu_ri(ADD, RBX, 64)
        a.jmp('rs_lp')
        a.label('rs_found')
        a.mov_rm(RCX, M(RBX, 4), 0)
        a.lea(RSI, M(RBX, 8))
        a.rep_movsb()
        a.jmp('rs_done')
        a.label('rs_other')
        a.alu_ri(CMP, RAX, 400, 0)
        a.jcc('ae', 'rs_o4')
        self.copy_str('s_other_ok', 2)
        a.jmp('rs_done')
        a.label('rs_o4')
        a.alu_ri(CMP, RAX, 500, 0)
        a.jcc('ae', 'rs_o5')
        self.copy_str('s_other_cli', 12)
        a.jmp('rs_done')
        a.label('rs_o5')
        self.copy_str('s_other_srv', 12)
        a.label('rs_done')
        # Content-Type・Content-Length
        a.alu_ri(CMP, RD('r_ctype'), 0, 1)
        a.jcc('e', 'rs_text')
        self.copy_str('s_ct_json', len(b'\r\nContent-Type: application/json\r\nContent-Length: '))
        a.jmp('rs_len')
        a.label('rs_text')
        self.copy_str('s_ct_text', len(b'\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: '))
        a.label('rs_len')
        a.mov_rm(RAX, RD('r_bodyl'), 0)
        if 'resplen' in self.rtmut:
            a.alu_ri(SUB, RAX, 1, 0)                         # 誤り: 長さを 1 つ少なく書く
        a.call('utoa')
        a.alu_ri(CMP, RD('d_close'), 0, 1)
        a.jcc('e', 'rs_ka')
        self.copy_str('s_cl', len(b'\r\nConnection: close\r\n\r\n'))
        a.jmp('rs_body')
        a.label('rs_ka')
        self.copy_str('s_ka', len(b'\r\nConnection: keep-alive\r\n\r\n'))
        a.label('rs_body')
        a.mov_rm(RSI, RD('r_bodyp'))
        a.mov_rm(RCX, RD('r_bodyl'))
        a.rep_movsb()
        a.lea(RBX, BUF(OFF_RSP))
        a.alu_rr(SUB, RDI, RBX)
        a.mov_rr(RSI, RDI)                                   # rsi = 送る長さ・rbx = 送る場所
        a.label('sd_lp')
        a.test_rr(RSI, RSI)
        a.jcc('e', 'sd_ok')
        self.api('send', V('sCli'), R(RBX), R(RSI), I(0))
        a.test_rr(RAX, RAX, 0)
        a.jcc('le', 'sd_fail')
        a.mov_rr(RAX, RAX, 0)
        a.alu_rr(ADD, RBX, RAX)
        a.alu_rr(SUB, RSI, RAX)
        a.jmp('sd_lp')
        a.label('sd_ok')
        self.retv(0)
        a.label('sd_fail')
        a.alu_ri(ADD, RD('d_csf'), 1)
        self.api('WSAGetLastError')
        a.mov_mr(RD('d_err'), RAX)
        self.retv(1)

    # ---------------------------------------------------------------- PostgreSQL と話す (PgBouncer へ 1 本の接続を持ち続ける)
    # d_cerr の番号 (口が RESPDB で受ける "denied code N"): 5 = DB が ErrorResponse を返した・6 = 接続・通信の失敗・7 = 通信の規約に合わない応答・9 = 引数が大きすぎる
    def f_db(self):
        a = self.a
        c = self.cfg
        OPEN_END = OFF_OPEN + 0x800
        FIN_END = OFF_OPEN + 0x1000

        def append_q(label, n):
            """DBW の d_dbwp に、定数の message (label・n byte) を足す"""
            a.mov_rm(RDI, RD('d_dbwp'))
            self.copy_str(label, n)
            a.mov_mr(RD('d_dbwp'), RDI)

        def push_kind(v):
            """今の batch に、応答を読む組を 1 つ足す (0 = 単純な問い合わせ・行 0 / 1 = open・行 1 / 2 = 式の呼び出し・行 1 / 3 = finish・行 1)"""
            a.mov_rm(RAX, RD('d_nsets'))
            a.lea(RCX, RD('KINDS'))
            a.mov_ri32(RDX, v)
            a.mov_mr(M(RCX, 0, RAX, 8), RDX)
            a.alu_ri(ADD, RD('d_nsets'), 1, 1)

        def build_call(stmt, nargs_zero=True):
            """Parse + Bind + Execute + Sync を足す。stmt = 即値 (open = 0・finish = 65536) なら、引数 0 個・券は header の物"""
            a.mov_rm(RAX, RD('d_stmt'))
            a.mov_mr(RD('d_sv_stmt'), RAX)
            a.mov_rm(RAX, RD('d_nargs'))
            a.mov_mr(RD('d_sv_nargs'), RAX)
            a.mov_mi32(RD('d_stmt'), stmt)
            a.mov_mi32(RD('d_nargs'), 0)
            a.call('db_build')
            a.mov_rm(RCX, RD('d_sv_stmt'))
            a.mov_mr(RD('d_stmt'), RCX)
            a.mov_rm(RCX, RD('d_sv_nargs'))
            a.mov_mr(RD('d_nargs'), RCX)

        # ---- db_call: do_call から呼ばれる。1 要求 = 1 transaction。最初の呼び出しで BEGIN + open + 式 を 1 回で送る。callee-saved (rbx rbp r12〜r15) を保つ ----
        for nm in ('db_call', 'db_txc', 'db_txr'):
            if self.prof:
                self.fn(nm, save=True)
                self.pstart(2)
                a.call(nm + '_i')
                self.pend(2, 2)
                self.endfn(save=True)
        self.fn('db_call_i' if self.prof else 'db_call', save=True)
        a.mov_mi32(RD('d_have_res'), 1)
        a.mov_mi32(RD('d_cerr'), 0)
        a.mov_mi32(RD('d_ncols'), 0)
        a.mov_mi32(RD('d_resp_l'), 0)
        a.mov_mi32(RD('d_retry'), 0)
        a.alu_ri(CMP, RD('d_txn'), 2, 1)
        a.jcc('e', 'dbc_closed')
        a.label('dbc_try')
        a.alu_ri(CMP, RD('sDb'), 0, 1)
        a.jcc('ne', 'dbc_have')
        a.alu_ri(CMP, RD('d_txn'), 0, 1)
        a.jcc('ne', 'dbc_e6')                                # transaction の途中で接続が無い = 前の書き込みが消えている。やり直さない
        a.call('db_connect')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'dbc_e6')
        a.mov_mi32(RD('d_fresh'), 1)
        a.jmp('dbc_build')
        a.label('dbc_have')
        a.mov_mi32(RD('d_fresh'), 0)
        a.label('dbc_build')
        a.lea(RAX, BUF(OFF_DBW))
        a.mov_mr(RD('d_dbwp'), RAX)
        a.mov_mi32(RD('d_nsets'), 0)
        a.mov_mi32(RD('d_batch_begin'), 0)
        a.alu_ri(CMP, RD('d_txn'), 0, 1)
        a.jcc('ne', 'dbc_nobegin')
        a.mov_mi32(RD('d_batch_begin'), 1)
        append_q('Q_BEGIN', self.q_begin_len)
        push_kind(0)
        build_call(0)
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'dbc_e9')
        push_kind(1)
        a.label('dbc_nobegin')
        a.call('db_build')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'dbc_e9')
        push_kind(2)
        a.alu_ri(CMP, RD('d_cwith'), 0, 1)
        a.jcc('e', 'dbc_nc')
        append_q('Q_COMMIT', self.q_commit_len)                 # CALLC: 確定を、式と同じ batch で送る
        push_kind(0)
        a.label('dbc_nc')
        a.lea(RCX, BUF(OFF_DBW))
        a.mov_rm(RDX, RD('d_dbwp'))
        a.alu_rr(SUB, RDX, RCX)
        a.call('db_send')
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'dbc_recv')
        a.label('dbc_again')                                 # 使い回した接続が切れていた: transaction を始める前なら、1 回だけ繋ぎ直して同じ batch をやり直す
        a.call('db_close')
        a.alu_ri(CMP, RD('d_fresh'), 0, 1)
        a.jcc('ne', 'dbc_e6')
        a.alu_ri(CMP, RD('d_retry'), 0, 1)
        a.jcc('ne', 'dbc_e6')
        a.alu_ri(CMP, RD('d_txn'), 0, 1)
        a.jcc('ne', 'dbc_e6')
        a.mov_mi32(RD('d_retry'), 1)
        a.jmp('dbc_try')
        a.label('dbc_recv')
        a.call('db_run_sets')
        a.alu_ri(CMP, RD('d_batch_begin'), 0, 1)
        a.jcc('e', 'dbc_nb2')
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('e', 'dbc_nb2')                                # 何も受け取れずに切れた: transaction は始まっていない
        a.mov_mi32(RD('d_txn'), 1)
        a.label('dbc_nb2')
        a.alu_ri(CMP, RD('d_cwith'), 0, 1)
        a.jcc('e', 'dbc_nb3')
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('e', 'dbc_nb3')
        a.mov_mi32(RD('d_txn'), 2)                              # CALLC: 確定まで送った (成功でも、確定が断られても、この transaction は閉じた)
        a.label('dbc_nb3')
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'dbc_end')
        a.alu_ri(CMP, RAX, 5, 0)
        a.jcc('e', 'dbc_e5')
        a.alu_ri(CMP, RAX, 7, 0)
        a.jcc('e', 'dbc_e7')
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('e', 'dbc_again')                              # 1 = 何も受け取れずに切れた
        a.label('dbc_e6')
        a.call('db_close')
        a.mov_mi32(RD('d_cerr'), 6)
        a.jmp('dbc_fail')
        a.label('dbc_e7')
        a.call('db_close')
        a.mov_mi32(RD('d_cerr'), 7)
        a.jmp('dbc_fail')
        a.label('dbc_e9')
        a.mov_mi32(RD('d_cerr'), 9)
        a.jmp('dbc_fail')
        a.label('dbc_e5')
        a.mov_mi32(RD('d_cerr'), 5)
        a.jmp('dbc_fail')
        a.label('dbc_closed')
        a.mov_mi32(RD('d_cerr'), 12)
        a.label('dbc_fail')
        a.mov_mi32(RD('d_ncols'), 0)
        a.label('dbc_end')
        a.mov_rm(RAX, RD('d_cerr'), 0)
        self.endfn(save=True)

        # ---- db_run_sets: 送った batch の応答を、d_nsets 組・順に読む。eax = 0 ok・1 = 最初の組で何も受け取れずに切れた・5 = DB が ErrorResponse・6 = 通信の失敗・7 = 規約に合わない ----
        self.fn('db_run_sets')
        a.mov_mi32(RD('d_dbrn'), 0)
        a.mov_mi32(RD('d_dbrp'), 0)
        a.mov_mi32(RD('d_dbgot'), 0)
        a.mov_mi32(RD('d_si'), 0)
        a.mov_mi32(RD('d_anyerr'), 0)
        a.label('rs2_lp')
        a.mov_rm(RAX, RD('d_si'))
        a.alu_rm(CMP, RAX, RD('d_nsets'))
        a.jcc('ae', 'rs2_done')
        a.lea(RCX, RD('KINDS'))
        a.mov_rm(RDX, M(RCX, 0, RAX, 8))
        a.alu_ri(CMP, RDX, 0, 0)
        a.jcc('ne', 'rs2_k1')
        a.mov_mi32(RD('d_xrows'), 0)
        a.lea(RAX, BUF(OFF_OPEN))
        a.mov_mr(RD('d_rowdst'), RAX)
        a.lea(RAX, BUF(OPEN_END))
        a.mov_mr(RD('d_rowend'), RAX)
        a.lea(RAX, RD('COLSO'))
        a.mov_mr(RD('d_colstab'), RAX)
        a.jmp('rs2_go')
        a.label('rs2_k1')
        a.alu_ri(CMP, RDX, 1, 0)
        a.jcc('ne', 'rs2_k2')
        a.mov_mi32(RD('d_xrows'), 1)
        a.lea(RAX, BUF(OFF_OPEN))
        a.mov_mr(RD('d_rowdst'), RAX)
        a.lea(RAX, BUF(OPEN_END))
        a.mov_mr(RD('d_rowend'), RAX)
        a.lea(RAX, RD('COLSO'))
        a.mov_mr(RD('d_colstab'), RAX)
        a.jmp('rs2_go')
        a.label('rs2_k2')
        a.alu_ri(CMP, RDX, 2, 0)
        a.jcc('ne', 'rs2_k3')
        a.mov_mi32(RD('d_xrows'), 1)
        a.lea(RAX, BUF(OFF_ANS + 8))
        a.mov_mr(RD('d_rowdst'), RAX)
        a.lea(RAX, BUF(OFF_ANS + 8 + ANS_MAX))
        a.mov_mr(RD('d_rowend'), RAX)
        a.lea(RAX, RD('COLS'))
        a.mov_mr(RD('d_colstab'), RAX)
        a.jmp('rs2_go')
        a.label('rs2_k3')
        a.mov_mi32(RD('d_xrows'), 1)
        a.lea(RAX, BUF(OPEN_END))
        a.mov_mr(RD('d_rowdst'), RAX)
        a.lea(RAX, BUF(FIN_END))
        a.mov_mr(RD('d_rowend'), RAX)
        a.lea(RAX, RD('COLSF'))
        a.mov_mr(RD('d_colstab'), RAX)
        a.label('rs2_go')
        a.call('db_result')
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'rs2_ok')
        a.alu_ri(CMP, RAX, 3, 0)
        a.jcc('e', 'rs2_7')
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('ne', 'rs2_6')
        a.alu_ri(CMP, RD('d_si'), 0, 1)
        a.jcc('ne', 'rs2_6')
        self.retv(1)
        a.label('rs2_6')
        self.retv(6)
        a.label('rs2_7')
        self.retv(7)
        a.label('rs2_ok')
        a.alu_ri(CMP, RD('d_dberr'), 0, 1)
        a.jcc('e', 'rs2_noerr')
        a.mov_mi32(RD('d_anyerr'), 1)
        a.label('rs2_noerr')
        # 式の呼び出しの組なら、列の数を口に見せる (失敗の時は 0 のまま)
        a.mov_rm(RAX, RD('d_si'))
        a.lea(RCX, RD('KINDS'))
        a.mov_rm(RDX, M(RCX, 0, RAX, 8))
        a.alu_ri(CMP, RDX, 2, 0)
        a.jcc('ne', 'rs2_nk2')
        a.alu_ri(CMP, RD('d_dberr'), 0, 1)
        a.jcc('ne', 'rs2_next')
        a.mov_rm(RAX, RD('d_ncols_cur'))
        a.mov_mr(RD('d_ncols'), RAX)
        a.mov_mi32(RD('d_resp_l'), 0)
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('be', 'rs2_norb')                              # 列 1 が無い (門が閉じている・列が 1 つだけ)
        a.lea(RSI, RD('COLS'))
        a.mov_rm(R8, M(RSI, 24), 0)
        a.alu_ri(CMP, R8, -1, 0)
        a.jcc('e', 'rs2_norb')                               # NULL
        a.mov_rm(RAX, M(RSI, 16))
        a.mov_mr(RD('d_resp_p'), RAX)
        a.mov_mr(RD('d_resp_l'), R8)
        a.label('rs2_norb')
        a.jmp('rs2_next')
        a.label('rs2_nk2')
        a.alu_ri(CMP, RDX, 1, 0)
        a.jcc('ne', 'rs2_next')
        a.alu_ri(CMP, RD('d_dberr'), 0, 1)
        a.jcc('ne', 'rs2_next')
        # open の結果の 2 列 (要求の id・時刻) を、口が REQ 7 / 8 で読めるようにする
        a.lea(RSI, RD('COLSO'))
        a.lea(RDI, RD('REQF'))
        for col, kind in ((1, 7), (2, 8)):
            skip = 'rs2_nocol%d' % kind
            a.alu_ri(CMP, RD('d_ncols_cur'), col, 1)
            a.jcc('be', skip)
            a.mov_rm(RAX, M(RSI, 16 * col + 8))
            a.alu_ri(CMP, RAX, -1, 0)
            a.jcc('e', skip)
            a.mov_mi32(M(RDI, 24 * kind), 1)
            a.mov_mr(M(RDI, 24 * kind + 16), RAX)
            a.mov_rm(RAX, M(RSI, 16 * col))
            a.mov_mr(M(RDI, 24 * kind + 8), RAX)
            a.label(skip)
        a.label('rs2_next')
        a.alu_ri(ADD, RD('d_si'), 1, 1)
        a.jmp('rs2_lp')
        a.label('rs2_done')
        a.alu_ri(CMP, RD('d_anyerr'), 0, 1)
        a.jcc('ne', 'rs2_5')
        self.retv(0)
        a.label('rs2_5')
        self.retv(5)

        # ---- db_txc: 確定 (COMMIT)。監査の無い書き込みは、確定の時に DB の deferred trigger が断る (ErrorResponse → 5・取り消される)。eax = 0 確定した・5 DB が拒んだ (取り消された)・6・7・12 = 既に閉じている ----
        self.fn('db_txc_i' if self.prof else 'db_txc', save=True)
        a.alu_ri(CMP, RD('d_txn'), 2, 1)
        a.jcc('e', 'txc_closed')
        a.alu_ri(CMP, RD('d_txn'), 0, 1)
        a.jcc('ne', 'txc_do')
        a.mov_mi32(RD('d_txn'), 2)                           # 何も呼ばずに確定 = 何もしない
        self.retv(0, save=True)
        a.label('txc_closed')
        self.retv(12, save=True)
        a.label('txc_do')
        a.alu_ri(CMP, RD('sDb'), 0, 1)
        a.jcc('e', 'txc_e6')
        a.lea(RAX, BUF(OFF_DBW))
        a.mov_mr(RD('d_dbwp'), RAX)
        a.mov_mi32(RD('d_nsets'), 0)
        append_q('Q_COMMIT', self.q_commit_len)
        push_kind(0)
        a.lea(RCX, BUF(OFF_DBW))
        a.mov_rm(RDX, RD('d_dbwp'))
        a.alu_rr(SUB, RDX, RCX)
        a.call('db_send')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'txc_e6')
        a.call('db_run_sets')
        a.mov_mi32(RD('d_txn'), 2)
        a.mov_mr(RD('d_sv_nargs'), RAX)
        a.alu_ri(CMP, RAX, 0, 0)
        a.jcc('e', 'txc_ok')
        a.alu_ri(CMP, RAX, 5, 0)
        a.jcc('e', 'txc_ok')                                 # 5 = 取り消された (接続はそのまま)
        a.call('db_close')
        a.label('txc_ok')
        a.mov_rm(RAX, RD('d_sv_nargs'))
        a.alu_ri(CMP, RAX, 1, 0)
        a.jcc('ne', 'txc_ret')
        a.mov_ri32(RAX, 6)
        a.label('txc_ret')
        self.endfn(save=True)
        a.label('txc_e6')
        a.mov_mi32(RD('d_txn'), 2)
        a.call('db_close')
        self.retv(6, save=True)

        # ---- db_txr: 取り消し (ROLLBACK)。eax = 0・6・7・12 ----
        self.fn('db_txr_i' if self.prof else 'db_txr', save=True)
        a.alu_ri(CMP, RD('d_txn'), 2, 1)
        a.jcc('e', 'txr_closed')
        a.alu_ri(CMP, RD('d_txn'), 0, 1)
        a.jcc('ne', 'txr_do')
        a.mov_mi32(RD('d_txn'), 2)
        self.retv(0, save=True)
        a.label('txr_closed')
        self.retv(12, save=True)
        a.label('txr_do')
        a.mov_mi32(RD('d_txn'), 2)
        a.alu_ri(CMP, RD('sDb'), 0, 1)
        a.jcc('e', 'txr_ok')                                 # 接続が無い = transaction は DB の側で消えている
        a.lea(RAX, BUF(OFF_DBW))
        a.mov_mr(RD('d_dbwp'), RAX)
        a.mov_mi32(RD('d_nsets'), 0)
        append_q('Q_ROLLBACK', self.q_rollback_len)
        push_kind(0)
        a.lea(RCX, BUF(OFF_DBW))
        a.mov_rm(RDX, RD('d_dbwp'))
        a.alu_rr(SUB, RDX, RCX)
        a.call('db_send')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'txr_e6')
        a.call('db_run_sets')
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'txr_ok')
        a.label('txr_e6')
        a.call('db_close')
        self.retv(6, save=True)
        a.label('txr_ok')
        self.retv(0, save=True)

        # ---- tx_cleanup: 応答を返した後に、口が閉じなかった transaction を取り消す ----
        self.fn('tx_cleanup')
        a.alu_ri(CMP, RD('d_txn'), 1, 1)
        a.jcc('ne', 'txcl_done')
        a.call('db_txr')
        a.label('txcl_done')
        self.endfn()

        # ---- db_close ----
        self.fn('db_close')
        a.alu_ri(CMP, RD('sDb'), 0, 1)
        a.jcc('e', 'dcl_done')
        self.api('closesocket', V('sDb'))
        a.mov_mi32(RD('sDb'), 0)
        a.label('dcl_done')
        self.endfn()

        # ---- db_send: rcx = 送る場所・rdx = 長さ。eax = 0 送れた・1 失敗 ----
        self.fn('db_send')
        a.alu_ri(ADD, RD('d_ndbio'), 1, 1)                   # DB への往復 (送った batch) の数
        a.mov_rr(RBX, RCX)
        a.mov_rr(RSI, RDX)
        a.label('ds_lp')
        a.test_rr(RSI, RSI)
        a.jcc('e', 'ds_ok')
        self.api('send', V('sDb'), R(RBX), R(RSI), I(0))
        a.test_rr(RAX, RAX, 0)
        a.jcc('le', 'ds_fail')
        a.mov_rr(RAX, RAX, 0)
        a.alu_rr(ADD, RBX, RAX)
        a.alu_rr(SUB, RSI, RAX)
        a.jmp('ds_lp')
        a.label('ds_ok')
        self.retv(0)
        a.label('ds_fail')
        self.retv(1)

        # ---- db_connect: socket → connect → startup → ReadyForQuery まで。eax = 0 / 1 ----
        self.fn('db_connect')
        self.api('socket', I(2), I(1), I(6))
        a.alu_ri(CMP, RAX, -1)
        a.jcc('e', 'dco_fail0')
        a.mov_mr(RD('sDb'), RAX)
        self.setopt_c(6, 1, 1, 'sDb')
        self.sockopt_timeo('snd', c['snd_ms'], 'sDb')
        self.sockopt_timeo('rcv', c['db_rcv_ms'], 'sDb')
        self.api('connect', V('sDb'), A('SA_DB'), I(16))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'dco_fail')
        a.alu_ri(ADD, RD('d_ndbconn'), 1, 1)
        a.lea(RCX, RD('PG_STARTUP'))
        a.mov_ri32(RDX, self.startup_len)
        a.call('db_send')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'dco_fail')
        a.mov_mi32(RD('d_dbrn'), 0)
        a.mov_mi32(RD('d_dbrp'), 0)
        a.mov_mi32(RD('d_dbgot'), 0)
        a.label('dco_lp')
        a.call('db_read_msg')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'dco_fail')
        a.mov_rm(RAX, RD('d_mtype'))
        a.alu_ri(CMP, RAX, 0x5A, 0)                          # 'Z' ReadyForQuery
        a.jcc('e', 'dco_z')
        a.alu_ri(CMP, RAX, 0x52, 0)                          # 'R' Authentication: 0 (Ok) だけ受ける
        a.jcc('ne', 'dco_nr')
        a.alu_ri(CMP, RD('d_mlen'), 4, 1)
        a.jcc('ne', 'dco_fail')
        a.mov_rm(RSI, RD('d_mptr'))
        a.alu_ri(CMP, M(RSI, 0), 0, 0)
        a.jcc('ne', 'dco_fail')
        a.jmp('dco_lp')
        a.label('dco_nr')
        a.alu_ri(CMP, RAX, 0x53, 0)                          # 'S' ParameterStatus
        a.jcc('e', 'dco_lp')
        a.alu_ri(CMP, RAX, 0x4B, 0)                          # 'K' BackendKeyData
        a.jcc('e', 'dco_lp')
        a.alu_ri(CMP, RAX, 0x4E, 0)                          # 'N' NoticeResponse
        a.jcc('e', 'dco_lp')
        a.jmp('dco_fail')
        a.label('dco_z')
        a.mov_rm(RAX, RD('d_dbrp'))
        a.alu_rm(CMP, RAX, RD('d_dbrn'))
        a.jcc('ne', 'dco_fail')
        self.retv(0)
        a.label('dco_fail')
        a.call('db_close')
        a.label('dco_fail0')
        self.retv(1)

        # ---- db_need: rcx = 要る byte 数。DBR の [dbrp, dbrn) がそれだけになるまで recv。eax = 0 / 1 (切れた・時間切れ) ----
        self.fn('db_need')
        a.mov_mr(RD('d_cur'), RCX)
        a.label('nd_lp')
        a.mov_rm(RAX, RD('d_dbrn'))
        a.alu_rm(SUB, RAX, RD('d_dbrp'))
        a.alu_rm(CMP, RAX, RD('d_cur'))
        a.jcc('ae', 'nd_ok')
        a.mov_rm(RCX, RD('d_dbrp'))
        a.test_rr(RCX, RCX)
        a.jcc('e', 'nd_recv')
        a.lea(RSI, BUF(OFF_DBR))
        a.alu_rr(ADD, RSI, RCX)
        a.lea(RDI, BUF(OFF_DBR))
        a.mov_rr(RCX, RAX)
        a.rep_movsb()
        a.mov_mr(RD('d_dbrn'), RAX)
        a.mov_mi32(RD('d_dbrp'), 0)
        a.label('nd_recv')
        a.mov_rm(RDX, RD('d_dbrn'))
        a.mov_ri32(R8, DBR_SIZE)
        a.alu_rr(SUB, R8, RDX)
        a.lea(RAX, BUF(OFF_DBR))
        a.alu_rr(ADD, RDX, RAX)
        self.api('recv', V('sDb'), R(RDX), R(R8), I(0))
        a.test_rr(RAX, RAX, 0)
        a.jcc('le', 'nd_fail')
        a.mov_rr(RAX, RAX, 0)
        a.alu_mr(ADD, RD('d_dbrn'), RAX)
        a.alu_mr(ADD, RD('d_dbgot'), RAX)
        a.jmp('nd_lp')
        a.label('nd_ok')
        self.retv(0)
        a.label('nd_fail')
        self.retv(1)

        # ---- db_read_msg: 1 つの message を buffer に入れ、d_mtype・d_mptr・d_mlen (payload の長さ) を決める。eax = 0 / 1 (io) / 3 (規約に合わない) ----
        self.fn('db_read_msg')
        a.mov_ri32(RCX, 5)
        a.call('db_need')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'rm_io')
        a.lea(RSI, BUF(OFF_DBR))
        a.alu_rm(ADD, RSI, RD('d_dbrp'))
        a.mov_rm(RAX, M(RSI, 1), 0)
        a.bswap(RAX, 0)                                      # eax = message の長さ (自分の 4 byte を含む)
        a.alu_ri(CMP, RAX, 4, 0)
        a.jcc('b', 'rm_proto')
        if 'dblen' not in self.rtmut:
            a.alu_ri(CMP, RAX, DBR_SIZE - 8, 0)
            a.jcc('a', 'rm_proto')
        a.lea(RCX, M(RAX, 1))
        a.mov_mr(RD('d_cur2'), RAX)
        a.call('db_need')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'rm_io')
        a.lea(RSI, BUF(OFF_DBR))
        a.alu_rm(ADD, RSI, RD('d_dbrp'))
        a.movzx_rm8(RAX, M(RSI, 0))
        a.mov_mr(RD('d_mtype'), RAX)
        a.lea(RAX, M(RSI, 5))
        a.mov_mr(RD('d_mptr'), RAX)
        a.mov_rm(RAX, RD('d_cur2'))
        a.lea(RCX, M(RAX, 1))
        a.alu_mr(ADD, RD('d_dbrp'), RCX)
        a.alu_ri(SUB, RAX, 4)
        a.mov_mr(RD('d_mlen'), RAX)
        self.retv(0)
        a.label('rm_io')
        self.retv(1)
        a.label('rm_proto')
        self.retv(3)

        # ---- db_result: 1 組の応答 (単純な問い合わせ = CommandComplete・ReadyForQuery / 式 = ParseComplete・BindComplete・DataRow・CommandComplete・ReadyForQuery) を読む。
        #      行は d_xrows 個だけ受ける。DataRow の列 (1〜16) を d_rowdst から順に写し、(番地・長さ) を d_colstab の表に書く。
        #      eax = 0 ok・1 = 何も受け取れずに切れた・2 = 途中で切れた・3 = 規約に合わない ----
        self.fn('db_result')
        a.mov_mi32(RD('d_nrows'), 0)
        a.mov_mi32(RD('d_dberr'), 0)
        a.mov_mi32(RD('d_ncols_cur'), 0)
        a.label('dr_lp')
        a.call('db_read_msg')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'dr_bad')
        a.mov_rm(RAX, RD('d_mtype'))
        a.alu_ri(CMP, RAX, 0x44, 0)                          # 'D' DataRow
        a.jcc('e', 'dr_row')
        a.alu_ri(CMP, RAX, 0x43, 0)                          # 'C' CommandComplete
        a.jcc('e', 'dr_lp')
        a.alu_ri(CMP, RAX, 0x45, 0)                          # 'E' ErrorResponse
        a.jcc('ne', 'dr_n1')
        a.mov_mi32(RD('d_dberr'), 1)
        a.jmp('dr_lp')
        a.label('dr_n1')
        a.alu_ri(CMP, RAX, 0x4E, 0)                          # 'N' NoticeResponse
        a.jcc('e', 'dr_lp')
        a.alu_ri(CMP, RAX, 0x53, 0)                          # 'S' ParameterStatus
        a.jcc('e', 'dr_lp')
        a.alu_ri(CMP, RAX, 0x5A, 0)                          # 'Z' ReadyForQuery
        a.jcc('e', 'dr_z')
        a.alu_ri(CMP, RAX, 0x31, 0)                          # '1' ParseComplete
        a.jcc('e', 'dr_c0')
        a.alu_ri(CMP, RAX, 0x32, 0)                          # '2' BindComplete
        a.jcc('ne', 'dr_proto')
        a.label('dr_c0')
        a.alu_ri(CMP, RD('d_mlen'), 0, 1)
        a.jcc('ne', 'dr_proto')
        a.jmp('dr_lp')
        a.label('dr_row')
        a.mov_rm(RSI, RD('d_mptr'))
        a.mov_rm(RCX, RD('d_mlen'))
        a.alu_ri(CMP, RCX, 2)
        a.jcc('b', 'dr_proto')
        a.mov_rm(RAX, RD('d_nrows'))
        a.alu_rm(CMP, RAX, RD('d_xrows'))
        a.jcc('ae', 'dr_proto')                              # 期待より多い行 (1 つ目の検査)
        a.alu_ri(ADD, RD('d_nrows'), 1, 1)
        a.movzx_rm8(RAX, M(RSI, 0))
        a.shift_ri(SHL, RAX, 8, 0)
        a.movzx_rm8(RDX, M(RSI, 1))
        a.alu_rr(OR, RAX, RDX, 0)
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'dr_proto')
        a.alu_ri(CMP, RAX, 16, 0)
        a.jcc('a', 'dr_proto')
        a.mov_mr(RD('d_ncols_cur'), RAX)
        a.mov_rr(R10, RAX)                                   # 列の数
        a.lea(R8, M(RSI, 2))                                 # 読む位置
        a.lea(R9, M(RSI, 0, RCX, 1))                         # message の終わり
        a.mov_rm(RDI, RD('d_rowdst'))
        a.mov_rm(R11, RD('d_colstab'))
        a.alu_rr(XOR, RDX, RDX, 0)                           # 列の番号
        a.label('dc_lp')
        a.alu_rr(CMP, RDX, R10, 0)
        a.jcc('ae', 'dc_done')
        a.lea(RAX, M(R8, 4))
        a.alu_rr(CMP, RAX, R9)
        a.jcc('a', 'dr_proto')
        a.mov_rm(RAX, M(R8, 0), 0)
        a.bswap(RAX, 0)
        a.alu_ri(ADD, R8, 4)
        a.mov_rr(RSI, RDX, 0)
        a.shift_ri(SHL, RSI, 4, 1)
        a.alu_rr(ADD, RSI, R11)                              # rsi = 表の行
        a.alu_ri(CMP, RAX, -1, 0)
        a.jcc('ne', 'dc_val')
        a.mov_mi32(M(RSI, 0), 0, 1)
        a.mov_mi32(M(RSI, 8), 0xFFFFFFFF, 0)
        a.mov_mi32(M(RSI, 12), 0, 0)
        a.jmp('dc_nx')
        a.label('dc_val')
        a.alu_ri(CMP, RAX, ANS_MAX, 0)
        a.jcc('a', 'dr_proto')
        if 'dbrowlen' not in self.rtmut:
            a.lea(RCX, M(R8, 0, RAX, 1))
            a.alu_rr(CMP, RCX, R9)                           # 列の長さが message の残りに収まる事
            a.jcc('a', 'dr_proto')
        a.lea(RCX, M(RDI, 0, RAX, 1))
        a.alu_rm(CMP, RCX, RD('d_rowend'))
        a.jcc('a', 'dr_proto')
        a.mov_mr(M(RSI, 0), RDI)
        a.mov_mr(M(RSI, 8), RAX)
        a.mov_rr(RCX, RAX, 0)
        a.mov_rr(RSI, R8)
        a.rep_movsb()
        a.mov_rr(R8, RSI)
        a.label('dc_nx')
        a.inc_r(RDX, 0)
        a.jmp('dc_lp')
        a.label('dc_done')
        a.alu_rr(CMP, R8, R9)
        a.jcc('ne', 'dr_proto')                              # DataRow の後ろに余りが在る
        a.jmp('dr_lp')
        a.label('dr_z')
        a.alu_ri(CMP, RD('d_mlen'), 1, 1)
        a.jcc('ne', 'dr_proto')
        if 'dbstale' not in self.rtmut:
            a.mov_rm(RAX, RD('d_si'))
            a.alu_ri(ADD, RAX, 1)
            a.alu_rm(CMP, RAX, RD('d_nsets'))
            a.jcc('ne', 'dr_zskip')                          # 最後の組でだけ見る (途中の組の後ろには、次の組の応答が来ていてよい)
            a.mov_rm(RAX, RD('d_dbrp'))
            a.alu_rm(CMP, RAX, RD('d_dbrn'))                 # ReadyForQuery の後ろに何か残っていたら規約違反 (次の応答に混ざる)
            a.jcc('ne', 'dr_proto')
            a.label('dr_zskip')
        a.alu_ri(CMP, RD('d_dberr'), 0, 1)
        a.jcc('ne', 'dr_zok')
        if 'dbrows' not in self.rtmut:
            a.mov_rm(RAX, RD('d_nrows'))
            a.alu_rm(CMP, RAX, RD('d_xrows'))                # 成功なのに行の数が期待と違う (2 つ目の検査: ReadyForQuery の時に数える)
            a.jcc('ne', 'dr_proto')
        a.label('dr_zok')
        self.retv(0)
        a.label('dr_bad')
        a.alu_ri(CMP, RAX, 3, 0)
        a.jcc('e', 'dr_proto')
        a.alu_ri(CMP, RD('d_dbgot'), 0, 1)
        a.jcc('ne', 'dr_io2')
        self.retv(1)
        a.label('dr_io2')
        self.retv(2)
        a.label('dr_proto')
        self.retv(3)

        # ---- db_build: Parse + Bind + Execute + Sync を DBW に組む。eax = 0 / 9 (大きすぎる) ----
        self.fn('db_build')
        a.mov_rm(RDI, RD('d_dbwp'))
        self.copy_str('PG_PARSE', self.parse_len)
        a.mov_mr(RD('d_bind0'), RDI)
        a.mov_mi8(M(RDI, 0), 0x42)                           # 'B'
        a.mov_mi32(M(RDI, 1), 0, 0)                          # 長さ (後で入れる)
        a.mov_mi32(M(RDI, 5), 0, 0)                          # portal "" ・ 文 "" ・ 書式の数 0
        a.mov_ri32(RDX, 0x0400 if c.get('devdb_routes') else 0x0300)
        a.mov_mr16(M(RDI, 9), RDX)                           # number of parameters (big endian)
        a.alu_ri(ADD, RDI, 11)
        # 引数 1 = 券 (本文でなく、実行器が持っている header の値)
        a.alu_rr(XOR, RCX, RCX, 0)
        a.alu_ri(CMP, RD('d_hastk'), 0, 1)
        a.jcc('e', 'bd_tk0')
        a.mov_rm(RCX, RD('d_tkl'), 0)
        a.label('bd_tk0')
        a.mov_rr(RAX, RCX, 0)
        a.bswap(RAX, 0)
        a.mov_mr(M(RDI, 0), RAX, 0)
        a.alu_ri(ADD, RDI, 4)
        a.mov_rm(RSI, RD('d_tkp'))
        a.rep_movsb()
        # 引数 2 = 式の番号 (10 進の text)
        a.mov_mr(RD('d_ppos'), RDI)
        a.alu_ri(ADD, RDI, 4)
        a.mov_rm(RAX, RD('d_stmt'), 0)
        a.call('utoa')
        a.mov_rm(RDX, RD('d_ppos'))
        a.mov_rr(RAX, RDI)
        a.alu_rr(SUB, RAX, RDX)
        a.alu_ri(SUB, RAX, 4)
        a.bswap(RAX, 0)
        a.mov_mr(M(RDX, 0), RAX, 0)
        # 引数 3 = JSON の配列 (口の引数を、文字列として組む)
        a.mov_mr(RD('d_ppos'), RDI)
        a.alu_ri(ADD, RDI, 4)
        a.mov_mi8(M(RDI, 0), 0x5B)
        a.alu_ri(ADD, RDI, 1)
        a.mov_rm(R8, RD('d_argv'))
        a.mov_rm(R9, RD('d_nargs'))
        a.alu_rr(XOR, R10, R10, 0)
        a.lea(R11, BUF(OFF_REG))
        a.label('js_arg')
        a.alu_rr(CMP, R10, R9)
        a.jcc('ae', 'js_end')
        a.test_rr(R10, R10)
        a.jcc('e', 'js_first')
        a.mov_mi8(M(RDI, 0), 0x2C)
        a.alu_ri(ADD, RDI, 1)
        a.label('js_first')
        a.mov_mi8(M(RDI, 0), 0x22)
        a.alu_ri(ADD, RDI, 1)
        a.mov_rm(RAX, M(R8, 0, R10, 8), 0)
        a.mov_rm(RCX, M(R8, 4, R10, 8), 0)
        a.lea(RDX, M(RCX, 0, RCX, 2))
        a.alu_rr(ADD, RDX, RDX)
        a.alu_ri(ADD, RDX, 64)                               # 最悪の長さ (全部 \u00XX = 6 倍) + 余り
        a.lea(RBX, BUF(OFF_DBW + DBW_SIZE))
        a.alu_rr(SUB, RBX, RDI)
        a.alu_rr(CMP, RDX, RBX)
        a.jcc('a', 'bd_big')
        a.lea(RSI, M(R11, 0, RAX, 1))
        a.label('js_byte')
        a.test_rr(RCX, RCX, 0)
        a.jcc('e', 'js_close')
        a.movzx_rm8(RAX, M(RSI, 0))
        a.alu_ri(ADD, RSI, 1)
        a.alu_ri(SUB, RCX, 1, 0)
        if 'jsonesc' not in self.rtmut:
            a.alu_ri(CMP, RAX, 0x22, 0)
            a.jcc('e', 'js_q')
            a.alu_ri(CMP, RAX, 0x5C, 0)
            a.jcc('e', 'js_b')
            a.alu_ri(CMP, RAX, 0x20, 0)
            a.jcc('b', 'js_u')
        a.mov_mr8x(M(RDI, 0), RAX)
        a.alu_ri(ADD, RDI, 1)
        a.jmp('js_byte')
        a.label('js_q')
        a.mov_ri32(RDX, 0x225C)
        a.mov_mr16(M(RDI, 0), RDX)
        a.alu_ri(ADD, RDI, 2)
        a.jmp('js_byte')
        a.label('js_b')
        a.mov_ri32(RDX, 0x5C5C)
        a.mov_mr16(M(RDI, 0), RDX)
        a.alu_ri(ADD, RDI, 2)
        a.jmp('js_byte')
        a.label('js_u')
        a.mov_mi32(M(RDI, 0), 0x3030755C, 0)
        a.lea(RDX, RD('HEXD'))
        a.mov_rr(RBX, RAX, 0)
        a.shift_ri(SHR, RBX, 4, 0)
        a.movzx_rm8(RBX, M(RDX, 0, RBX, 1))
        a.mov_mr8x(M(RDI, 4), RBX)
        a.alu_ri(AND, RAX, 15, 0)
        a.movzx_rm8(RAX, M(RDX, 0, RAX, 1))
        a.mov_mr8x(M(RDI, 5), RAX)
        a.alu_ri(ADD, RDI, 6)
        a.jmp('js_byte')
        a.label('js_close')
        a.mov_mi8(M(RDI, 0), 0x22)
        a.alu_ri(ADD, RDI, 1)
        a.alu_ri(ADD, R10, 1)
        a.jmp('js_arg')
        a.label('js_end')
        a.mov_mi8(M(RDI, 0), 0x5D)
        a.alu_ri(ADD, RDI, 1)
        a.mov_rm(RDX, RD('d_ppos'))
        a.mov_rr(RAX, RDI)
        a.alu_rr(SUB, RAX, RDX)
        a.alu_ri(SUB, RAX, 4)
        a.bswap(RAX, 0)
        a.mov_mr(M(RDX, 0), RAX, 0)
        if c.get('devdb_routes'):
            # Local fixture lookup also needs the mouth ID from the sealed route.
            # The real database continues to receive exactly three parameters.
            a.mov_mr(RD('d_ppos'), RDI)
            a.alu_ri(ADD, RDI, 4)
            a.mov_rm(RAX, RD('d_route'))
            a.mov_rm(RAX, M(RAX, 20), 0)
            a.call('utoa')
            a.mov_rm(RDX, RD('d_ppos'))
            a.mov_rr(RAX, RDI)
            a.alu_rr(SUB, RAX, RDX)
            a.alu_ri(SUB, RAX, 4)
            a.bswap(RAX, 0)
            a.mov_mr(M(RDX, 0), RAX, 0)
        # 結果の書式の数 0 (= text)
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_mr16(M(RDI, 0), RAX)
        a.alu_ri(ADD, RDI, 2)
        # Bind の長さ
        a.mov_rm(RDX, RD('d_bind0'))
        a.mov_rr(RAX, RDI)
        a.alu_rr(SUB, RAX, RDX)
        a.alu_ri(SUB, RAX, 1)
        a.bswap(RAX, 0)
        a.mov_mr(M(RDX, 1), RAX, 0)
        self.copy_str('PG_EXECSYNC', self.execsync_len)
        a.mov_mr(RD('d_dbwp'), RDI)
        self.retv(0)
        a.label('bd_big')
        self.retv(9)


RT_MUTS = {
    'hdrcap': '(HTTP) header の大きさの上限の検査を外す',
    'bodycap': '(HTTP) 本文の大きさ (content-length) の上限の検査を外す',
    'stale': '(HTTP) 次の要求へ進む時に、今の要求の分を捨てて残りを前へ寄せる処理を外す (続けて詰め込まれた要求の読み違い)',
    'prefix': '(経路) 経路の照合を前方一致 (経路の表の方が短ければ通す) にする',
    'method': '(経路) method の照合を外す',
    'tkhdr': '(HTTP→口) 券を x-bled-ticket でなく x-bled-idem の header から取る',
    'bodylen': '(HTTP→口) 本文の長さを 1 つ多く渡す',
    'resplen': '(応答) Content-Length を 1 つ少なく書く',
    'dblen': '(DB) PostgreSQL の message の長さの上限の検査を外す',
    'dbrowlen': '(DB) DataRow の列の長さと message の長さの一致の検査を外す',
    'dbrows': '(DB) 行の数 (1 つだけ) の検査を 2 か所とも外す (2 行目を受け付け・0 行を受け付ける)',
    'dbrows_one': '(DB) 行の数の検査の 1 か所目だけを外す (2 か所目が同じ事を見るので、動きは変わらない = 等価な版)',
    'dbstale': '(DB) ReadyForQuery の後ろに残った byte の検査を外す (前の応答の残りが次に混ざる)',
    'nodeadline': '(HTTP) 要求がそろうまでの全体の期限を数えない (受信 1 回ごとの時間切れだけ・小出しで止められない)',
    'sockstale': '(働き手の受け渡し) 新しい接続を受けた時に、前の接続の読み残し (rbn) を捨てない',
    'uricap': '(HTTP) URI の長さの上限を外す',
    'hdrcount': '(HTTP) header の数の上限を外す',
    'clmulti': '(HTTP) Content-Length が 2 つある事を断らない',
    'ctlchar': '(HTTP) header の値の制御文字を断らない',
    'tecl': '(HTTP) Content-Length と Transfer-Encoding の両方を断らない',
    'status': '(応答) 口が返した 1xx の状態をそのまま返す',
    'dbreconn': '(DB) 要求ごとに DB の接続を閉じる (接続を持ち続けない = 要求ごとに繋ぎ直す)',
    'jsonesc': '(DB) 引数を JSON にする時の引用符・バックスラッシュ・制御文字の escape を外す',
}
RT_MUTS.update(EV_MUTS)
RT_MUTS.pop('sockstale', None)
RT_MUTS_ALL = dict(RT_MUTS)


def make_rt(target='windows'):
    """実行 file の対象で RT の組み合わせを選ぶ。'windows' = RT (WinOS・PE32+)。'linux' = LxEv・LxSandbox・LxOS を前に混ぜる (system call・ELF64)。"""
    from bled.runtime import osplat
    if target not in ('windows', 'linux'):
        raise ValueError('unknown target %r (windows or linux)' % (target,))
    mix = osplat.Plat(target).rt_mixins
    if not mix:
        return RT
    return type('LxRT', mix + (RT,), {})


def build_exe(path, mut=(), debug=False, prof=False, target='windows', **kw):
    n = make_rt(target)(mut=mut, debug=debug, prof=prof, **kw)
    img = n.build()
    exe, info = img.build()
    info['data_labels'] = dict(n.d.labels)
    m = n.marks
    def seg(a_, b_):
        return m[b_][0] - m[a_][0], m[b_][1] - m[a_][1]
    info['seg'] = {'verify': seg('verify_start', 'verify_end'), 'interp': seg('interp_start', 'interp_end'), 'sha': seg('sha_start', 'sha_end'),
                   'vm_rest': seg('rest_start', 'rest_end'), 'http': seg('http_start', 'route_start'), 'route': seg('route_start', 'resp_start'),
                   'resp': seg('resp_start', 'db_start'), 'db': seg('db_start', 'db_end'), 'entry_utoa': (m['sha_start'][0], m['sha_start'][1]),
                   'ev_loop': seg('http_start', 'ev_loop_end'), 'ev_proc': seg('ev_loop_end', 'ev_proc_end'), 'ev_read': seg('ev_proc_end', 'ev_read_end'),
                   'parse': seg('ev_read_end', 'route_start'), 'dispatch': seg('route_start', 'ev_disp_end'), 'run_mouth': seg('ev_disp_end', 'resp_start'),
                   'response': seg('resp_start', 'ev_resp_end'), 'stream': seg('ev_resp_end', 'db_start')}
    with open(path, 'wb') as f:
        f.write(exe)
    if target == 'linux':
        _os.chmod(path, 0o755)                      # ELF は実行の権限が要る (Windows の .exe は要らない)
    return info


if __name__ == '__main__':
    import os
    # 使い方: python -m bled.runtime.rtnet <exe の path> [--trust <信頼の根の dir>]   (環境変数 BLED_MANIFEST = 封の在る束の manifest。封の無い manifest は断る)
    args = sys.argv[1:]
    from bled.runtime import osplat
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bin', osplat.P.exe('bled_rt'))
    trust = 'trust'
    pos = []
    i = 0
    while i < len(args):
        if args[i] == '--trust' and i + 1 < len(args):
            trust = args[i + 1]
            i += 2
        elif args[i].startswith('-'):
            print('unknown option %s (only --trust <dir> exists: this tool builds executables for sealed bundles only)' % args[i], file=sys.stderr)
            sys.exit(2)
        else:
            pos.append(args[i])
            i += 1
    if pos:
        out = pos[0]
    info = build_exe(out, trust_dir=trust)
    print({k: v for k, v in info.items() if k in ('seg',)}, 'exe bytes:', os.path.getsize(out))
