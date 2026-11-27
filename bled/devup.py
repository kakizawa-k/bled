# -*- coding: utf-8 -*-
"""devup.py -- `bled dev up <dir>` / `bled dev down`: 契約と流れの dir を、偽の DB (bled.devdb) + 機械語の実行系 (Windows x64) で、手元に立ち上げる。
流れ: 口を出す (式の番号は、操作ごとに重ならない様にずらす) → 検査を通して store → 鍵を作って判を押す → 実行系を組む (DB の port を埋める) → 偽の DB を起こす → 実行系を起こす。
止める = 起こした pid の file と command line を確かめてから、pid で止める (名前では止めない)。置き場 (--out) の下に、dev (鍵・store)・bin・run ができる。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from bled.i18n import t
from bled import messages as M


def _load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _cmdline(pid):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Process -Filter 'ProcessId=%d').CommandLine" % pid], capture_output=True, text=True, errors="replace", timeout=60)
    return (r.stdout or "").strip()


def up(a):
    from bled.runtime import control
    if not control.supported():
        print(t("NOTRUN: `bled dev up` needs the machine-code runtime (Windows x64). On this OS run one mouth at a time with `bled run` (reference runtime, fake database results).",
                "NOTRUN: `bled dev up` は機械語の実行系 (Windows x64) を使う。この OS では、`bled run` (参照の実行系・偽の DB の返り) で 1 つずつ流す。"))
        return 2
    from bled.runtime import proc
    from bled.chain import chain as C
    from bled.emit import emit as E
    from bled.lib import build as LB
    from bled.seal import seal as S
    for pt in (a.port, a.db_port):
        if pt not in proc.ALLOWED_PORTS:
            print(t("port %d is not allowed: use a port in %s", "port %d は許さない: 範囲は %s") % (pt, proc.port_range_text()), file=sys.stderr)
            return 2
    if proc.port_open(a.port) or proc.port_open(a.db_port):
        print(t("port %d or %d is already in use", "port %d か %d が使用中") % (a.port, a.db_port), file=sys.stderr)
        return 2
    src = Path(a.dir)
    root = proc.ROOT
    ctx = C.Ctx()
    items, exprno_all = [], {}
    for i, cp in enumerate(sorted(src.glob("*.contract.json"))):
        stem = cp.name[:-len(".contract.json")]
        c, f = _load(cp), _load(src / (stem + ".flow.json"))
        no = {e["key"]: 10000 + 100 * i + e["slot"] - 1 for e in c["exprs"]}      # 操作ごとに式の番号が重ならない様にずらす (偽の DB は番号で答える)
        raw, names = E.emit(c, f, no)
        items.append(dict(op=c["id"], contract=c, figure=f, raw=raw, names=names, exprno=no))
        for k, v in no.items():
            exprno_all.setdefault(k, []).append(v)
    if not items:
        print(t("no *.contract.json in %s", "%s に *.contract.json が無い") % src, file=sys.stderr)
        return 2
    lib, _names = LB.build()
    work = root / "dev"
    store = work / "store"
    store.mkdir(parents=True, exist_ok=True)
    figs = src / "figures"
    r = C.build_store(items, store, ctx, lib, whole_cmd=str(figs) if figs.is_dir() else None)
    if not r["ok"] or r["rejected"]:
        print(t("checks refused: %s", "検査が通らない: %s") % (M.say(str([(op, [M.localize_stage(m)[:120] for _n, _s, m in bad[:2]]) for op, bad in r["rejected"][:2]] or r["whole"])), ), file=sys.stderr)
        return 1
    (work / "keys").mkdir(exist_ok=True)
    if not (work / "keys" / "seal.priv").exists():
        S.gen_keypair(work / "keys", work / "keys")
    res = S.sign_store(store, 1, 1, work / "keys" / "seal.priv", ctx=ctx)
    if not res["ok"]:
        print(t("not sealed: %s", "判を押せない: %s") % M.say(res["why"]), file=sys.stderr)
        return 1
    trust = control.make_trust(work / "trust", (work / "keys" / "seal.pub").read_bytes(), 1)
    exe, code, why = control.build(store, "dev", trust, dbport=a.db_port)
    if exe is None:
        print(t("runtime build refused (%d): %s", "実行系を組めない (%d): %s") % (code, M.say(why)), file=sys.stderr)
        return 1
    dbp = Path(a.db) if a.db else (src / "dev.db.json")
    db_file = work / "dev.db.json"
    db_file.write_text(json.dumps(_load(dbp) if dbp.is_file() else {}), encoding="utf-8")
    en_file = work / "dev.exprno.json"
    en_file.write_text(json.dumps(exprno_all), encoding="utf-8")
    proc.RUN.mkdir(parents=True, exist_ok=True)
    log = open(proc.RUN / "devdb.log", "wb")
    here = str(Path(__file__).resolve().parents[1])
    env = dict(os.environ, PYTHONPATH=here + os.pathsep + os.environ.get("PYTHONPATH", ""), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.Popen([sys.executable, "-X", "utf8", "-B", "-m", "bled.devdb", "--port", str(a.db_port), "--db", str(db_file), "--exprno", str(en_file)],
                         stdout=log, stderr=subprocess.STDOUT, env=env)
    (proc.RUN / "devdb.pid").write_text(str(p.pid), encoding="utf-8")
    if not proc.wait_port(a.db_port, True, 15):
        down(a)
        print(t("the fake database did not start", "偽の DB が起きない"), file=sys.stderr)
        return 1
    pid = control.start("dev", exe, a.port, workers=a.workers)
    print(t("up: runtime pid=%d on http://127.0.0.1:%d , fake database pid=%d on 127.0.0.1:%d , %d operation(s)",
            "起動: 実行系 pid=%d http://127.0.0.1:%d ・偽の DB pid=%d 127.0.0.1:%d ・操作 %d 個") % (pid, a.port, p.pid, a.db_port, len(items)))
    print(t("results of each expression come from %s (edit it, then `bled dev down` and `bled dev up` again)", "式の返りは %s から (替えたら `bled dev down`・`bled dev up` をやり直す)") % db_file)
    print(t("send the header X-Bled-Ticket (any value) and, for a key-guarded write, X-Bled-Idem", "要求には header X-Bled-Ticket (何でもよい) を付ける。冪等の鍵の要る書く操作には X-Bled-Idem も"))
    return 0


def down(a):
    from bled.runtime import control, proc
    out = []
    if not control.supported():
        print(t("NOTRUN: `bled dev down` has nothing to stop on this OS (`bled dev up` runs on Windows x64 only)", "NOTRUN: この OS では `bled dev up` が流れないので、`bled dev down` が止める物は無い"))
        return 2
    if control.supported():
        out.append(control.stop("dev"))
    pf = proc.RUN / "devdb.pid"
    if pf.exists():
        pid = int(pf.read_text(encoding="utf-8").strip() or 0)
        if pid and proc.pid_alive(pid) and "bled.devdb" in _cmdline(pid):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
            out.append("devdb pid=%d" % pid)
        pf.unlink(missing_ok=True)
    print(t("down: ", "停止: ") + "; ".join(out))
    return 0
