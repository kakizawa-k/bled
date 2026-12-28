# Linux system calls behind the same interface as winos.WinOS.
# 芯 (HTTP の解析・DB の通信・検証器・実行器・口) は `self.api('recv', ...)` のような呼び出しの形のまま残し、この層が受ける。
#   Windows 版の「引数の置き方」(I V V4 A B R) はそのまま使う。system call の引数の register は rdi rsi rdx r10 r8 r9。
#   Windows の呼び出しの決まりでは rsi rdi は呼ばれても保たれる (芯がそれに頼っている) ので、この層が push / pop で保つ。syscall が壊すのは rax rcx r11 だけ。
#   誤りの返し方: Linux は rax = -errno。Winsock の形 (rax = -1 と WSAGetLastError) に直さず、芯の側で errno の番号 (EAGAIN = 11 など) を見る形に書き直した。
#   ここの `-1` + d_errno は、Windows 版の `SOCKET_ERROR` / `INVALID_SOCKET` と同じ形 (芯の `cmp rax, -1` がそのまま通る)。
from bled.runtime.x64x import *
from bled.runtime.elf import ElfImage


def RD(name, add=0):
    return RIP(name, add)

SYS = dict(read=0, write=1, close=3, poll=7, rt_sigaction=13, rt_sigprocmask=14, rt_sigreturn=15, ioctl=16, dup2=33, nanosleep=35, getpid=39,
           socket=41, connect=42, accept=43, sendto=44, recvfrom=45, shutdown=48, bind=49, listen=50, setsockopt=54, clone=56, fork=57,
           execve=59, exit=60, wait4=61, kill=62, uname=63, fcntl=72, getppid=110, setrlimit=160, prctl=157, clock_gettime=228,
           exit_group=231, accept4=288, prlimit64=302, seccomp=317, landlock_create_ruleset=444, landlock_add_rule=445, landlock_restrict_self=446,
           openat=257, mmap=9, munmap=11, getrandom=318)

EINTR, EAGAIN = 4, 11
MSG_NOSIGNAL = 0x4000
SYSREG = [RDI, RSI, RDX, R10, R8, R9]

# 誤りを返す呼び出し: Winsock の形 (-1 + 番号を d_errno へ)
ERRSET = {'recvfrom', 'sendto', 'socket', 'connect', 'accept4', 'close', 'shutdown', 'ioctl', 'setsockopt', 'poll'}
# EINTR (signal に割り込まれた) なら同じ呼び出しをやり直す
RETRY = {'recvfrom', 'sendto', 'accept4', 'poll'}


class LxOS:
    # ---- 引数を system call の register に置く (rsi rdi を保つ) ----
    def sysc(self, name, *args, err=None, retry=None, keep=True):
        a = self.a
        nr = SYS[name]
        err = (name in ERRSET) if err is None else err
        retry = (name in RETRY) if retry is None else retry
        if 'noeintr' in getattr(self, 'rtmut', ()):
            retry = False
        s0 = len(a.b)
        n = len(args)
        used = SYSREG[:n]
        sv = [r for r in (RDI, RSI) if r in used] if keep else []
        for r in sv:
            a.push(r)
        simple = all(x[0] != 'r' for x in args)
        if simple:
            for r, x in zip(used, args):
                self.load(r, x)
        else:
            for x in args:
                self.load(RAX, x)
                a.push(RAX)
            for r in reversed(used):
                a.pop(r)
        if retry:
            lab = a.new('retry')
            a.label(lab)
        a.mov_ri32(RAX, nr)
        a.syscall()
        if retry:
            a.alu_ri(CMP, RAX, -EINTR)
            a.jcc('e', lab)
        for r in reversed(sv):
            a.pop(r)
        if err:
            ok = a.new('sok')
            a.test_rr(RAX, RAX)
            a.jcc('ns', ok)
            a.call('lx_seterr')
            a.label(ok)
        if not hasattr(a, 'sysc_spans'):
            a.sysc_spans = []
        a.sysc_spans.append((s0, len(a.b)))

    # ---- Windows 版の `api(名前, 引数...)` の呼び口 ----
    def api(self, name, *args):
        a = self.a
        m = getattr(self, 'api_' + name, None)
        if m is None:
            raise NotImplementedError(name)
        return m(*args)

    def api_recv(self, s, buf, n, flags):
        self.sysc('recvfrom', s, buf, n, flags, ('i', 0), ('i', 0))

    def api_send(self, s, buf, n, flags):
        fl = flags if 'nosigpipe' in self.rtmut else ('i', MSG_NOSIGNAL)
        self.sysc('sendto', s, buf, n, fl, ('i', 0), ('i', 0))

    def api_closesocket(self, s):
        self.sysc('close', s)

    def api_shutdown(self, s, how):
        self.sysc('shutdown', s, how)

    def api_socket(self, af, ty, proto):
        self.sysc('socket', af, ty, proto)

    def api_connect(self, s, sa, ln):
        self.sysc('connect', s, sa, ln)

    def api_accept(self, s, sa, ln):
        self.sysc('accept4', s, sa, ln, ('i', 0))

    def api_ioctl(self, s, cmd, argp):
        self.sysc('ioctl', s, cmd, argp)

    def api_setsockopt(self, s, level, name, val, ln):
        self.sysc('setsockopt', s, level, name, val, ln)

    def api_poll(self, fds, n, ms):
        self.sysc('poll', fds, n, ms)

    def api_WSAGetLastError(self):
        self.a.mov_rm(RAX, RD('d_errno'), 0)

    def api_GetTickCount64(self):
        self.a.call('lx_tick')

    def api_Sleep(self, ms):
        self.load(RCX, ms)
        self.a.call('lx_sleep')

    def api_GetCurrentProcessId(self):
        self.sysc('getpid', err=False)

    def api_GetStdHandle(self, which):
        self.a.mov_ri32(RAX, 0 if which[1] == 0xFFFFFFF6 else 2)      # 標準入力 = 0 (待ち受けの socket)・標準エラー = 2

    def api_WriteFile(self, h, buf, n, nw, ov):
        self.sysc('write', h, buf, n, err=False)

    def api_ExitProcess(self, code):
        self.sysc('exit_group', code, err=False)

    def api_QueryPerformanceCounter(self, p):
        a = self.a
        self.load(R8, p)
        a.call('lx_qpc')

    def api_QueryPerformanceFrequency(self, p):
        self.a.mov_ri32(RAX, 1000000000)
        self.load(RDX, p)
        self.a.mov_mr(M(RDX, 0), RAX)

    def setopt_tv(self, name, ms, sock='sCli'):
        """SO_SNDTIMEO and SO_RCVTIMEO take a struct timeval in seconds and microseconds."""
        a = self.a
        sec, us = ms // 1000, (ms % 1000) * 1000
        if 'tvbug' in self.rtmut:
            sec, us = 0, ms                                   # 誤り: マイクロ秒の欄に ms を入れる (1/1000 の長さ)
        a.mov_mi32(RD('OPTV'), sec, 1)
        a.mov_mi32(RD('OPTV', 8), us, 1)
        self.api('setsockopt', ('v', sock, 0), ('i', 1), ('i', name), ('a', 'OPTV', 0), ('i', 16))

    # Platform-specific methods shared with the WinOS interface.
    OS_OPTV8 = ()                                # OPTV は 16 byte (struct timeval) で別に置く (8 byte の欄にすると次の d_rbn を壊す)
    OS_FIONBIO = ('ioctl', 0x5421)               # FIONBIO
    IMAGE = ElfImage

    def os_net_data(self):
        self.d.add('OPTV', bytes(16))

    def os_net_data_tail(self):
        self.lx_data()
        self.sb_data()
        self.atk_data()                          # cfg attacks の試験の build だけ data を置く (本番の build は空)

    def os_dispatch_extra(self):
        self.atk_branch()                        # cfg attacks の時だけ命令を出す

    def os_funcs(self):
        self.lx_funcs()
        if self.cfg.get('segv'):
            self.lx_segv_funcs()
        self.sb_funcs()
        self.mark('lx_end')

    def os_entry_init(self):
        pass

    def os_entry_mutex(self):
        pass

    def os_entry_ready(self):
        a = self.a
        c = self.cfg
        if c.get('sigusr', True):
            # SIGUSR1 の handler (受けるだけ・SA_RESTART なし): 割り込まれた recv / send の、やり直しの試験に使う
            a.lea(RAX, RD('lx_sigh'))
            a.mov_mr(RD('SIGACT'), RAX)
            a.mov_mi32(RD('SIGACT', 8), 0x04000000)          # SA_RESTORER
            a.lea(RAX, RD('lx_sigret'))
            a.mov_mr(RD('SIGACT', 16), RAX)
            self.sysc('rt_sigaction', ('i', 10), ('a', 'SIGACT', 0), ('i', 0), ('i', 8), err=False)
        if c.get('segv'):
            a.lea(RAX, RD('lx_segv'))
            a.mov_mr(RD('SIGACT', 0), RAX)
            a.mov_mi32(RD('SIGACT', 8), 0x04000004)           # SA_RESTORER | SA_SIGINFO
            a.lea(RAX, RD('lx_sigret'))
            a.mov_mr(RD('SIGACT', 16), RAX)
            self.sysc('rt_sigaction', ('i', 11), ('a', 'SIGACT', 0), ('i', 0), ('i', 8), err=False)
        if c.get('sb'):
            a.call('lx_sandbox')                              # 準備 (待ち受けの受け取り・signal の handler) が終わった後に、囲いを掛ける

    def sockopt_timeo(self, which, ms, sock):
        self.setopt_tv({'snd': 21, 'rcv': 20}[which], ms, sock)     # SO_SNDTIMEO / SO_RCVTIMEO (timeval)

    DIE_CODES = (10, 11, 2, 6, 7, 12)                 # L の (10, 11, 2, 6, 7) に、今の木の lib_install の 12 を足した

    def os_die(self):
        a = self.a
        for code in self.DIE_CODES:
            a.label('die%d' % code)
            a.mov_ri32(RCX, code)
            a.jmp('die')
        a.label('die')
        a.mov_rr(RDI, RCX, 0)
        a.mov_ri32(RAX, SYS['exit_group'])
        a.syscall()

    # ---- 共有の小さい関数 ----
    def lx_funcs(self):
        a = self.a
        # lx_seterr: rax = -errno → d_errno = errno・rax = -1
        a.label('lx_seterr')
        if 'errinv' in self.rtmut:
            a.mov_mr(RD('d_errno'), RAX, 0)                  # 誤り: 負の数のまま入れる
        else:
            a.neg_r(RAX, 1)
            a.mov_mr(RD('d_errno'), RAX, 0)
        a.mov_ri64(RAX, 0xFFFFFFFFFFFFFFFF)
        a.ret()
        # lx_tick: rax = 単調な時計 (ms)  (rdi rsi を保つ。rcx rdx r8 r10 r11 を壊す)
        a.label('lx_tick')
        a.push(RDI)
        a.push(RSI)
        a.mov_ri32(RDI, 1)                                   # CLOCK_MONOTONIC
        a.lea(RSI, RD('TSP'))
        a.mov_ri32(RAX, SYS['clock_gettime'])
        a.syscall()
        a.mov_rm(RAX, RD('TSP', 8), 0)                       # nsec
        a.alu_rr(XOR, RDX, RDX, 0)
        a.mov_ri32(RCX, 1000 if 'tickus' in self.rtmut else 1000000)
        a.div_r(RCX)
        a.mov_rm(RCX, RD('TSP'))
        a.mov_ri32(R8, 1000)
        a.imul_rr(RCX, R8, 1)
        a.alu_rr(ADD, RAX, RCX)
        a.pop(RSI)
        a.pop(RDI)
        a.ret()
        # lx_sleep: ecx = ms
        a.label('lx_sleep')
        a.push(RDI)
        a.push(RSI)
        a.mov_rr(RAX, RCX, 0)
        a.alu_rr(XOR, RDX, RDX, 0)
        a.mov_ri32(RCX, 1000)
        a.div_r(RCX)
        a.mov_mr(RD('TSP'), RAX)
        a.mov_ri32(RCX, 1000000)
        a.imul_rr(RDX, RCX, 0)
        a.mov_mr(RD('TSP', 8), RDX)
        a.lea(RDI, RD('TSP'))
        a.alu_rr(XOR, RSI, RSI, 0)
        a.mov_ri32(RAX, SYS['nanosleep'])
        a.syscall()
        a.pop(RSI)
        a.pop(RDI)
        a.ret()
        # lx_qpc: r8 = 書き先 → ns (計測の build だけ)
        a.label('lx_qpc')
        a.push(RDI)
        a.push(RSI)
        a.push(R8)
        a.mov_ri32(RDI, 1)
        a.lea(RSI, RD('TSP'))
        a.mov_ri32(RAX, SYS['clock_gettime'])
        a.syscall()
        a.mov_rm(RAX, RD('TSP'))
        a.mov_ri32(RCX, 1000000000)
        a.imul_rr(RAX, RCX, 1)
        a.alu_rm(ADD, RAX, RD('TSP', 8))
        a.pop(R8)
        a.mov_mr(M(R8, 0), RAX)
        a.pop(RSI)
        a.pop(RDI)
        a.ret()
        # lx_sigh: signal の handler (SIGUSR1 の数を数えるだけ)。lx_sigret: sigreturn の入口 (SA_RESTORER)
        a.label('lx_sigh')
        a.alu_ri(ADD, RD('d_sigcnt'), 1, 1)
        a.ret()
        a.label('lx_sigret')
        a.mov_ri32(RAX, SYS['rt_sigreturn'])
        a.syscall()

    def lx_segv_funcs(self):
        """(調査用・cfg['segv'] の build だけ) SIGSEGV を受けたら、rip と壊れた番地を標準エラー (fd 2) に 16 進で書いて、終了コード 77 で終わる"""
        a = self.a
        a.label('lx_segv')
        a.mov_rm(RAX, M(RDX, 168))                           # ucontext の rip
        a.mov_rm(R9, M(RSI, 16))                             # siginfo の si_addr
        a.lea(RDI, RD('SEGBUF'))
        a.mov_ri64(RCX, int.from_bytes(b'SEGV rip=', 'little') & 0xFFFFFFFFFFFFFFFF)
        a.mov_mr(M(RDI, 0), RCX)
        a.mov_mi8(M(RDI, 8), ord('='))
        a.lea(RDI, RD('SEGBUF', 9))
        for reg, tail in ((RAX, b' addr='), (R9, bytes([10]))):
            a.mov_ri32(RCX, 16)
            a.label(a.new('sgh'))
            lab = 'sgh_%d' % a._n
            a.label('sgl_%d' % a._n)
            sl = 'sgl_%d' % a._n
            a.mov_rr(RDX, reg)
            a.shift_ri(SHR, RDX, 60, 1)
            a.lea(R8, RD('HEXD'))
            a.movzx_rm8(RDX, M(R8, 0, RDX, 1))
            a.mov_mr8x(M(RDI, 0), RDX)
            a.alu_ri(ADD, RDI, 1)
            a.shift_ri(SHL, reg, 4, 1)
            a.alu_ri(SUB, RCX, 1, 0)
            a.jcc('ne', sl)
            for ch in tail:
                a.mov_mi8(M(RDI, 0), ch)
                a.alu_ri(ADD, RDI, 1)
        a.lea(RSI, RD('SEGBUF'))
        a.mov_rr(RDX, RDI)
        a.alu_rr(SUB, RDX, RSI)
        a.mov_ri32(RDI, 2)
        a.mov_ri32(RAX, SYS['write'])
        a.syscall()
        a.mov_ri32(RDI, 77)
        a.mov_ri32(RAX, SYS['exit_group'])
        a.syscall()

    def lx_data(self):
        d = self.d
        for n in ('d_errno', 'd_sigcnt', 'd_sbfail', 'd_llabi', 'd_llraw', 'd_lltcp', 'd_llscope', 'd_llsz'):
            d.add(n, bytes(8))
        d.add('TSP', bytes(16))
        d.add('SIGACT', bytes(32))
        d.add('SEGBUF', bytes(64))
