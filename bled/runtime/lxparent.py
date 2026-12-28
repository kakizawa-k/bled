# Build the Linux supervisor directly as an ELF binary.
# 仕事: 127.0.0.1:<port> の待ち受けを開く → 働き手 (bin/bled_rt の ELF) を N 本 fork + execve で起こし、待ち受けの socket を fd 0 (標準入力) として継がせる
#       → wait4 で見張り、落ちた働き手を起こし直す。起こした / 終わった働き手の pid は、標準出力に 1 行ずつ書く
#       (S<番号> <pid> = 起こした・X<番号> <pid> <終了コード> = 終わった (signal で死んだ時は 128 + signal の番号)・F<番号> = 起こせない)。
# 親が落ちても、働き手は動き続けて接続を受ける (既定)。die_with_parent=True の版は、働き手が prctl(PR_SET_PDEATHSIG, SIGKILL) で親と道連れになる。
# 働き手には、起こす前 (子の中) で資源の上限 (memory = RLIMIT_AS・file の数・process の数) を付ける (prlimit64)。管理者の権限は使わない。
# compiler・assembler・linker は通らない。x64.py の自作の符号化の表だけを使う。
import os
import struct
import sys

from bled.runtime.x64x import *
from bled.runtime.lxos import LxOS, SYS, RD
from bled.runtime.rt import Data
from bled.runtime.elf import ElfImage as Image

PARENT_MUTS = {
    'norestart': '(親) 落ちた働き手を起こし直さない',
    'noinherit': '(親) 待ち受けの socket を働き手に継がせない (fd 0 に渡さない)',
    'nolimit': '(親) 働き手に資源の上限 (RLIMIT) を付けない',
    'killpar': '(親) 親が落ちたら働き手も道連れにする (PR_SET_PDEATHSIG)',
    'wrongslot': '(親) 起こし直した働き手を、落ちた番号と別の番号に記録する',
    'noreap': '(親) wait4 で拾った pid の突き合わせをしない (どの番号が落ちたか見ない・最初の番号をいつも起こし直す)',
    'noexec': '(親) 子で execve に失敗した時に、親のまま動き続ける (exit しない・親が 2 つになる)',
}


def I(v):
    return ('i', v)


def V(n, off=0):
    return ('v', n, off)


def A(n, off=0):
    return ('a', n, off)


def R(r):
    return ('r', r)


class Parent(LxOS):
    def __init__(self, exe_path, workers=8, port=8391, mem_mb=256, mut=(), restart_ms=50, backlog=1024, nofile=1024, nproc=0, die_with_parent=False, **kw):
        self.exe = exe_path                         # WSL の中の path (文字列)
        self.n = workers
        self.port = port
        self.mem = mem_mb << 20
        self.mut = set(mut)
        self.rtmut = self.mut
        for m in self.mut:
            assert m in PARENT_MUTS, m
        self.restart_ms = restart_ms
        self.backlog = backlog
        self.nofile = nofile
        self.nproc = nproc
        self.pdeath = die_with_parent or ('killpar' in self.mut)
        self.a = Asm()
        self.d = Data()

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
            a.mov_rm(reg, RIP(arg[1], arg[2]))
        elif k == 'a':
            a.lea(reg, RIP(arg[1], arg[2]))
        elif k == 'r':
            if arg[1] != reg:
                a.mov_rr(reg, arg[1])
        else:
            raise ValueError(arg)

    def data(self):
        d = self.d
        for n in ('sListen', 'OPTV', 'tmp', 'code', 'wstatus', 'rlcur', 'rlmax'):
            d.add(n, bytes(8))
        d.add('SA', struct.pack('<HH4s8s', 2, ((self.port & 255) << 8) | (self.port >> 8), bytes([127, 0, 0, 1]), bytes(8)))
        d.add('PIDS', bytes(8 * 64))
        d.add('LOGBUF', bytes(128))
        d.add('NUMBUF', bytes(32))
        d.add('EXEPATH', self.exe.encode() + b'\0')
        d.add('ARGV', bytes(24))
        d.add('ENVP', bytes(8))
        d.add('RLIM', bytes(16))
        d.add('NWORK', struct.pack('<Q', self.n), 8)
        d.add('EXEP', bytes(8), 8)
        self.lx_data()

    def build(self):
        a = self.a
        self.data()
        n = self.n
        a.label('entry')
        a.mov_rm(R14, M(RSP, 0))                                             # argc
        a.lea(R15, M(RSP, 8))                                                # argv
        a.alu_ri(SUB, RSP, 0x68)
        a.lea(RAX, RIP('EXEPATH'))
        a.mov_mr(RIP('EXEP'), RAX)
        a.alu_ri(CMP, R14, 2)
        a.jcc('b', 'pa_done')
        a.mov_rm(RSI, M(R15, 8))                                             # argv[1] = port
        a.call('atoi')
        a.mov_rr(RDX, RAX)
        a.shift_ri(SHR, RDX, 8, 0)
        a.mov_mr8x(RIP('SA', 2), RDX)
        a.mov_mr8x(RIP('SA', 3), RAX)
        a.alu_ri(CMP, R14, 3)
        a.jcc('b', 'pa_done')
        a.mov_rm(RSI, M(R15, 16))                                            # argv[2] = 働き手の数 (1..64)
        a.call('atoi')
        a.alu_ri(CMP, RAX, 64, 0)
        a.jcc('be', 'pa_w1')
        a.mov_ri32(RAX, 64)
        a.label('pa_w1')
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'pa_w2')
        a.mov_ri32(RAX, 1)
        a.label('pa_w2')
        a.mov_mr(RIP('NWORK'), RAX)
        a.alu_ri(CMP, R14, 4)
        a.jcc('b', 'pa_done')
        a.mov_rm(RAX, M(R15, 24))                                            # argv[3] = 働き手の path
        a.mov_mr(RIP('EXEP'), RAX)
        a.label('pa_done')
        a.lea(RAX, RIP('p_term'))                                            # SIGTERM の handler
        a.mov_mr(RIP('SIGACT'), RAX)
        a.mov_mi32(RIP('SIGACT', 8), 0x04000000)                             # SA_RESTORER
        a.lea(RAX, RIP('lx_sigret'))
        a.mov_mr(RIP('SIGACT', 16), RAX)
        self.sysc('rt_sigaction', I(15), A('SIGACT'), I(0), I(8), err=False)
        self.sysc('socket', I(2), I(1), I(0))
        a.alu_ri(CMP, RAX, -1)
        a.jcc('e', 'die21')
        a.mov_mr(RIP('sListen'), RAX)
        a.mov_mi32(RIP('OPTV'), 1, 0)
        self.sysc('setsockopt', V('sListen'), I(1), I(2), A('OPTV'), I(4))          # SOL_SOCKET・SO_REUSEADDR (再起動の時に、閉じた直後の port を取り直せる)
        self.sysc('bind', V('sListen'), A('SA'), I(16))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'die22')
        self.sysc('listen', V('sListen'), I(self.backlog))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'die23')
        a.alu_rr(XOR, R12, R12, 0)
        a.label('p_first')
        a.mov_rr(RCX, R12)
        a.call('spawn')
        a.alu_ri(ADD, R12, 1)
        a.alu_rm(CMP, R12, RIP('NWORK'))
        a.jcc('b', 'p_first')
        a.label('p_loop')
        self.sysc('wait4', I(-1), A('wstatus'), I(0), I(0), err=True, retry=True)       # 子 (働き手) が終わるまで待つ
        a.alu_ri(CMP, RAX, -1)
        a.jcc('ne', 'p_got')
        self.api('Sleep', I(200))                                            # (子が居ない・割り込み) 少し待ってまた待つ
        a.jmp('p_loop')
        a.label('p_got')
        a.mov_rr(R13, RAX)                                                   # r13 = 終わった pid
        a.alu_rr(XOR, R12, R12, 0)
        a.lea(RDX, RIP('PIDS'))
        a.label('p_find')
        if 'noreap' in self.mut:
            a.jmp('p_found')                                                 # 誤り: 突き合わせない (いつも 0 番)
        a.alu_rm(CMP, R13, M(RDX, 0, R12, 8))
        a.jcc('e', 'p_found')
        a.alu_ri(ADD, R12, 1)
        a.alu_rm(CMP, R12, RIP('NWORK'))
        a.jcc('b', 'p_find')
        a.jmp('p_loop')                                                      # 知らない pid (孫など): 無視する
        a.label('p_found')
        # 終了の印 → 終了コード: 正常に終わった = (status >> 8) & 255・signal で死んだ = 128 + signal
        a.mov_rm(RAX, RIP('wstatus'), 0)
        a.mov_rr(RCX, RAX, 0)
        a.alu_ri(AND, RCX, 0x7F, 0)
        a.jcc('e', 'p_exited')
        a.lea(RAX, M(RCX, 128))
        a.jmp('p_code')
        a.label('p_exited')
        a.shift_ri(SHR, RAX, 8, 0)
        a.alu_ri(AND, RAX, 255, 0)
        a.label('p_code')
        a.mov_mr(RIP('code'), RAX, 0)
        a.mov_rr(RCX, R12)
        a.mov_ri32(RDX, ord('X'))
        a.call('logw')
        a.lea(RDX, RIP('PIDS'))
        a.mov_mi32(M(RDX, 0, R12, 8), 0, 1)
        self.api('Sleep', I(self.restart_ms))
        if 'norestart' not in self.mut:
            a.mov_rr(RCX, R12)
            if 'wrongslot' in self.mut:
                a.alu_ri(ADD, RCX, 1)
                a.alu_ri(CMP, RCX, n)
                a.jcc('b', 'p_ws_ok')
                a.alu_rr(XOR, RCX, RCX, 0)
                a.label('p_ws_ok')
            a.call('spawn')
        a.jmp('p_loop')
        for code in (21, 22, 23):
            a.label('die%d' % code)
            a.mov_ri32(RCX, code)
            a.jmp('die')
        a.label('die')
        a.mov_rr(RDI, RCX, 0)
        a.mov_ri32(RAX, SYS['exit_group'])
        a.syscall()

        # ---- spawn: ecx = 番号。働き手を fork + execve で起こして、PIDS に入れ、行を書く。失敗したら F の行 ----
        a.label('spawn')
        a.alu_ri(SUB, RSP, 0x68)
        a.mov_rr(R12, RCX)
        a.mov_ri32(RAX, SYS['fork'])
        a.syscall()
        a.test_rr(RAX, RAX)
        a.jcc('s', 'sp_fail')
        a.jcc('ne', 'sp_parent')
        # ---- 子 (働き手になる) ----
        if 'noinherit' not in self.mut:
            self.sysc('dup2', V('sListen'), I(0), err=False)                 # 待ち受けの socket を fd 0 に
        a.mov_rm(RAX, RIP('sListen'))
        self.sysc('close', R(RAX), err=False)                                # 子の中の写し (fd 3 など) は閉じる
        if self.pdeath:
            self.sysc('prctl', I(1), I(9), I(0), I(0), I(0), err=False)      # PR_SET_PDEATHSIG = SIGKILL
        if 'nolimit' not in self.mut:
            for res, cur in ((9, self.mem), (7, self.nofile), (6, self.nproc), (4, 0)):     # RLIMIT_AS・NOFILE・NPROC・CORE
                a.mov_ri64(RAX, cur)
                a.mov_mr(RIP('RLIM'), RAX)
                a.mov_mr(RIP('RLIM', 8), RAX)
                self.sysc('prlimit64', I(0), I(res), A('RLIM'), I(0), err=False)
        a.mov_rm(RAX, RIP('EXEP'))
        a.mov_mr(RIP('ARGV'), RAX)
        self.sysc('execve', V('EXEP'), A('ARGV'), A('ENVP'), err=False)
        if 'noexec' in self.mut:
            a.jmp('sp_fail_child')                                           # 誤り: 子が親のまま続ける (exit しない)
        a.mov_ri32(RDI, 127)
        a.mov_ri32(RAX, SYS['exit_group'])
        a.syscall()
        a.label('sp_fail_child')
        a.alu_ri(ADD, RSP, 0x68)
        a.ret()
        # ---- 親 ----
        a.label('sp_parent')
        a.lea(RDX, RIP('PIDS'))
        a.mov_mr(M(RDX, 0, R12, 8), RAX)
        a.mov_rr(RCX, R12)
        a.mov_ri32(RDX, ord('S'))
        a.call('logw')
        a.alu_ri(ADD, RSP, 0x68)
        a.ret()
        a.label('sp_fail')
        a.mov_rr(RCX, R12)
        a.mov_ri32(RDX, ord('F'))
        a.call('logw')
        a.alu_ri(ADD, RSP, 0x68)
        a.ret()

        # ---- atoi: rsi = 文字列 → rax = 10 進の値 (数字でない所で止まる)。rcx rdx rsi を壊す ----
        a.label('atoi')
        a.alu_rr(XOR, RAX, RAX, 0)
        a.label('at_lp')
        a.movzx_rm8(RCX, M(RSI, 0))
        a.alu_ri(SUB, RCX, 48, 0)
        a.alu_ri(CMP, RCX, 9, 0)
        a.jcc('a', 'at_done')
        a.mov_ri32(RDX, 10)
        a.imul_rr(RAX, RDX, 0)
        a.alu_rr(ADD, RAX, RCX, 0)
        a.alu_ri(ADD, RSI, 1)
        a.jmp('at_lp')
        a.label('at_done')
        a.ret()

        # ---- p_term: SIGTERM の handler。生きている働き手 (PIDS[i] != 0) に SIGTERM を送って、終了コード 0 で終わる ----
        a.label('p_term')
        a.alu_rr(XOR, R12, R12, 0)
        a.label('pt_lp')
        a.alu_rm(CMP, R12, RIP('NWORK'))
        a.jcc('ae', 'pt_done')
        a.lea(RDX, RIP('PIDS'))
        a.mov_rm(RDI, M(RDX, 0, R12, 8))
        a.test_rr(RDI, RDI)
        a.jcc('e', 'pt_next')
        a.mov_ri32(RSI, 15)
        a.mov_ri32(RAX, SYS['kill'])
        a.syscall()
        a.label('pt_next')
        a.alu_ri(ADD, R12, 1)
        a.jmp('pt_lp')
        a.label('pt_done')
        a.mov_ri32(RDI, 0)
        a.mov_ri32(RAX, SYS['exit_group'])
        a.syscall()

        # ---- logw: ecx = 番号・edx = 種別の文字。PIDS[番号] と、'X' の時は code を 1 行にして標準出力 (fd 1) へ ----
        a.label('logw')
        a.alu_ri(SUB, RSP, 0x48)
        a.mov_rr(R14, RCX)
        a.lea(RDI, RIP('LOGBUF'))
        a.mov_mr8x(M(RDI), RDX)
        a.mov_rr(RBX, RDX)
        a.alu_ri(ADD, RDI, 1)
        a.mov_rr(RAX, R14)
        a.call('utoa')
        a.mov_mi8(M(RDI), 0x20)
        a.alu_ri(ADD, RDI, 1)
        a.lea(RDX, RIP('PIDS'))
        a.mov_rm(RAX, M(RDX, 0, R14, 8))
        a.call('utoa')
        a.alu_ri(CMP, RBX, ord('X'))
        a.jcc('ne', 'lw_end')
        a.mov_mi8(M(RDI), 0x20)
        a.alu_ri(ADD, RDI, 1)
        a.mov_rm(RAX, RIP('code'), 0)
        a.call('utoa')
        a.label('lw_end')
        a.mov_mi8(M(RDI), 10)
        a.alu_ri(ADD, RDI, 1)
        a.lea(RAX, RIP('LOGBUF'))
        a.alu_rr(SUB, RDI, RAX)
        self.sysc('write', I(1), A('LOGBUF'), R(RDI), err=False)
        a.alu_ri(ADD, RSP, 0x48)
        a.ret()

        # utoa: rdi = 書き先, eax = 値 → rdi が進む (rcx rdx rsi r8 を壊す)
        a.label('utoa')
        a.lea(R8, RIP('NUMBUF', 24))
        a.mov_ri32(RCX, 10)
        a.label('ut_lp')
        a.alu_rr(XOR, RDX, RDX, 0)
        a.div_r(RCX)
        a.alu_ri(ADD, RDX, 48, 0)
        a.alu_ri(SUB, R8, 1)
        a.mov_mr8x(M(R8), RDX)
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'ut_lp')
        a.lea(RCX, RIP('NUMBUF', 24))
        a.alu_rr(SUB, RCX, R8)
        a.mov_rr(RSI, R8)
        a.rep_movsb()
        a.ret()
        self.lx_funcs()
        a.resolve_dd()
        old = Image.BUFSZ
        Image.BUFSZ = 0x1000
        try:
            img = Image(a, bytes(self.d.b), dict(self.d.labels))
            exe, info = img.build()
        finally:
            Image.BUFSZ = old
        return exe, info


def build_parent(path, exe_path, **kw):
    p = Parent(exe_path, **kw)
    exe, info = p.build()
    with open(path, 'wb') as f:
        f.write(exe)
    os.chmod(path, 0o755)                           # ELF は実行の権限が要る
    return info


if __name__ == '__main__':
    info = build_parent(sys.argv[1], sys.argv[2])
    print(info)
