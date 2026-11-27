"""memwatch.py -- watch the machine's free memory while several measurements run, and raise a flag file before it runs out.

  python -m bled.measure memwatch --flag /path/to/work/PRESSURE --warn-gb 4        (runs until stopped)
  python -m bled.measure memwatch --once                                           (one reading, exit 1 under pressure)

The flag path comes from --flag, else from the environment variable BLED_WORK_FLAG, else ./PRESSURE.
Rule for every measurement script: before starting a new process, and about every 10 minutes, call `under_pressure()`;
while it is true, start nothing new and wait for what is running to finish.

This watcher only writes the flag and a log. It does not stop processes: stop only your own, by pid
(`memcap.stop_own`), and give every child a cap (`memcap.run_capped`).
"""
from __future__ import annotations

import argparse
import os
import sys
import time


def readings() -> dict:
    """{'avail_gb': free physical memory, 'commit_free_gb': room left to commit (None when unknown)}"""
    g = 1024.0 ** 3
    if os.name == "nt":
        import ctypes

        class S(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
        s = S()
        s.dwLength = ctypes.sizeof(s)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return {"avail_gb": s.ullAvailPhys / g, "commit_free_gb": s.ullAvailPageFile / g}
    try:
        m = {}
        with open("/proc/meminfo") as f:
            for ln in f:
                k, v = ln.split(":", 1)
                m[k] = int(v.split()[0]) * 1024
        cf = (m["CommitLimit"] - m["Committed_AS"]) / g if "CommitLimit" in m and "Committed_AS" in m else None
        return {"avail_gb": m.get("MemAvailable", m.get("MemFree", 0)) / g, "commit_free_gb": cf}
    except OSError:
        pass
    try:
        pages = os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        return {"avail_gb": pages / g, "commit_free_gb": None}
    except (ValueError, OSError, AttributeError):
        return {"avail_gb": float("inf"), "commit_free_gb": None}


def flag_path(flag: str | None = None) -> str:
    return flag or os.environ.get("BLED_WORK_FLAG") or os.path.join(os.getcwd(), "PRESSURE")


def under_pressure(flag: str | None = None) -> bool:
    """True while the flag file exists. Call this before starting any new process."""
    return os.path.exists(flag_path(flag))


def pressed(r: dict, warn_gb: float) -> bool:
    return r["avail_gb"] < warn_gb or (r["commit_free_gb"] is not None and r["commit_free_gb"] < warn_gb * 2)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="bled.measure memwatch")
    p.add_argument("--flag", default="")
    p.add_argument("--log", default="", help="log file (default: next to the flag)")
    p.add_argument("--warn-gb", type=float, default=4.0, help="pressure when free memory < this, or room to commit < 2x this")
    p.add_argument("--interval", type=float, default=15.0)
    p.add_argument("--once", action="store_true")
    a = p.parse_args(argv)
    flag = flag_path(a.flag)
    log = a.log or flag + ".log"
    n = 0
    while True:
        r = readings()
        hot = pressed(r, a.warn_gb)
        if hot:
            with open(flag, "w") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + repr(r) + "\n")
        elif os.path.exists(flag):
            os.remove(flag)
        if a.once:
            print(("PRESSURE " if hot else "OK ") + repr(r))
            return 1 if hot else 0
        if hot or n % 4 == 0:  # one line a minute, one per interval while pressed
            with open(log, "a") as f:
                f.write(time.strftime("%m-%d %H:%M:%S ") + ("PRESSURE " if hot else "ok ") + repr(r) + "\n")
        n += 1
        time.sleep(a.interval)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
