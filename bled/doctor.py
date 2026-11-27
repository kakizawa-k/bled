# -*- coding: utf-8 -*-
"""doctor.py -- `python -m bled doctor`: one screen that says what this machine can and cannot run.
It only looks (imports, PATH, ports are not opened). Exit code: 0 = everything needed is there, 1 = a required item is missing."""
from __future__ import annotations

import os
import platform
import shutil
import sys

from bled.i18n import t


def _port_free(port):
    import socket
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def checks():
    """[(level, label, detail, fix)]: level = OK / WARN / MISSING (MISSING = a required item)."""
    out = []
    v = sys.version_info
    out.append(("OK" if v >= (3, 12) else "MISSING", "Python", platform.python_version(),
                "" if v >= (3, 12) else t("Bled needs Python 3.12 or newer: install it and run `python -m bled doctor` again", "Python 3.12 以上が要る")))
    out.append(("OK", "OS", "%s (%s)" % (platform.platform(), platform.machine()), ""))
    try:
        import cryptography  # noqa: F401
        out.append(("OK", "signing library", "cryptography %s (fast signing)" % getattr(cryptography, "__version__", "?"), ""))
    except ImportError:
        out.append(("OK", "signing library", t("not installed: the built-in Ed25519 is used (slower, same result)", "無い: 内蔵の Ed25519 で押す (遅い・結果は同じ)"),
                    t("optional: `pip install cryptography` makes `seal sign` faster", "")))
    from bled.runtime import control
    ok = control.supported()
    out.append(("OK" if ok else "WARN", "machine-code runtime",
                t("available (Windows x64)", "使える (Windows x64)") if ok else t("not available on this OS: `bled run` (reference runtime) works instead", "この OS では使えない: 代わりに `bled run` (参照の実行系)"),
                ""))
    out.append(("OK", "reference runtime", t("available (any OS, no database needed)", "使える (どの OS でも・DB 不要)"), ""))
    for tool in ("psql", "pg_ctl"):
        p = shutil.which(tool)
        out.append(("OK" if p else "WARN", "PostgreSQL client: " + tool, p or t("not found on PATH", "PATH に無い"),
                    "" if p else t("only `bled guard` against a real database needs it", "実 DB に `bled guard` を流す時だけ要る")))
    if ok:
        from bled.cli import _env_port
        from bled.runtime import proc
        ports = (_env_port("BLED_PORT", 8720), _env_port("BLED_DB_PORT", 8723))
        busy = [str(p) for p in ports if not _port_free(p)]
        out.append(("OK" if not busy else "WARN", "ports %d, %d (dev up; allowed %s)" % (ports + (proc.port_range_text().split(" ")[0],)),
                    t("free", "空き") if not busy else t("in use: %s", "使用中: %s") % ", ".join(busy),
                    "" if not busy else t("stop what uses them, or choose others: `bled dev up --port N --db-port M` or the env BLED_PORT, BLED_DB_PORT", "使っている物を止めるか、--port・--db-port を変える")))
    out.append(("OK", "message language",
                t("English (BLED_LANG=ja for Japanese)", "日本語 (BLED_LANG=ja)"), ""))
    return out


def run():
    rows = checks()
    print(t("bled doctor", "bled doctor"))
    w = max(len(r[1]) for r in rows)
    for lvl, label, detail, fix in rows:
        print("  %-7s %-*s  %s" % (lvl, w, label, detail))
        if fix:
            print("  %-7s %-*s  -> %s" % ("", w, "", fix))
    miss = [r for r in rows if r[0] == "MISSING"]
    warn = [r for r in rows if r[0] == "WARN"]
    print(t("%d required item(s) missing, %d optional item(s) unavailable", "足りない必須 %d 件・使えない任意 %d 件") % (len(miss), len(warn)))
    return 1 if miss else 0
