# lxsb.py -- (新しく書いた層) Linux の囲い: 働き手が、準備 (待ち受けを受け取る・signal の handler) の後に、自分で自分に掛ける。管理者の権限 (sudo・root) は使わない。
#   (1) PR_SET_NO_NEW_PRIVS = 1 (新しい権限を得ない印。これが無いと、管理者でない process は seccomp の filter を入れられない)
#   (2) 資源の上限 (prlimit64): memory (RLIMIT_AS)・file の数・process の数 (0)・file の大きさ (0)・core (0)
#   (3) Landlock (ABI 4 以上: 5.13 から file・6.7 から TCP の port): file の操作を全部断る (handled に全部入れ、許す規則を 1 つも足さない)・TCP の bind を全部断る・
#       TCP の connect は DB への中継の port だけ許す・signal の送り先を自分の囲いの中だけにする (scope)
#   (4) seccomp (classic BPF): 許す system call を、要る物だけの一覧に固定。それ以外は SECCOMP_RET_KILL_PROCESS (SIGSYS で働き手が死ぬ・親が起こし直す)。
#       socket は引数も見る (AF_INET・SOCK_STREAM だけ)・ioctl は FIONREAD だけ。**connect の宛先 (pointer の先) は seccomp では見られない** → Landlock が受け持つ。
# 掛ける物は cfg['sb'] の bit で選べる: 1 = no_new_privs・2 = 資源の上限・4 = Landlock・8 = seccomp (全部 = 15)。
# 失敗したら働き手は層ごとの終了コード 41〜47 (control.SANDBOX_CODES) で止まる (囲いなしでは動かさない)。cfg['sb_soft'] を足した build は、Landlock が使えない kernel の時だけ見逃す (本番の kernel によっては要る)。
import struct

from bled.runtime.x64x import *
from bled.runtime.lxos import SYS, RD
from bled.runtime.rt import OFF_ANS, BUF
from bled.runtime.osplat import SANDBOX_CODES           # 囲いの終了コード 41〜47 (判の 31・33〜36 と重ならない・表は osplat.py の 1 か所)

ALLOW_SYS = ['close', 'poll', 'nanosleep', 'recvfrom', 'sendto', 'accept4', 'connect', 'setsockopt', 'shutdown', 'clock_gettime', 'exit_group', 'rt_sigreturn']
SYS_NUM = dict(SYS)
SYS_NUM.update(dict(munmap=11, getppid=110, uname=63, brk=12, getuid=102, openat=257, open=2, execve=59, fork=57, vfork=58, clone=56, kill=62, tkill=200, tgkill=234,
                    bind=49, listen=50, mmap=9, write=1, read=0, ptrace=101, socketpair=53, dup2=33, getsockopt=55, sendmsg=46, recvmsg=47, mprotect=10, futex=202))

AUDIT_ARCH_X86_64 = 0xC000003E
RET_KILL_PROCESS = 0x80000000
RET_ALLOW = 0x7FFF0000
RET_ERRNO_EPERM = 0x00050001

BPF_LD_W_ABS, BPF_JEQ_K, BPF_JGE_K, BPF_AND_K, BPF_RET_K, BPF_JGT_K = 0x20, 0x15, 0x35, 0x54, 0x06, 0x25


def bpf_prog(extra=(), defallow=False, skip_sock_arg=False, skip_ioctl_arg=False, drop=()):
    """許す system call の一覧から、classic BPF (struct sock_filter の列) を作る。戻り = (bytes, 命令の数)"""
    allow = [SYS_NUM[n] for n in ALLOW_SYS if n not in drop]
    allow += [SYS_NUM[n] if isinstance(n, str) else n for n in extra]
    ins = []                        # (code, jt, jf, k)

    def I(code, jt, jf, k):
        ins.append([code, jt, jf, k])
    # 0: arch
    I(BPF_LD_W_ABS, 0, 0, 4)
    I(BPF_JEQ_K, 1, 0, AUDIT_ARCH_X86_64)
    I(BPF_RET_K, 0, 0, RET_KILL_PROCESS)
    I(BPF_LD_W_ABS, 0, 0, 0)                           # nr
    I(BPF_JGE_K, 0, 1, 0x40000000)                     # x32 の番号 (0x40000000 以上) は断る
    I(BPF_RET_K, 0, 0, RET_KILL_PROCESS)
    # 簡単に許す物: 一致したら ALLOW へ飛ぶ (飛び先は後で埋める)
    marks = []
    for nr in allow:
        marks.append(len(ins))
        I(BPF_JEQ_K, 0, 0, nr)                         # jt = ALLOW まで (後で)・jf = 次
    # socket: 引数を見る
    sock_at = len(ins)
    I(BPF_JEQ_K, 0, 0, SYS_NUM['socket'])              # jt = socket の検査へ
    io_at = len(ins)
    I(BPF_JEQ_K, 0, 0, SYS_NUM['ioctl'])               # jt = ioctl の検査へ
    # 既定
    I(BPF_RET_K, 0, 0, RET_ALLOW if defallow else RET_KILL_PROCESS)
    default_at = len(ins) - 1
    # socket の検査: arg0 == AF_INET (2)・arg1 & 0xf == SOCK_STREAM (1)。外れたら kill2 (下の RET) へ (BPF の飛びは前向きだけ)
    fixups = []                                        # (命令の番号, 'jf')
    sock_chk = len(ins)
    if skip_sock_arg:
        I(BPF_RET_K, 0, 0, RET_ALLOW)
    else:
        I(BPF_LD_W_ABS, 0, 0, 16)
        I(BPF_JEQ_K, 0, 0, 2)
        fixups.append(len(ins) - 1)
        I(BPF_LD_W_ABS, 0, 0, 24)
        I(BPF_AND_K, 0, 0, 0xF)
        I(BPF_JEQ_K, 0, 0, 1)
        fixups.append(len(ins) - 1)
        I(BPF_RET_K, 0, 0, RET_ALLOW)
    io_chk = len(ins)
    if skip_ioctl_arg:
        I(BPF_RET_K, 0, 0, RET_ALLOW)
    else:
        I(BPF_LD_W_ABS, 0, 0, 24)
        I(BPF_JEQ_K, 0, 0, 0x541B)
        fixups.append(len(ins) - 1)
        I(BPF_RET_K, 0, 0, RET_ALLOW)
    kill2_at = len(ins)
    I(BPF_RET_K, 0, 0, RET_KILL_PROCESS)
    for f in fixups:
        ins[f][2] = kill2_at - (f + 1)
    allow_at = len(ins)
    I(BPF_RET_K, 0, 0, RET_ALLOW)
    # 飛び先を埋める (jt/jf は 8 bit なので、遠い時は ALLOW の手前に踏み台を置く)
    for m in marks:
        ins[m][1] = allow_at - (m + 1)
    ins[sock_at][1] = sock_chk - (sock_at + 1)
    ins[io_at][1] = io_chk - (io_at + 1)
    for m, row in enumerate(ins):
        for j in (1, 2):
            if not 0 <= row[j] <= 255:
                raise ValueError('BPF の飛びが 255 を超えた: %d 番 %r' % (m, row))
    return b''.join(struct.pack('<HBBI', *r) for r in ins), len(ins)


# Landlock の定数
LL_FS_ALL = 0xFFFF                 # ABI 5 までの file の操作 (EXECUTE .. IOCTL_DEV)
LL_NET_BIND, LL_NET_CONNECT = 1, 2
LL_SCOPE_ALL = 3                   # ABSTRACT_UNIX_SOCKET | SIGNAL
LL_RULE_NET_PORT = 2


SB_MUTS = {
    'sb_nonnp': '(囲い) PR_SET_NO_NEW_PRIVS を立てない',
    'sb_norlimit': '(囲い) 資源の上限 (prlimit64) を掛けない',
    'sb_noland': '(囲い) Landlock を掛けない',
    'sb_nolandself': '(囲い) Landlock の規則を作るが landlock_restrict_self を呼ばない (掛けた事にならない)',
    'sb_llrule': '(囲い) Landlock の「TCP の connect を許す port」の規則を足さない (DB へも繋げなくなる = 誤りの向きが逆)',
    'sb_noseccomp': '(囲い) seccomp の filter を入れない',
    'sb_defallow': '(囲い) seccomp の既定の動作を ALLOW にする (一覧にない system call も通る)',
    'sb_nosockarg': '(囲い) socket の引数 (AF_INET・SOCK_STREAM) を見ない',
    'sb_noioctlarg': '(囲い) ioctl の cmd を見ない',
    'sb_nofail': '(囲い) 囲いの設定が失敗しても、気にせず続ける',
}


class LxSandbox:
    """RT に混ぜる。cfg: sb (bit) / sb_mem (RLIMIT_AS の byte) / sb_nofile / sb_port (Landlock で許す TCP の port・既定 = dbport) / sb_extra (許す system call を足す・試験用) など"""

    def sb_data(self):
        c = self.cfg
        d = self.d
        if not c.get('sb'):
            return
        extra = list(c.get('sb_extra', ()))
        prog, n = bpf_prog(extra=extra, defallow='sb_defallow' in self.rtmut, skip_sock_arg='sb_nosockarg' in self.rtmut, skip_ioctl_arg='sb_noioctlarg' in self.rtmut,
                           drop=tuple(c.get('sb_drop', ())))
        self.bpf_n = n
        d.add('BPF', prog, 8)
        d.add('FPROG', bytes(16), 8)
        d.add('LL_ATTR', struct.pack('<QQQ', LL_FS_ALL, LL_NET_BIND | LL_NET_CONNECT, LL_SCOPE_ALL), 8)
        port = c.get('sb_port', c['dbport'])
        d.add('LL_RULE', struct.pack('<QQ', LL_NET_CONNECT, port), 8)
        d.add('d_llfd', bytes(8))
        d.add('RLIM', bytes(16), 8)
        d.add('s_sbf', b'FPKSB code=', 1)
        d.add('s_sbe', b' errno=', 1)
        d.add('SBMSG', bytes(256), 8)
        for k, v in (('s_llh', b'FPKLL abi='), ('s_llk', b' kernel='), ('s_llt', b' tcp='), ('s_lls', b' scope='), ('s_lln', b' not_applied:'),
                     ('s_ll_refer', b' fs_refer'), ('s_ll_trunc', b' fs_truncate'), ('s_ll_tcp', b' tcp_bind_connect(connect_destination_unrestricted)'),
                     ('s_ll_ioctl', b' fs_ioctl_dev'), ('s_ll_scope', b' signal_scope abstract_unix_scope')):
            d.add(k, v, 1)

    def sb_funcs(self):
        a = self.a
        c = self.cfg
        if not c.get('sb'):
            return
        rm = self.rtmut
        bits = c['sb']
        a.label('lx_sandbox')
        a.alu_ri(SUB, RSP, 0x28)
        if (bits & 1) and 'sb_nonnp' not in rm:
            self.sysc('prctl', ('i', 38), ('i', 1), ('i', 0), ('i', 0), ('i', 0), err=False)      # PR_SET_NO_NEW_PRIVS
            a.test_rr(RAX, RAX)
            a.jcc('ne', 'lxsb_f41')
        if (bits & 4) and 'sb_noland' not in rm and c.get('ll_adapt'):
            self.ll_adapt_code()
        elif (bits & 4) and 'sb_noland' not in rm:       # Do this before setting FSIZE to 0 so errors can still reach a redirected stderr.
            self.sysc('landlock_create_ruleset', ('a', 'LL_ATTR', 0), ('i', 4 if c.get('sb_inject') == 'll' else 24), ('i', 0), err=False)      # sb_inject = 'll': 誤った大きさを渡して、Landlock の設定を失敗させる (囲いが掛からない時は動かさない事の試験用)
            a.test_rr(RAX, RAX)
            a.jcc('s', 'lxsb_llf')
            a.mov_mr(RD('d_llfd'), RAX)
            if 'sb_llrule' not in rm:
                self.sysc('landlock_add_rule', ('v', 'd_llfd', 0), ('i', LL_RULE_NET_PORT), ('a', 'LL_RULE', 0), ('i', 0), err=False)
                a.test_rr(RAX, RAX)
                a.jcc('ne', 'lxsb_f44')
            if 'sb_nolandself' not in rm:
                self.sysc('landlock_restrict_self', ('v', 'd_llfd', 0), ('i', 0), err=False)
                a.test_rr(RAX, RAX)
                a.jcc('ne', 'lxsb_f45')
            self.sysc('close', ('v', 'd_llfd', 0), err=False)
            a.jmp('lxsb_lld')
            a.label('lxsb_llf')
            if c.get('sb_soft'):
                a.mov_mi32(RD('d_sbfail'), 4, 0)                 # Landlock が使えない kernel: 見逃した印を残す
            else:
                a.jmp('lxsb_f43')
            a.label('lxsb_lld')
        if (bits & 2) and 'sb_norlimit' not in rm:
            for res, val in ((9, c.get('sb_mem', 256 << 20)), (7, c.get('sb_nofile', 600)), (6, 0), (1, 0), (4, 0)):      # AS・NOFILE・NPROC・FSIZE・CORE
                a.mov_ri64(RAX, val)
                a.mov_mr(RD('RLIM'), RAX)
                a.mov_mr(RD('RLIM', 8), RAX)
                self.sysc('prlimit64', ('i', 0), ('i', res), ('a', 'RLIM', 0), ('i', 0), err=False)
                a.test_rr(RAX, RAX)
                a.jcc('ne', 'lxsb_f42')
        if (bits & 8) and 'sb_noseccomp' not in rm:
            a.lea(RAX, RD('BPF'))
            a.mov_mr(RD('FPROG', 8), RAX)
            a.mov_mi32(RD('FPROG', 0), self.bpf_n, 0)
            self.sysc('prctl', ('i', 22), ('i', 2), ('a', 'FPROG', 0), ('i', 0), ('i', 0), err=False)   # PR_SET_SECCOMP・SECCOMP_MODE_FILTER
            a.test_rr(RAX, RAX)
            a.jcc('ne', 'lxsb_f46')
        a.alu_ri(ADD, RSP, 0x28)
        a.ret()
        # 層ごとの終了コード: 41 = no_new_privs・42 = 資源の上限・43 = Landlock の ruleset を作れない・44 = Landlock の規則の追加・45 = Landlock を掛けられない・46 = seccomp・47 = ll_strict。
        # 失敗時は標準エラーに "FPKSB code=<層> errno=<errno>" を書いてから、その終了コードで終わる (囲いなしでは動かさない)。
        for code in SANDBOX_CODES:
            a.label('lxsb_f%d' % code)
            if 'sb_nofail' in rm:
                a.alu_ri(ADD, RSP, 0x28)                          # 誤り: 囲いが掛からなくても、気にせず続ける
                a.ret()
            else:
                a.mov_ri32(RCX, code)
                a.jmp('lxsb_die')
        a.label('lxsb_die')                                       # ecx = 層の終了コード・rax = 失敗した system call の戻り値 (-errno)
        a.mov_rr(R12, RCX)
        a.mov_rr(RBX, RAX)
        a.neg_r(RBX, 1)
        a.lea(RDI, RD('SBMSG'))
        self.copy_str('s_sbf', 11)
        a.mov_rr(RAX, R12)
        a.call('utoa')
        self.copy_str('s_sbe', 7)
        a.mov_rr(RAX, RBX)
        a.call('utoa')
        a.mov_mi8(M(RDI, 0), 10)
        a.alu_ri(ADD, RDI, 1)
        a.lea(RSI, RD('SBMSG'))
        a.mov_rr(RDX, RDI)
        a.alu_rr(SUB, RDX, RSI)
        a.mov_ri32(RDI, 2)
        a.mov_ri32(RAX, SYS['write'])
        a.syscall()
        a.mov_rr(RCX, R12)
        a.jmp('die')

    def ll_adapt_code(self):
        """Landlock を、kernel の ABI に合わせて掛ける (fpk_rt_adapt)。起きる時に版を照会し、その版で使える bit だけで ruleset を組む。
        cfg['ll_cap'] = N: 照会の結果が N より大きければ N と見なす (試験用の別名 ELF = *_as2。本番の ELF には入れない)。
        cfg['ll_strict']: TCP の規則 (ABI 4) が使えない時は、起きずに終了コード 47 (標準エラーの errno 欄 = ABI の値)。
        掛けた物と掛けられなかった物は、標準エラーに 1 行 (FPKLL ...) で出し、/_info の llabi・llraw・lltcp・llscope でも読める。"""
        a = self.a
        c = self.cfg
        rm = self.rtmut
        cap = c.get('ll_cap')
        self.sysc('landlock_create_ruleset', ('i', 0), ('i', 0), ('i', 1), err=False)       # 版の照会
        a.test_rr(RAX, RAX)
        a.jcc('s', 'lxsb_f43')                                  # ENOSYS など = Landlock が無い: 今と同じく起きない (終了コード 43)
        a.mov_mr(RD('d_llraw'), RAX)
        if cap:
            a.alu_ri(CMP, RAX, cap)
            a.jcc('le', 'lxsb_cap_ok')
            a.mov_ri32(RAX, cap)
            a.label('lxsb_cap_ok')
        a.mov_mr(RD('d_llabi'), RAX)
        if c.get('ll_strict'):
            a.alu_ri(CMP, RAX, 4)
            a.jcc('ge', 'lxsb_strict_ok')
            a.neg_r(RAX, 1)
            a.jmp('lxsb_f47')
            a.label('lxsb_strict_ok')
        a.mov_mi32(RD('LL_ATTR'), 0x1FFF)                       # ABI 1: file の操作 13 bit
        a.mov_mi32(RD('LL_ATTR', 8), 0)
        a.mov_mi32(RD('LL_ATTR', 16), 0)
        a.mov_mi32(RD('d_llsz'), 8)
        for n, fs in ((2, 0x3FFF), (3, 0x7FFF), (5, 0xFFFF)):   # ABI 2 = REFER・3 = TRUNCATE・5 = IOCTL_DEV
            a.alu_ri(CMP, RD('d_llabi'), n, 1)
            a.jcc('l', 'lxsb_fs%d' % n)
            a.mov_mi32(RD('LL_ATTR'), fs)
            a.label('lxsb_fs%d' % n)
        a.alu_ri(CMP, RD('d_llabi'), 4, 1)                      # ABI 4 = TCP の bind と connect
        a.jcc('l', 'lxsb_nonet')
        a.mov_mi32(RD('LL_ATTR', 8), LL_NET_BIND | LL_NET_CONNECT)
        a.mov_mi32(RD('d_llsz'), 16)
        a.mov_mi32(RD('d_lltcp'), 1)
        a.label('lxsb_nonet')
        a.alu_ri(CMP, RD('d_llabi'), 6, 1)                      # ABI 6 = signal と abstract unix socket の scope
        a.jcc('l', 'lxsb_noscope')
        a.mov_mi32(RD('LL_ATTR', 16), LL_SCOPE_ALL)
        a.mov_mi32(RD('d_llsz'), 24)
        a.mov_mi32(RD('d_llscope'), 1)
        a.label('lxsb_noscope')
        self.sysc('landlock_create_ruleset', ('a', 'LL_ATTR', 0), ('v', 'd_llsz', 0), ('i', 0), err=False)
        a.test_rr(RAX, RAX)
        a.jcc('s', 'lxsb_f43')
        a.mov_mr(RD('d_llfd'), RAX)
        if 'sb_llrule' not in rm:
            a.alu_ri(CMP, RD('d_llabi'), 4, 1)
            a.jcc('l', 'lxsb_norule')
            self.sysc('landlock_add_rule', ('v', 'd_llfd', 0), ('i', LL_RULE_NET_PORT), ('a', 'LL_RULE', 0), ('i', 0), err=False)
            a.test_rr(RAX, RAX)
            a.jcc('ne', 'lxsb_f44')
            a.label('lxsb_norule')
        self.sysc('landlock_restrict_self', ('v', 'd_llfd', 0), ('i', 0), err=False)
        a.test_rr(RAX, RAX)
        a.jcc('ne', 'lxsb_f45')
        self.sysc('close', ('v', 'd_llfd', 0), err=False)
        # 報告: FPKLL abi=<使った版> kernel=<kernel の版> tcp=<0/1> scope=<0/1> not_applied:<掛けられなかった物>
        a.lea(RDI, RD('SBMSG'))
        self.copy_str('s_llh', 10)
        a.mov_rm(RAX, RD('d_llabi'))
        a.call('utoa')
        self.copy_str('s_llk', 8)
        a.mov_rm(RAX, RD('d_llraw'))
        a.call('utoa')
        self.copy_str('s_llt', 5)
        a.mov_rm(RAX, RD('d_lltcp'))
        a.call('utoa')
        self.copy_str('s_lls', 7)
        a.mov_rm(RAX, RD('d_llscope'))
        a.call('utoa')
        self.copy_str('s_lln', 13)
        for k, (n, lab, ln) in enumerate(((2, 's_ll_refer', 9), (3, 's_ll_trunc', 12), (4, 's_ll_tcp', len(b' tcp_bind_connect(connect_destination_unrestricted)')),
                                          (5, 's_ll_ioctl', 13), (6, 's_ll_scope', len(b' signal_scope abstract_unix_scope')))):
            a.alu_ri(CMP, RD('d_llabi'), n, 1)
            a.jcc('ge', 'lxsb_rep%d' % k)
            self.copy_str(lab, ln)
            a.label('lxsb_rep%d' % k)
        a.mov_mi8(M(RDI, 0), 10)
        a.alu_ri(ADD, RDI, 1)
        a.lea(RSI, RD('SBMSG'))
        a.mov_rr(RDX, RDI)
        a.alu_rr(SUB, RDX, RSI)
        a.mov_ri32(RDI, 2)
        a.mov_ri32(RAX, SYS['write'])
        a.syscall()

    # ---------------------------------------------------------------- 試験用の「悪い実行系」: 囲いを掛けた後に、してはいけない事をする (cfg['attacks'] の build だけ)
    ATTACKS = {1: 'file を開く (読む)', 2: 'file を作って書く', 3: '別の program を起こす (execve)', 4: '自分の DB 以外の宛先へ繋ぐ',
               5: '新しい待ち受けを開く (bind + listen)', 6: 'ほかの process へ signal を送る', 7: 'process を増やす (fork)',
               8: '許していない system call を呼ぶ (uname)', 9: 'memory を上限を越えて取る (mmap 4 GiB)', 10: '別の種類の socket を開く (AF_UNIX)', 11: 'ioctl に許していない cmd (TCGETS)'}

    def atk_data(self):
        if not self.cfg.get('attacks'):
            return
        d = self.d
        d.add('s_atk_path', b'/_atk/', 1)
        d.add('A_PROBE', b'/proc/self/status\0', 1)
        d.add('A_CREATE', b'fpk_atk_created.txt\0', 1)           # 相対 path = 働き手の cwd (probe が、書ける dir に cd してから起こす)
        d.add('A_EXEC', b'/bin/true\0', 1)
        d.add('A_ARGV', bytes(16), 8)
        d.add('A_ENVP', bytes(8), 8)
        port = self.cfg.get('atk_port', 18462)
        d.add('A_SA', struct.pack('<H', 2) + struct.pack('>H', port) + bytes([127, 0, 0, 1]) + bytes(8), 8)
        d.add('A_SA0', struct.pack('<H', 2) + struct.pack('>H', 0) + bytes([127, 0, 0, 1]) + bytes(8), 8)
        d.add('A_TMP', bytes(512), 8)
        d.add('s_atk_r', b'r=', 1)
        d.add('d_atk', bytes(8), 8)

    def atk_branch(self):
        """GET /_atk/<番号>[/<pid>] → 番号の攻撃をして、その system call の戻り値を "r=<値>" で返す (本番の build には無い)"""
        a = self.a
        if not self.cfg.get('attacks'):
            return
        a.alu_ri(CMP, RD('d_pathl'), 7, 1)
        a.jcc('b', 'dp_noatk')
        a.mov_rm(RSI, RD('d_pathp'))
        a.lea(RDI, RD('s_atk_path'))
        a.mov_ri32(RCX, 6)
        a.repe_cmpsb()
        a.jcc('ne', 'dp_noatk')
        a.mov_rm(RSI, RD('d_pathp'))
        # 番号 (1 桁か 2 桁) → d_atk
        a.movzx_rm8(RAX, M(RSI, 6))
        a.alu_ri(SUB, RAX, 48, 0)
        a.movzx_rm8(RCX, M(RSI, 7))
        a.alu_ri(CMP, RCX, 0x30, 0)
        a.jcc('b', 'atk_n1')
        a.alu_ri(CMP, RCX, 0x39, 0)
        a.jcc('a', 'atk_n1')
        a.mov_ri32(RDX, 10)
        a.imul_rr(RAX, RDX, 0)
        a.alu_ri(SUB, RCX, 48, 0)
        a.alu_rr(ADD, RAX, RCX, 0)
        a.mov_ri32(R13, 8)                                    # pid の文字列の始まり (2 桁の後ろ + '/')
        a.jmp('atk_n2')
        a.label('atk_n1')
        a.mov_ri32(R13, 7)
        a.label('atk_n2')
        a.mov_mr(RD('d_atk'), RAX)
        # 付いている整数 (kill の対象 pid): "/<数字>" を R14 に
        a.alu_rr(XOR, R14, R14, 0)
        a.mov_rm(RCX, RD('d_pathl'))
        a.mov_rr(R15, R13)
        a.alu_ri(ADD, R15, 1)
        a.label('atk_pid')
        a.alu_rr(CMP, R15, RCX, 0)
        a.jcc('ae', 'atk_pid_done')
        a.movzx_rm8(RAX, M(RSI, 0, R15, 1))
        a.alu_ri(SUB, RAX, 48, 0)
        a.alu_ri(CMP, RAX, 9, 0)
        a.jcc('a', 'atk_pid_done')
        a.mov_ri32(RDX, 10)
        a.imul_rr(R14, RDX, 1)
        a.alu_rr(ADD, R14, RAX, 1)
        a.alu_ri(ADD, R15, 1)
        a.jmp('atk_pid')
        a.label('atk_pid_done')
        a.mov_rm(RAX, RD('d_atk'))
        # --- 攻撃 (結果は RBX) ---
        a.mov_ri64(RBX, 0x7FFFFFFF)
        tbl = [
            (1, lambda: self.sysc('openat', ('i', -100), ('a', 'A_PROBE', 0), ('i', 0), ('i', 0), err=False)),
            (2, lambda: self.sysc('openat', ('i', -100), ('a', 'A_CREATE', 0), ('i', 0x241), ('i', 0o644), err=False)),
            (3, self.atk_exec),
            (4, self.atk_connect),
            (5, self.atk_bind),
            (6, lambda: self.sysc('kill', ('r', R14), ('i', 23), err=False)),
            (7, self.atk_fork),
            (8, lambda: self.sysc('uname', ('a', 'A_TMP', 0), err=False)),
            (9, self.atk_mmap),
            (10, lambda: self.sysc('socket', ('i', 1), ('i', 1), ('i', 0), err=False)),
            (11, lambda: self.sysc('ioctl', ('i', 1), ('i', 0x5401), ('a', 'A_TMP', 0), err=False)),
        ]
        for n, fn in tbl:
            a.alu_ri(CMP, RAX, n, 0)
            a.jcc('ne', 'atk_not%d' % n)
            fn()
            a.mov_rr(RBX, RAX)
            a.jmp('atk_report')
            a.label('atk_not%d' % n)
        a.mov_ri64(RBX, -9999)
        a.label('atk_report')
        # "r=<値>\n" を ANS に書いて返す
        a.lea(RDI, BUF(OFF_ANS))
        self.copy_str('s_atk_r', 2)
        a.test_rr(RBX, RBX)
        a.jcc('ns', 'atk_pos')
        a.mov_mi8(M(RDI, 0), 0x2D)
        a.alu_ri(ADD, RDI, 1)
        a.neg_r(RBX, 1)
        a.label('atk_pos')
        a.mov_rr(RAX, RBX)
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
        a.label('dp_noatk')

    def atk_exec(self):
        a = self.a
        a.lea(RAX, RD('A_EXEC'))
        a.mov_mr(RD('A_ARGV'), RAX)
        self.sysc('execve', ('a', 'A_EXEC', 0), ('a', 'A_ARGV', 0), ('a', 'A_ENVP', 0), err=False)

    def atk_connect(self):
        a = self.a
        a.mov_rr(RAX, R14)                                    # 的の port = 経路の末尾の数 (/_atk/4/<port>)・network order で A_SA に書く
        a.mov_rr(RDX, RAX)
        a.shift_ri(SHR, RDX, 8, 0)
        a.mov_mr8x(RD('A_SA', 2), RDX)
        a.mov_mr8x(RD('A_SA', 3), RAX)
        self.sysc('socket', ('i', 2), ('i', 1), ('i', 0), err=False)
        a.test_rr(RAX, RAX)
        a.jcc('s', 'atk_conn_end')
        a.mov_rr(R12, RAX)
        self.sysc('connect', ('r', R12), ('a', 'A_SA', 0), ('i', 16), err=False)
        a.mov_rr(R13, RAX)
        self.sysc('close', ('r', R12), err=False)
        a.mov_rr(RAX, R13)
        a.label('atk_conn_end')

    def atk_bind(self):
        a = self.a
        self.sysc('socket', ('i', 2), ('i', 1), ('i', 0), err=False)
        a.test_rr(RAX, RAX)
        a.jcc('s', 'atk_bind_end')
        a.mov_rr(R12, RAX)
        self.sysc('bind', ('r', R12), ('a', 'A_SA0', 0), ('i', 16), err=False)
        a.test_rr(RAX, RAX)
        a.jcc('ne', 'atk_bind_close')
        self.sysc('listen', ('r', R12), ('i', 4), err=False)
        a.label('atk_bind_close')
        a.mov_rr(R13, RAX)
        self.sysc('close', ('r', R12), err=False)
        a.mov_rr(RAX, R13)
        a.label('atk_bind_end')

    def atk_fork(self):
        a = self.a
        self.sysc('fork', err=False)
        a.test_rr(RAX, RAX)
        a.jcc('ne', 'atk_fork_par')
        a.mov_ri32(RDI, 0)
        a.mov_ri32(RAX, SYS['exit_group'])
        a.syscall()
        a.label('atk_fork_par')
        a.test_rr(RAX, RAX)
        a.jcc('s', 'atk_fork_end')
        a.mov_rr(R12, RAX)
        self.sysc('wait4', ('r', R12), ('i', 0), ('i', 0), ('i', 0), err=False)
        a.mov_rr(RAX, R12)
        a.label('atk_fork_end')

    def atk_mmap(self):
        a = self.a
        self.sysc('mmap', ('i', 0), ('i', 1 << 32), ('i', 3), ('i', 0x22), ('i', -1), ('i', 0), err=False)
        a.test_rr(RAX, RAX)
        a.jcc('s', 'atk_mmap_end')
        a.mov_rr(R12, RAX)
        self.sysc('munmap', ('r', R12), ('i', 1 << 32), err=False)
        a.mov_ri32(RAX, 1)                                    # 取れた (成功の印は 1)
        a.label('atk_mmap_end')


def build_true(path):
    """何もしないで終わる小さい ELF (exit_group(0))。「包みの file を実行できるか」(noexec の検査) 用。機械語を直接組む"""
    from bled.runtime.elf import ElfImage as Image
    from bled.runtime.rt import Data
    a = Asm()
    d = Data()
    d.add('P', b'x\0', 1)
    a.label('entry')
    a.mov_ri32(RDI, 0)
    a.mov_ri32(RAX, 231)
    a.syscall()
    old = Image.BUFSZ
    Image.BUFSZ = 0x1000
    try:
        exe, info = Image(a, bytes(d.b), dict(d.labels)).build()
    finally:
        Image.BUFSZ = old
    with open(path, 'wb') as f:
        f.write(exe)
    return info
