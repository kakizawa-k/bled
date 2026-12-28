# -*- coding: utf-8 -*-
"""devdb -- 偽の DB (試験・手元の確かめ用の道具)。実行系が DB と話す時の形 (PostgreSQL の通信) の、返事だけを返す小さい相手。
実行系は 1 要求 = 1 transaction で、BEGIN (単純な問い合わせ)・open・式 ... (Parse・Bind・Execute・Sync の組)・COMMIT (単純な問い合わせ) を送る。
返す物: 単純な問い合わせ = CommandComplete + ReadyForQuery・組 = ParseComplete + BindComplete + DataRow (1 行) + CommandComplete + ReadyForQuery。
式の返りは、`bled run --db` と同じ形 ({式: {"status": 0, "cols": [列 0, 列 1, ...]}}) で渡す。status が 0 でなければ、ErrorResponse を返す (DB の誤り)。
open (式 0) は、列 0 = 空・列 1 = 要求の id・列 2 = 時刻。127.0.0.1 だけで待ち受ける。DB の実体・SQL は持たない (式の中身は動かない)。"""
from __future__ import annotations

import socket
import struct
import threading

HOST = "127.0.0.1"
RID, TS = b"req-00000001", b"2026-01-01T00:00:00"


def _msg(t: bytes, payload: bytes = b"") -> bytes:
    return t + struct.pack(">I", 4 + len(payload)) + payload


def _row(cols) -> bytes:
    out = struct.pack(">H", len(cols))
    for c in cols:
        out += struct.pack(">i", -1) if c is None else struct.pack(">I", len(c)) + c
    return _msg(b"D", out)


def _call_target(unit: bytes):
    """Expression number and optional mouth ID in a local Bind message."""
    i = 0
    while i + 5 <= len(unit):
        t, n = unit[i:i + 1], struct.unpack(">I", unit[i + 1:i + 5])[0]
        if n < 4 or i + 1 + n > len(unit):
            raise ValueError("invalid message length")
        body = unit[i + 5:i + 1 + n]
        if t == b"B":
            p = body.index(b"\0") + 1
            p = body.index(b"\0", p) + 1
            nf = struct.unpack(">H", body[p:p + 2])[0]
            p += 2 + 2 * nf
            npar = struct.unpack(">H", body[p:p + 2])[0]
            p += 2
            no, mid = None, None
            for k in range(npar):
                ln = struct.unpack(">i", body[p:p + 4])[0]
                p += 4
                v = body[p:p + max(ln, 0)]
                p += max(ln, 0)
                if k == 1:
                    no = int(v)
                if k == 3:
                    mid = int(v)
            return no, mid
        i += 1 + n
    raise ValueError("missing Bind")


class DevDB:
    """偽の DB。`db` = {式の番号: (status, [列 bytes か None])} (bled.runref.db_env の戻り)。set_db で替えられる。"""

    def __init__(self, port: int, db=None, *, operations=None):
        self.operations = operations
        self.db = dict(db or {})
        self.calls = []                       # 呼ばれた式の番号 (open・finish を除く)
        self.conns = 0
        self.stop = False
        self.socks = []
        from bled.runtime.proc import bind_loopback
        self.srv = bind_loopback(port)
        try:
            self.srv.listen(16)
        except OSError:
            self.srv.close()
            raise
        threading.Thread(target=self._accept, daemon=True).start()

    def set_db(self, db):
        self.db = dict(db or {})
        self.calls = []

    def close(self):
        self.stop = True
        try:
            self.srv.shutdown(socket.SHUT_RDWR)     # Linux: close だけでは accept 中の thread が fd を握り、port が開いたまま残る (shutdown で accept を起こす)。Windows では OSError
        except OSError:
            pass
        try:
            self.srv.close()
        except OSError:
            pass
        for s in list(self.socks):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()
        self.socks.clear()

    def _accept(self):
        while not self.stop:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            self.conns += 1
            self.socks.append(c)
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    @staticmethod
    def _recvn(s, n):
        b = b""
        while len(b) < n:
            d = s.recv(n - len(b))
            if not d:
                raise EOFError
            b += d
        return b

    def _unit(self, c):
        out = b""
        while True:
            h = self._recvn(c, 5)
            n = struct.unpack(">I", h[1:])[0]
            if n < 4 or n + len(out) > 8 * 1024 * 1024:
                raise ValueError("invalid message length")
            out += h + self._recvn(c, n - 4)
            if h[:1] == b"X":
                raise EOFError
            if h[:1] in (b"Q", b"S"):
                return out

    def _answer(self, q: bytes) -> bytes:
        if q[:1] == b"Q":
            txt = q[5:].rstrip(b"\0")
            return _msg(b"C", txt.split()[0] + b"\0") + _msg(b"Z", b"T" if txt == b"BEGIN" else b"I")
        no, mid = _call_target(q)
        if self.operations is not None and mid not in self.operations:
            raise ValueError("unknown operation")
        if no == 0:
            cols = [b"", RID, TS]
        elif no == 65536:
            cols = [b""]
        else:
            self.calls.append(no)
            source = self.db if self.operations is None else self.operations[mid]
            st, cols = source.get(no, (0, [b""]))
            if st:
                return _msg(b"1") + _msg(b"E", b"SERROR\0C58000\0Mfake database error\0\0") + _msg(b"Z", b"T")
            cols = cols or [b""]
        return _msg(b"1") + _msg(b"2") + _row(cols[:16]) + _msg(b"C", b"SELECT 1\0") + _msg(b"Z", b"T")

    def _serve(self, c):
        try:
            n = struct.unpack(">I", self._recvn(c, 4))[0]
            if not 8 <= n <= 10000:
                raise ValueError("invalid startup length")
            self._recvn(c, n - 4)
            c.sendall(_msg(b"R", struct.pack(">I", 0)) + _msg(b"S", b"server_version\x0016.0\0") + _msg(b"K", struct.pack(">II", 1, 2)) + _msg(b"Z", b"I"))
            while True:
                c.sendall(self._answer(self._unit(c)))
        except (EOFError, OSError, ValueError, struct.error, IndexError):
            pass
        finally:
            if c in self.socks:
                self.socks.remove(c)
            try:
                c.close()
            except OSError:
                pass
