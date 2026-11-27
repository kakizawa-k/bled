# -*- coding: utf-8 -*-
"""proc.py -- 実行系の起こし方・止め方の共通部品 (置き場・待ち受けの確認・process の生死)。標準の library だけ。
置き場の root = 環境変数 BLED_RUN_ROOT (既定: 作業 dir の下の .bled_run)。bin = 組んだ実行 file・run = pid の file と log。"""
from __future__ import annotations

import os
import socket
import subprocess
import time
from pathlib import Path

ROOT = Path(os.environ.get("BLED_RUN_ROOT") or ".bled_run").resolve()
BIN = ROOT / "bin"
RUN = ROOT / "run"
def _allowed_ports():
    """Ports the tools may open (always on 127.0.0.1). Default 8720-8724; BLED_PORTS=LO-HI (at most 100 ports, 1024 and up) moves the range."""
    v = os.environ.get("BLED_PORTS", "").strip()
    if not v:
        return range(8720, 8725)
    try:
        lo, hi = (int(x) for x in v.split("-"))
        if 1024 <= lo <= hi <= 65535 and hi - lo < 100:
            return range(lo, hi + 1)
    except ValueError:
        pass
    raise SystemExit("BLED_PORTS=%r is not LO-HI (1024 or more, at most 100 ports); example: BLED_PORTS=8745-8749" % v)


ALLOWED_PORTS = _allowed_ports()           # the ports the tools may open: 8720-8724 unless BLED_PORTS says otherwise


def port_range_text():
    return "%d-%d (BLED_PORTS=LO-HI changes it)" % (ALLOWED_PORTS[0], ALLOWED_PORTS[-1])


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_port(port: int, up: bool = True, secs: float = 20.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < secs:
        if port_open(port) == up:
            return True
        time.sleep(0.15)
    return False


def pid_alive(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
    r = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return str(pid) in r.stdout
