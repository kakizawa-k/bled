"""Run a checked project locally with an in-memory signing key and a fixture server."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from bled.i18n import t
from bled import messages as M, project


def up(a):
    from bled.runtime import control
    if not control.supported():
        print(t("NOTRUN: `bled dev up` needs the machine-code runtime (Windows x64 or Linux x86-64). On this OS run one mouth at a time with `bled run` (reference runtime, fake database results).",
                "NOTRUN: `bled dev up` は機械語の実行系 (Windows x64 か Linux x86-64) を使う。この OS では、`bled run` (参照の実行系・偽の DB の返り) で 1 つずつ流す。"))
        return 2
    from bled.runtime import osplat, proc
    from bled.chain.onemap import mouth_id_of
    proc.check_workers(a.workers)
    if a.port == a.db_port:
        raise ValueError(t("choose distinct HTTP and database ports", "HTTP と DB には異なるポートを選ぶ"))
    for pt in (a.port, a.db_port):
        if pt not in proc.ALLOWED_PORTS:
            print(t("port %d is not allowed: use a port in %s", "port %d は許さない: 範囲は %s") % (pt, proc.port_range_text()), file=sys.stderr)
            return 2
    if not proc.port_available(a.port) or not proc.port_available(a.db_port):
        print(t("port %d or %d is already in use", "port %d か %d が使用中") % (a.port, a.db_port), file=sys.stderr)
        return 2
    src = Path(a.dir)
    dbp = (Path(a.db) if a.db else src / "dev.db.json").absolute()
    db = project.load_db(dbp)
    pf = proc.RUN / "devdb.pid"
    if pf.exists() or (proc.RUN / "mp_dev.pid").exists():
        raise ValueError(t("this run directory is in use. Run dev down first.",
                           "使用中の実行ディレクトリ。先に dev down を実行する。"))
    work = proc.ROOT / "dev"
    with tempfile.TemporaryDirectory(prefix="bled-dev-") as td:
        store = Path(td) / "store"
        (items, _, _), pub = project.trial(src, store)
        tables = {mouth_id_of(it["contract"]["id"]): it["exprno"] for it in items}
        project.operation_db(db, tables)
        trust = control.make_trust(work / "trust", pub, 1)
        exe, code, why = control.build(store, "dev", trust, dbport=a.db_port, devdb_routes=True)
    if exe is None:
        print(t("runtime build refused (%d): %s", "実行系を組めない (%d): %s") % (code, M.say(why)), file=sys.stderr)
        return 1
    table = work / "dev.exprno.json"
    table.write_text(json.dumps(tables), encoding="utf-8")
    proc.RUN.mkdir(parents=True, exist_ok=True)
    here = str(Path(__file__).resolve().parents[1])
    env = dict(os.environ, PYTHONPATH=here, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    cmd = [sys.executable, "-P", "-X", "utf8", "-B", "-m", "bled.devdb", "--port", str(a.db_port),
           "--db", str(dbp), "--operations", str(table)]
    with open(proc.RUN / "devdb.log", "wb") as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                             env=env, **osplat.P.detach_kw())
    try:
        pf.write_text(str(p.pid), encoding="utf-8")
        proc.reap_on_exit(p)
        if not proc.wait_port(a.db_port, True, 15) or p.poll() is not None:
            print(t("the fake database did not start", "偽の DB が起きない"), file=sys.stderr)
            down(a)
            return 1
        pid = control.start("dev", exe, a.port, workers=a.workers)
    except BaseException:
        if pf.exists():
            down(a)
        elif p.poll() is None and osplat.P.is_devdb(p.pid, table):
            osplat.P.kill(p.pid)
        raise
    print(t("up: runtime pid=%d on http://127.0.0.1:%d , fake database pid=%d on 127.0.0.1:%d , %d operation(s)",
            "起動: 実行系 pid=%d http://127.0.0.1:%d ・偽の DB pid=%d 127.0.0.1:%d ・操作 %d 個") % (pid, a.port, p.pid, a.db_port, len(items)))
    print(t("results of each expression come from %s (edit it, then `bled dev down` and `bled dev up` again)", "式の返りは %s から (替えたら `bled dev down`・`bled dev up` をやり直す)") % dbp)
    print(t("send the header X-Bled-Ticket (any value) and, for a key-guarded write, X-Bled-Idem", "要求には header X-Bled-Ticket (何でもよい) を付ける。冪等の鍵の要る書く操作には X-Bled-Idem も"))
    return 0


def down(a):
    from bled.runtime import control, proc
    out = []
    if not control.supported():
        print(t("NOTRUN: `bled dev down` has nothing to stop on this OS (`bled dev up` runs on Windows x64 and Linux x86-64 only)", "NOTRUN: この OS では `bled dev up` が流れないので、`bled dev down` が止める物は無い"))
        return 2
    out.append(control.stop("dev"))
    pf = proc.RUN / "devdb.pid"
    if pf.exists():
        pid = int(pf.read_text(encoding="utf-8").strip() or 0)
        from bled.runtime import osplat
        if pid > 0 and proc.pid_alive(pid):
            if not osplat.P.is_devdb(pid, proc.ROOT / "dev" / "dev.exprno.json"):
                raise ValueError(t("PID does not match this run. No signal sent.",
                                   "この起動先と PID が合わない。停止信号は送っていない。"))
            osplat.P.kill(pid)
            out.append("devdb pid=%d" % pid)
        pf.unlink(missing_ok=True)
    print(t("down: ", "停止: ") + "; ".join(out))
    return 0
