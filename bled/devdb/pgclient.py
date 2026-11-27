# -*- coding: utf-8 -*-
"""pgclient.py -- a small PostgreSQL client (simple query protocol) with SCRAM-SHA-256, standard library only.
The password is passed by the caller (read from a file or an environment variable by the caller); it is never printed, never put in an error text, never put in a process argument."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import socket
import struct


class PGError(Exception):
    def __init__(self, sqlstate: str, msg: str):
        super().__init__("%s: %s" % (sqlstate, msg))
        self.sqlstate = sqlstate
        self.msg = msg


def _msg(kind: bytes, body: bytes) -> bytes:
    return kind + struct.pack(">I", len(body) + 4) + body


class PGConn:
    def __init__(self, host: str, port: int, user: str, password: str, database: str, timeout: float = 20.0, _fault: str = ""):
        """_fault = "sig": behave as if the server's final signature were wrong (a test of the check); "" = normal."""
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.buf = b""
        self._fault = _fault
        try:
            payload = b"user\0" + user.encode() + b"\0database\0" + database.encode() + b"\0client_encoding\0UTF8\0\0"
            self.sock.sendall(struct.pack(">II", 8 + len(payload), 196608) + payload)
            self._auth(password)
        except BaseException:
            self.close()
            raise

    # ---- wire ----
    def _read(self, n: int) -> bytes:
        while len(self.buf) < n:
            d = self.sock.recv(65536)
            if not d:
                raise PGError("08006", "connection closed by the server")
            self.buf += d
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _next(self):
        k = self._read(1)
        (ln,) = struct.unpack(">I", self._read(4))
        return k, self._read(ln - 4)

    @staticmethod
    def _err(body: bytes) -> PGError:
        f = {}
        for part in body.split(b"\0"):
            if part:
                f[part[:1]] = part[1:].decode("utf-8", "replace")
        return PGError(f.get(b"C", "XX000"), f.get(b"M", "error"))

    # ---- SCRAM-SHA-256 ----
    def _auth(self, password: str) -> None:
        nonce = base64.b64encode(secrets.token_bytes(18)).decode()
        first_bare = "n=,r=" + nonce
        while True:
            k, body = self._next()
            if k == b"E":
                raise self._err(body)
            if k != b"R":
                raise PGError("08P01", "unexpected message %r during authentication" % k)
            (code,) = struct.unpack(">I", body[:4])
            if code == 0:
                break
            if code == 10:      # AuthenticationSASL: the mechanisms
                if b"SCRAM-SHA-256" not in body[4:].split(b"\0"):
                    raise PGError("28000", "the server offers no SCRAM-SHA-256")
                init = ("n,," + first_bare).encode()
                self.sock.sendall(_msg(b"p", b"SCRAM-SHA-256\0" + struct.pack(">I", len(init)) + init))
            elif code == 11:    # server-first
                server_first = body[4:].decode()
                kv = dict(x.split("=", 1) for x in server_first.split(","))
                if not kv["r"].startswith(nonce):
                    raise PGError("28000", "the server's nonce does not extend ours")
                salt, it = base64.b64decode(kv["s"]), int(kv["i"])
                if it < 4096 or it > 10_000_000:
                    raise PGError("28000", "unreasonable iteration count")
                salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, it)
                ckey = hmac.new(salted, b"Client Key", "sha256").digest()
                skey = hashlib.sha256(ckey).digest()
                final_wo = "c=biws,r=" + kv["r"]
                auth_msg = (first_bare + "," + server_first + "," + final_wo).encode()
                proof = bytes(a ^ b for a, b in zip(ckey, hmac.new(skey, auth_msg, "sha256").digest()))
                self._expect_v = base64.b64encode(hmac.new(hmac.new(salted, b"Server Key", "sha256").digest(), auth_msg, "sha256").digest()).decode()
                if self._fault == "sig":
                    self._expect_v = ("B" if self._expect_v[0] == "A" else "A") + self._expect_v[1:]
                self.sock.sendall(_msg(b"p", (final_wo + ",p=" + base64.b64encode(proof).decode()).encode()))
            elif code == 12:    # server-final: the server proves it knows the verifier
                v = dict(x.split("=", 1) for x in body[4:].decode().split(",")).get("v", "")
                if not hmac.compare_digest(v, self._expect_v):
                    raise PGError("28000", "the server's signature is not valid")
            else:
                raise PGError("28000", "authentication method %d is not accepted (only SCRAM-SHA-256)" % code)
        while True:
            k, body = self._next()
            if k == b"E":
                raise self._err(body)
            if k == b"Z":
                return

    # ---- queries ----
    def query(self, sql: str) -> list[list[str | None]]:
        """Run one simple query; return the rows of the last result (text). Raises PGError on a server error (the session stays usable after the Z)."""
        self.sock.sendall(_msg(b"Q", sql.encode("utf-8") + b"\0"))
        rows: list[list[str | None]] = []
        err = None
        while True:
            k, body = self._next()
            if k == b"D":
                (n,) = struct.unpack(">H", body[:2])
                pos, row = 2, []
                for _ in range(n):
                    (ln,) = struct.unpack(">i", body[pos:pos + 4])
                    pos += 4
                    if ln < 0:
                        row.append(None)
                    else:
                        row.append(body[pos:pos + ln].decode("utf-8", "replace"))
                        pos += ln
                rows.append(row)
            elif k == b"E":
                err = self._err(body)
            elif k == b"Z":
                if err:
                    raise err
                return rows

    def query_params(self, sql: str, params: list) -> list[list[str | None]]:
        """Extended protocol with bound parameters (text format): the values never appear in the statement text, so another connection that reads the statement of this one
        (pg_stat_activity) sees `$1`, not a ticket. One unnamed statement, then Sync."""
        parse = b"\0" + sql.encode("utf-8") + b"\0" + struct.pack(">H", 0)
        bind = b"\0\0" + struct.pack(">H", 0) + struct.pack(">H", len(params))
        for p in params:
            if p is None:
                bind += struct.pack(">i", -1)
            else:
                b = str(p).replace("\0", "").encode("utf-8")
                bind += struct.pack(">i", len(b)) + b
        bind += struct.pack(">H", 0)
        self.sock.sendall(_msg(b"P", parse) + _msg(b"B", bind) + _msg(b"E", b"\0" + struct.pack(">I", 0)) + _msg(b"S", b""))
        rows: list[list[str | None]] = []
        err = None
        while True:
            k, body = self._next()
            if k == b"D":
                (n,) = struct.unpack(">H", body[:2])
                pos, row = 2, []
                for _ in range(n):
                    (ln,) = struct.unpack(">i", body[pos:pos + 4])
                    pos += 4
                    if ln < 0:
                        row.append(None)
                    else:
                        row.append(body[pos:pos + ln].decode("utf-8", "replace"))
                        pos += ln
                rows.append(row)
            elif k == b"E":
                err = self._err(body)
            elif k == b"Z":
                if err:
                    raise err
                return rows

    def close(self) -> None:
        try:
            self.sock.sendall(_msg(b"X", b""))
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


def lit(s: str) -> str:
    """A text literal for a simple query (standard_conforming_strings is on by default)."""
    return "'" + s.replace("\0", "").replace("'", "''") + "'"
