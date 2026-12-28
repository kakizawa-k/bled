# -*- coding: utf-8 -*-
"""winos.py -- OS の呼び出しを Windows x64 の IAT の関数にする薄い層 (rtnet.RT から抜いた・動きは変えない)。
lxos.LxOS (Linux の system call) と同じ口: `self.api(<名>, *引数)`。引数の形 (I V V4 A B R) は rtnet の `load` が register に置く。
Windows x64 の呼び出しの決まり: 先頭 4 つを rcx rdx r8 r9、5 つ目からは [rsp+0x20+8*i]。"""
from bled.runtime.x64x import *
from bled.runtime.rt import RD


class WinOS:
    def api(self, name, *args):
        a = self.a
        regs = [RCX, RDX, R8, R9]
        for i, arg in enumerate(args[:4]):
            if arg[0] == 'r':
                assert arg[1] not in regs[:i] or arg[1] == regs[i], (name, arg)
        for i, arg in enumerate(args[4:]):
            self.load(RAX, arg)
            a.mov_mr(M(RSP, 0x20 + 8 * i), RAX)
        for i, arg in enumerate(args[:4]):
            self.load(regs[i], arg)
        a.call_iat(name)

    # ---- OS で違う所の継ぎ目 (lxos.LxOS が同じ名で Linux の版を持つ)。ここの版は、抜く前の rtnet.py・rtev.py と同じ命令を同じ順に出す ----
    OS_OPTV8 = ('OPTV',)                         # setsockopt の値の欄 OPTV は 8 byte の欄の並びの中 (Linux は 16 byte の timeval を別に置く)
    OS_FIONBIO = ('ioctlsocket', 0x8004667E)     # 待ち受けを non-blocking にする呼び出しと番号

    def os_net_data(self):
        self.d.add('WSADATA', bytes(416))

    def os_net_data_tail(self):
        pass

    def os_dispatch_extra(self):
        pass

    def os_funcs(self):
        pass

    def os_entry_init(self):
        a = self.a
        self.api('WSAStartup', ('i', 0x0202), ('a', 'WSADATA', 0))
        a.test_rr(RAX, RAX, 0)
        a.jcc('ne', 'die10')

    def os_entry_mutex(self):
        self.api('CreateMutexW', ('i', 0), ('i', 0), ('a', 'MXNAME', 0))
        self.a.mov_mr(RD('d_hmx'), RAX)

    def os_entry_ready(self):
        pass

    def sockopt_timeo(self, which, ms, sock):
        """SO_SNDTIMEO / SO_RCVTIMEO: Windows は ms の DWORD (level 0xFFFF・0x1005 / 0x1006)"""
        self.setopt_c(0xFFFF, {'snd': 0x1005, 'rcv': 0x1006}[which], ms, sock)

    def os_die(self):
        a = self.a
        for code in (10, 11):
            a.label('die%d' % code)
            a.mov_ri32(RCX, code)
            a.alu_ri(AND, RSP, -16)
            a.alu_ri(SUB, RSP, 0x20)
            a.call_iat('ExitProcess')
        for code in (2, 6, 7, 12):
            a.label('die%d' % code)
            a.mov_ri32(RCX, code)
            a.jmp('die')
        a.label('die')
        a.alu_ri(AND, RSP, -16)
        a.alu_ri(SUB, RSP, 0x20)
        a.call_iat('ExitProcess')
