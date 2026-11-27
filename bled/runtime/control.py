# -*- coding: utf-8 -*-
"""control.py -- 実行系を、組む・起こす・止める (Windows x64 だけ)。DB は要らない。
build: 判と束 (store の SEAL.bin・BUNDLE.bin・BUNDLE.json・lib.blex) から、判を確かめる機械語入りの実行 file を組む。
       組む前に、判を OpenSSL 相当の独立の実装 (bled.seal) でも確かめ、落ちたら作らない (終了コード 31・33・34・35)。
start/stop: 親 (機械語) を起こす。止めるのは、pid の file の pid のうち、command line が自分の bin の下の実行 file の物だけ (名前では止めない)。"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from bled.runtime import proc

WINDOWS = os.name == "nt"
SEAL_CODES = (31, 33, 34, 35, 36)


def supported():
    import platform
    return WINDOWS and sys.maxsize > 2 ** 32 and platform.machine().lower() in ("amd64", "x86_64")     # a native ARM64 Python cannot run the x64 executables it builds


def make_trust(trust_dir, pub, floor):
    """信頼の根 (公開鍵と床) を置く dir を作る。build が、公開鍵を実行 file に埋め、床を code に入れる。"""
    d = Path(trust_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "seal.pub").write_bytes(pub)
    (d / "FLOOR").write_text(str(int(floor)), encoding="utf-8")
    return d


def build(store, tag, trust_dir, no_hostcheck=False, dbport=6475, headers=None):
    """戻り = (実行 file の Path か None, 終了コード, 文)。終了コード: 0 = 組んだ / 31・33・34・35・36 = 判か store の確かめに落ちて組まない / 2 = ほか。
    最初に store の全部の封 (bled.seal.seal.verify_store) を通す。封の外の file (BUNDLE.json など) からは、何も読まない: 許可の表の位置は、封が覆う束の中から読む。
    実行 file は、起きる時に、自分で判を確かめる (no_hostcheck は、組む側の先の確かめだけを外す試験用の引数で、実行 file の確かめは外れない)。"""
    from bled.seal import seal as SEAL
    store = Path(store)
    try:
        pub = (Path(trust_dir) / "seal.pub").read_bytes()
        floor = int((Path(trust_dir) / "FLOOR").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None, 2, "the trust directory %s has no readable seal.pub and FLOOR" % trust_dir
    if not no_hostcheck:
        code, why = SEAL.verify_store(store, pub, floor)
        if code:
            return None, code, why
    seal = store / "SEAL.bin"
    if not seal.exists():
        seal = store / "NO_SEAL.bin"                   # 判が無い: 空の file を渡す (確かめが 31 で落ちる)
        seal.write_bytes(b"")
    proc.BIN.mkdir(parents=True, exist_ok=True)
    work = proc.ROOT / "work" / tag
    work.mkdir(parents=True, exist_ok=True)
    mf = work / "manifest.json"
    mf.write_text(json.dumps(dict(lib=str(store / "lib.blex"), seal=str(seal), bundle=str(store / "BUNDLE.bin"), headers=headers or {})), encoding="utf-8")
    exe = proc.BIN / ("bled_rt_%s.exe" % tag)
    here = str(Path(__file__).resolve().parents[2])
    env = dict(os.environ, BLED_MANIFEST=str(mf), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
               PYTHONPATH=here + os.pathsep + os.environ.get("PYTHONPATH", ""))
    code = ("import json; from bled.runtime import rtnet; i = rtnet.build_exe(r'%s', dbname=b'bled', dbport=%d, dbuser=b'bled_port', trust_dir=r'%s', hostcheck=%r); print('BUILT')"
            % (exe, int(dbport), str(trust_dir), not no_hostcheck))
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=240)
    if r.returncode:
        err = (r.stderr or r.stdout).strip()
        m = re.search(r"build しない\): (\d+) (.*)", err)
        if m and int(m.group(1)) in SEAL_CODES:
            return None, int(m.group(1)), m.group(2).strip()
        return None, 2, (err.splitlines() or ["?"])[-1][:300]
    return exe, 0, ""


def start(tag, exe, port, workers=2):
    from bled.runtime import launcher
    if port not in proc.ALLOWED_PORTS:
        raise SystemExit("port %d is not allowed: use a port in %s" % (port, proc.port_range_text()))
    return launcher.start(workers=workers, port=port, exe=str(exe), tag=tag, wait=10, quiet=True)


def stop(tag):
    from bled.runtime import launcher
    return launcher.stop(tag)


def worker_exit_codes(tag):
    """起こした親の log (X 行 = 終了した働き手) から、働き手の終了コードの集合。"""
    log = proc.RUN / ("mp_%s.log" % tag)
    if not log.exists():
        return []
    return sorted(set(int(m.group(1)) for m in re.finditer(r"^X\d+ \d+ (\d+)$", log.read_text(errors="replace"), re.M)))


def leftover_pids():
    """この実行系の bin の下の実行 file を command line に持つ process の pid (止めた後に残っていないかを見る)。名前では探さず、path で見る。"""
    key = str(proc.BIN).lower().replace("/", "\\")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId);;$($_.CommandLine)\" }"],
                       capture_output=True, text=True, errors="replace", timeout=60)
    out = []
    for ln in (r.stdout or "").splitlines():
        if ";;" in ln:
            a, b = ln.split(";;", 1)
            if key in b.lower().replace("/", "\\") and a.strip().isdigit():
                out.append(int(a))
    return out
