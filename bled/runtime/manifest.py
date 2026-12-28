"""manifest.py -- 実行系に載せる口の一式を、manifest (環境変数 BLED_MANIFEST の JSON) から作る。
manifest = {"lib": "<lib の binary の path>", "mouths": [{"name": 名, "binary": "<口の binary の path>", "routes": [[method の符号, "<前置 (str)>", flags], ...]}]}
経路 = (method の符号, 経路 (bytes), 口の名前, flags)。flags bit1 = 前方一致。許可の表 = 口の binary の式の表 (予約の行を除く) から機械で作る (口が自分の表を書き換えても通らない)。"""
from __future__ import annotations

import json
import os
import struct
from pathlib import Path

PREFIX = 2
_M = None


def _load():
    global _M
    if _M is None:
        p = os.environ.get("BLED_MANIFEST")
        if not p:
            _M = dict(lib=None, mouths=[])
        else:
            _M = json.loads(Path(p).read_text(encoding="utf-8"))
    return _M


def binaries():
    return {m["name"]: Path(m["binary"]).read_bytes() for m in _load().get("mouths", [])}


def route_defs():
    out = []
    for m in _load().get("mouths", []):
        for meth, pre, flags in m["routes"]:
            out.append((meth, pre.encode() if isinstance(pre, str) else bytes(pre), m["name"], flags))
    out.sort(key=lambda r: (0 if not (r[3] & PREFIX) else 1, -len(r[1])))
    return out


def allow_defs():
    out = []
    for m in _load().get("mouths", []):
        b = Path(m["binary"]).read_bytes()
        nst = struct.unpack_from("<H", b, 6)[0]
        mid = struct.unpack_from("<I", b, 8)[0]
        for i in range(nst):
            no, na = struct.unpack_from("<HH", b, 56 + 4 * i)
            if no >= 0xEFFF:
                continue
            out.append((mid, no, na))
    return out


def headers():
    """要求の header の名前 (小文字・24 byte まで): 券 (REQ 1)・冪等の鍵 (REQ 3)。manifest の "headers" で決める。既定 = x-bled-ticket・x-bled-idem。"""
    h = _load().get("headers") or {}
    out = {}
    for k, default in (("ticket", "x-bled-ticket"), ("idem", "x-bled-idem")):
        v = str(h.get(k) or default)
        if not v or len(v) > 24 or v != v.lower() or not all(ch.isalnum() or ch == "-" for ch in v):
            raise ValueError("header の名前 %r は、小文字の英数と - で 24 byte まで" % v)
        out[k] = v.encode("ascii")
    if out["ticket"] == out["idem"]:
        raise ValueError("券と冪等の鍵の header の名前が同じ")
    return out


def lib_binary():
    p = _load().get("lib")
    return (Path(p).read_bytes(), None) if p else None


def mouth_objs():
    return {}
