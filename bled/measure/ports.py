"""ports.py -- hand out TCP ports to measurement workers without clashes, and keep a record of who holds which.

  p = allocate("worker-a", state_file, low=45000, high=45999)   # a free port, recorded for this owner
  release("worker-a", state_file)

Also remember that the operating system's temporary (client) ports are shared by every program on the machine:
opening new connections faster than about 50 per second for more than 30 seconds can use them all up and break
other people's measurements. Reuse connections.
"""
from __future__ import annotations

import json
import os
import socket
import time


def _free(port: int) -> bool:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def allocate(owner: str, state_file: str, low: int = 45000, high: int = 45999) -> int:
    """Return a port in [low, high] that is free now and not recorded for another owner. Same owner twice -> same port."""
    lock = state_file + ".lock"
    for _ in range(100):  # tiny lock file: whoever creates it first holds it
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL)
            os.close(fd)
            break
        except FileExistsError:
            time.sleep(0.05)
    else:
        raise TimeoutError("could not take the port lock")
    try:
        st = _load(state_file)
        if owner in st and _free(st[owner]):
            return st[owner]
        taken = {v for k, v in st.items() if k != owner}
        for port in range(low, high + 1):
            if port not in taken and _free(port):
                st[owner] = port
                with open(state_file, "w", encoding="utf-8") as f:
                    json.dump(st, f, indent=1)
                return port
        raise RuntimeError("no free port in range")
    finally:
        os.remove(lock)


def release(owner: str, state_file: str) -> None:
    st = _load(state_file)
    if st.pop(owner, None) is not None:
        with open(state_file, "w", encoding="utf-8") as f:
            json.dump(st, f, indent=1)
