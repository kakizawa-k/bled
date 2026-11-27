# rtparent.py -- 親 (supervisor) を、機械語の bytes で直接組む。Python の process は 1 つも要らない。
# 仕事: 127.0.0.1:<port> の待ち受けを開く → Job Object (働き手の数・memory の上限) を作る → 働き手 (bin\bled_rt.exe) を N 本起こして、待ち受けの socket を標準入力として継がせる
#       → 落ちた働き手を起こし直す。起こした / 終わった働き手の pid は、標準出力に 1 行ずつ書く (S<番号> <pid> = 起こした・X<番号> <pid> <終了コード> = 終わった・F<番号> <error> = 起こせない)。
# 親が落ちても、働き手は動き続けて接続を受ける (Job に KILL_ON_JOB_CLOSE を付けない・待ち受けの socket は働き手が自分で持っている)。付けた版は kill_on_close=True。
# compiler・assembler・linker は通らない。x64.py の自作の符号化の表だけを使う。
import os
import struct
import sys

from bled.runtime.x64x import *

JOB_ACTIVE, JOB_PMEM, JOB_KILL = 0x8, 0x100, 0x2000

PARENT_MUTS = {
    'norestart': '(親) 落ちた働き手を起こし直さない',
    'noinherit': '(親) 待ち受けの socket を働き手に継がせない (標準入力を渡さない)',
    'nolimit': '(親) Job の働き手の数の上限を付けない',
    'killjob': '(親) 親が落ちたら働き手も道連れにする (KILL_ON_JOB_CLOSE)',
}


def I(v):
    return ('i', v)


def V(n, off=0):
    return ('v', n, off)


def A(n, off=0):
    return ('a', n, off)


def R(r):
    return ('r', r)


class Parent:
    def __init__(self, exe_path, workers=8, port=8391, mem_mb=256, mut=(), restart_ms=50, backlog=1024):
        self.exe = os.path.abspath(exe_path)
        self.n = workers
        self.port = port
        self.mem = mem_mb << 20
        self.mut = set(mut)
        for m in self.mut:
            assert m in PARENT_MUTS, m
        self.restart_ms = restart_ms
        self.backlog = backlog
        self.a = Asm()
        self.d = {}
        self.dbytes = bytearray()
        self.labels = {}

    # ---- data ----
    def dadd(self, name, content, align=8):
        while len(self.dbytes) % align:
            self.dbytes.append(0)
        self.labels[name] = len(self.dbytes)
        self.dbytes += content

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

    def api(self, name, *args):
        a = self.a
        regs = [RCX, RDX, R8, R9]
        for i, arg in enumerate(args[4:]):
            self.load(RAX, arg)
            a.mov_mr(M(RSP, 0x20 + 8 * i), RAX)
        for i, arg in enumerate(args[:4]):
            self.load(regs[i], arg)
        a.call_iat(name)

    def data(self):
        for n in ('hOut', 'hErr', 'sListen', 'hJob', 'OPTV', 'nlive', 'tmp', 'tmp2', 'code'):
            self.dadd(n, bytes(8))
        self.dadd('WSADATA', bytes(416))
        port = self.port
        self.dadd('SA', struct.pack('<HH4s8s', 2, ((port & 255) << 8) | (port >> 8), bytes([127, 0, 0, 1]), bytes(8)))
        self.dadd('JOBINFO', bytes(144))
        self.dadd('SI', bytes(104))
        self.dadd('PI', bytes(24))
        self.dadd('HPROC', bytes(8 * 64))
        self.dadd('PIDS', bytes(8 * 64))
        self.dadd('LOGBUF', bytes(128))
        self.dadd('NUMBUF', bytes(32))
        w = self.exe.encode('utf-16le') + b'\0\0'
        self.dadd('EXEPATH', w)
        c = ('"' + self.exe + '"').encode('utf-16le') + b'\0\0' + bytes(8)
        self.dadd('CMDLINE', c)

    def build(self):
        a = self.a
        self.data()
        n = self.n
        km = 'killjob' in self.mut
        a.label('entry')
        a.alu_ri(SUB, RSP, 0x68)
        self.api('WSAStartup', I(0x0202), A('WSADATA'))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'die20')
        self.api('GetStdHandle', I(0xFFFFFFF5))
        a.mov_mr(RIP('hOut'), RAX)
        self.api('GetStdHandle', I(0xFFFFFFF4))
        a.mov_mr(RIP('hErr'), RAX)
        self.api('socket', I(2), I(1), I(6))
        a.alu_ri(CMP, RAX, -1)
        a.jcc('e', 'die21')
        a.mov_mr(RIP('sListen'), RAX)
        a.mov_mi32(RIP('OPTV'), 1, 0)
        self.api('setsockopt', V('sListen'), I(0xFFFF), I(0xFFFFFFFB), A('OPTV'), I(4))      # SO_EXCLUSIVEADDRUSE (127.0.0.1 の同じ port を、ほかの process が横取りできない)
        self.api('bind', V('sListen'), A('SA'), I(16))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'die22')
        self.api('listen', V('sListen'), I(self.backlog))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'die23')
        if 'noinherit' not in self.mut:
            self.api('SetHandleInformation', V('sListen'), I(1), I(1))
        # Job: 働き手の数の上限・働き手 1 本の memory の上限 (+ 親が落ちたら道連れにする版)
        self.api('CreateJobObjectW', I(0), I(0))
        a.mov_mr(RIP('hJob'), RAX)
        flags = JOB_PMEM | (JOB_KILL if km else 0) | (0 if 'nolimit' in self.mut else JOB_ACTIVE)
        a.mov_mi32(RIP('JOBINFO', 16), flags, 0)
        a.mov_mi32(RIP('JOBINFO', 40), n, 0)                  # ActiveProcessLimit (JOBOBJECT_BASIC_LIMIT_INFORMATION の 40 byte 目。56 は PriorityClass: 最初に取り違えて、Job に何も入らなかった)
        a.mov_ri64(RAX, self.mem)
        a.mov_mr(RIP('JOBINFO', 112), RAX)
        self.api('SetInformationJobObject', V('hJob'), I(9), A('JOBINFO'), I(144))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'job_ok')
        self.api('GetLastError')
        a.lea(RDX, RIP('PIDS'))
        a.mov_mr(M(RDX, 8 * 63), RAX)
        a.mov_ri32(RCX, 63)
        a.mov_ri32(RDX, ord('J'))
        a.call('logw')
        a.label('job_ok')
        a.mov_mi32(RIP('nlive'), 0)
        a.alu_rr(XOR, R12, R12, 0)
        a.label('p_first')
        a.mov_rr(RCX, R12)
        a.call('spawn')
        a.alu_ri(ADD, R12, 1)
        a.alu_ri(CMP, R12, n)
        a.jcc('b', 'p_first')
        a.label('p_loop')
        self.api('WaitForMultipleObjects', I(n), A('HPROC'), I(0), I(0xFFFFFFFF))
        a.alu_ri(CMP, RAX, n, 0)
        a.jcc('ae', 'p_err')
        a.mov_rr(R12, RAX)
        a.mov_rr(R13, RAX)
        a.lea(RDX, RIP('HPROC'))
        a.mov_rm(RCX, M(RDX, 0, R12, 8))
        self.api('GetExitCodeProcess', R(RCX), A('code'))
        a.lea(RDX, RIP('HPROC'))
        a.mov_rm(RCX, M(RDX, 0, R12, 8))
        self.api('CloseHandle', R(RCX))
        a.mov_rr(RCX, R12)
        a.mov_ri32(RDX, ord('X'))
        a.call('logw')
        # 空いた枠に、決して終わらない event を入れる (閉じた handle を配列に残すと WaitForMultipleObjects が失敗する)
        self.api('CreateEventW', I(0), I(1), I(0), I(0))
        a.lea(RDX, RIP('HPROC'))
        a.mov_mr(M(RDX, 0, R12, 8), RAX)
        self.api('Sleep', I(self.restart_ms))
        if 'norestart' not in self.mut:
            a.mov_rr(RCX, R12)
            a.call('spawn')
        a.jmp('p_loop')
        a.label('p_err')
        self.api('Sleep', I(200))
        a.jmp('p_loop')
        for code in (20, 21, 22, 23):
            a.label('die%d' % code)
            a.mov_ri32(RCX, code)
            a.alu_ri(AND, RSP, -16)
            a.alu_ri(SUB, RSP, 0x20)
            a.call_iat('ExitProcess')

        # ---- spawn: ecx = 番号。働き手を起こして、HPROC / PIDS に入れ、行を書く。失敗したら event を入れて F の行 ----
        a.label('spawn')
        a.alu_ri(SUB, RSP, 0x68)
        a.mov_rr(R12, RCX)
        a.lea(RDI, RIP('SI'))
        a.alu_rr(XOR, RAX, RAX, 0)
        a.mov_ri32(RCX, 104)
        a.rep_stosb()
        a.mov_mi32(RIP('SI', 0), 104, 0)
        a.mov_mi32(RIP('SI', 60), 0x100, 0)
        a.mov_rm(RAX, RIP('sListen'))
        a.mov_mr(RIP('SI', 80), RAX)
        a.mov_rm(RAX, RIP('hOut'))
        a.mov_mr(RIP('SI', 88), RAX)
        a.mov_rm(RAX, RIP('hErr'))
        a.mov_mr(RIP('SI', 96), RAX)
        if 'noinherit' in self.mut:
            a.mov_mi32(RIP('SI', 80), 0)
        # CreateProcessW(exe, cmdline, 0, 0, TRUE, CREATE_SUSPENDED | CREATE_NO_WINDOW, 0, 0, &SI, &PI)
        self.api('CreateProcessW', A('EXEPATH'), A('CMDLINE'), I(0), I(0), I(1), I(0x08000004), I(0), I(0), A('SI'), A('PI'))
        a.test_rr(RAX, RAX, 0)
        a.jcc('e', 'sp_fail')
        self.api('AssignProcessToJobObject', V('hJob'), V('PI', 0))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'asg_ok')
        self.api('GetLastError')
        a.lea(RDX, RIP('PIDS'))
        a.mov_mr(M(RDX, 8 * 62), RAX)
        a.mov_rr(R13, R12)
        a.mov_ri32(RCX, 62)
        a.mov_ri32(RDX, ord('A'))
        a.call('logw')
        a.mov_rr(R12, R13)
        a.mov_rm(RCX, RIP('PI', 0))
        self.api('TerminateProcess', R(RCX), I(99))                # Job に入れられなかった働き手は、囲いなしで動かさない
        a.mov_rm(RCX, RIP('PI', 8))
        self.api('CloseHandle', R(RCX))
        a.mov_rm(RCX, RIP('PI', 0))
        self.api('CloseHandle', R(RCX))
        a.jmp('sp_fail')
        a.label('asg_ok')
        a.mov_rm(RCX, RIP('PI', 8))
        self.api('ResumeThread', R(RCX))
        a.mov_rm(RCX, RIP('PI', 8))
        self.api('CloseHandle', R(RCX))
        a.mov_rm(RAX, RIP('PI', 0))
        a.lea(RDX, RIP('HPROC'))
        a.mov_mr(M(RDX, 0, R12, 8), RAX)
        a.mov_rm(RAX, RIP('PI', 16), 0)
        a.lea(RDX, RIP('PIDS'))
        a.mov_mr(M(RDX, 0, R12, 8), RAX)
        a.mov_rr(RCX, R12)
        a.mov_ri32(RDX, ord('S'))
        a.call('logw')
        a.alu_ri(ADD, RSP, 0x68)
        a.ret()
        a.label('sp_fail')
        self.api('CreateEventW', I(0), I(1), I(0), I(0))
        a.lea(RDX, RIP('HPROC'))
        a.mov_mr(M(RDX, 0, R12, 8), RAX)
        a.mov_rr(RCX, R12)
        a.mov_ri32(RDX, ord('F'))
        a.call('logw')
        a.alu_ri(ADD, RSP, 0x68)
        a.ret()

        # ---- logw: ecx = 番号・edx = 種別の文字。PIDS[番号] と、'X' の時は code を 1 行にして標準出力へ ----
        a.label('logw')
        a.alu_ri(SUB, RSP, 0x48)
        a.mov_rr(R12, RCX)
        a.lea(RDI, RIP('LOGBUF'))
        a.mov_mr8x(M(RDI), RDX)
        a.mov_rr(RBX, RDX)
        a.alu_ri(ADD, RDI, 1)
        a.mov_rr(RAX, R12)
        a.call('utoa')
        a.mov_mi8(M(RDI), 0x20)
        a.alu_ri(ADD, RDI, 1)
        a.lea(RDX, RIP('PIDS'))
        a.mov_rm(RAX, M(RDX, 0, R12, 8))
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
        self.api('WriteFile', V('hOut'), A('LOGBUF'), R(RDI), A('tmp'), I(0))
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

        imports = {'kernel32.dll': ['GetStdHandle', 'ExitProcess', 'Sleep', 'CreateProcessW', 'WaitForMultipleObjects', 'GetExitCodeProcess', 'CloseHandle',
                                    'WriteFile', 'CreateJobObjectW', 'SetInformationJobObject', 'AssignProcessToJobObject', 'ResumeThread', 'SetHandleInformation',
                                    'CreateEventW', 'GetLastError', 'TerminateProcess'],
                   'ws2_32.dll': ['WSAStartup', 'socket', 'bind', 'listen', 'setsockopt']}
        a.resolve_dd()
        old = Image.BUFSZ
        Image.BUFSZ = 0x1000
        old_sub, Image.SUBSYS = Image.SUBSYS, 2
        try:
            img = Image(a, bytes(self.dbytes), dict(self.labels), imports)
            exe, info = img.build()
        finally:
            Image.SUBSYS = old_sub
            Image.BUFSZ = old
        info['imports'] = sum(len(v) for v in imports.values())
        info['imports_list'] = imports
        return exe, info


def build_parent(path, exe_path, **kw):
    p = Parent(exe_path, **kw)
    exe, info = p.build()
    with open(path, 'wb') as f:
        f.write(exe)
    return info


if __name__ == '__main__':
    info = build_parent(sys.argv[1], sys.argv[2])
    print({k: v for k, v in info.items() if k != 'imports_list'})
