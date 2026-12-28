# -*- coding: utf-8 -*-
"""proc.py -- 実行系の起こし方・止め方の共通部品 (置き場・待ち受けの確認・process の生死)。標準の library だけ。
置き場の root = 環境変数 BLED_RUN_ROOT (既定: 作業 dir の下の .bled_run)。bin = 組んだ実行 file・run = pid の file と log。"""
from __future__ import annotations

import os
import re
import socket
import time
from pathlib import Path

ROOT = Path(os.environ.get("BLED_RUN_ROOT") or ".bled_run").resolve()
BIN = ROOT / "bin"
RUN = ROOT / "run"


def set_root(path):
    global ROOT, BIN, RUN
    ROOT = Path(path).resolve()
    BIN, RUN = ROOT / "bin", ROOT / "run"


def check_tag(tag):
    if not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,63}", tag):
        raise ValueError("use a short runtime tag with letters, numbers, hyphens, dots or underscores")


def check_workers(workers):
    if not 1 <= workers <= 64:
        raise ValueError("use 1 to 64 workers")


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
    raise SystemExit("BLED_PORTS needs LO-HI (1024 or more, at most 100 ports). Try BLED_PORTS=8745-8749")


ALLOWED_PORTS = _allowed_ports()           # the ports the tools may open: 8720-8724 unless BLED_PORTS says otherwise


def port_range_text():
    return "%d-%d (BLED_PORTS=LO-HI changes it)" % (ALLOWED_PORTS[0], ALLOWED_PORTS[-1])


def bind_loopback(port: int) -> socket.socket:
    """Bind a local port without sending data or a probe to any other listener."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", port))
    except (OSError, OverflowError):
        sock.close()
        raise
    return sock


def port_available(port: int) -> bool:
    try:
        with bind_loopback(port):
            return True
    except (OSError, OverflowError):
        return False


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


def reap_on_exit(child):
    """Wait for our own child if this Python process outlives it.

    A separate CLI invocation can still stop the service by its checked PID.
    The waiting thread must not keep the command that started it alive.
    """
    import threading
    threading.Thread(target=child.wait, name="bled-wait-%d" % child.pid, daemon=True).start()


def pid_alive(pid: int) -> bool:
    from bled.runtime import osplat
    return osplat.P.alive(pid)
