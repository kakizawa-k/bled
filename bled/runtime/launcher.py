"""launcher.py -- 機械語の親 (bin/bled_parent_<tag>[.exe]) を起こす・止める・pid を読む。試験の道具 (Python)。
親は標準出力に S<番号> <pid> (起こした)・X<番号> <pid> <終了コード> (終わった)・F<番号> (起こせない) を 1 行ずつ書く。この log を読めば、働き手の今の pid が分かる。
起こした後の実行系 (親 + 働き手) の側に Python の process は無い (Python は起こすだけ・すぐ手を離す)。"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
from bled.i18n import t
from bled.runtime import proc
from bled.runtime.proc import port_open, pid_alive
from bled.runtime import osplat


def logpath(tag):
    proc.check_tag(tag)
    return proc.RUN / ('mp_%s.log' % tag)


def parse_log(tag):
    """log から {番号: 今の pid}・起こし直した回数・F の数・終わった数 を読む"""
    f = logpath(tag)
    workers, spawned, exits, fails = {}, 0, 0, 0
    if f.exists():
        for ln in f.read_text(errors='replace').splitlines():
            m = re.match(r'^S(\d+) (\d+)$', ln)
            if m:
                workers[m.group(1)] = int(m.group(2))
                spawned += 1
                continue
            if re.match(r'^X(\d+) (\d+) (\d+)$', ln):
                exits += 1
            elif re.match(r'^F(\d+)', ln):
                fails += 1
    return workers, spawned, exits, fails


def pids(tag):
    proc.check_tag(tag)
    pf = proc.RUN / ('mp_%s.pid' % tag)
    if not pf.exists():
        return None
    workers, spawned, exits, fails = parse_log(tag)
    n = len(workers)
    return {'sup': int(pf.read_text()), 'workers': workers, 'restarts': max(0, spawned - n), 'exits': exits, 'fails': fails, 'port': int(pf.with_suffix('.port').read_text()) if pf.with_suffix('.port').exists() else None, 'kind': 'machine'}


def start(workers=8, port=8473, exe=None, tag='main', mut='', kill_on_close=False, mem_mb=256, wait=15, restart_ms=50, quiet=False):
    proc.check_tag(tag)
    proc.check_workers(workers)
    if port not in proc.ALLOWED_PORTS:
        raise ValueError("port outside " + proc.port_range_text())
    exe = os.path.abspath(exe or str(proc.BIN / osplat.P.exe('bled_rt')))
    if not os.path.isfile(exe):
        raise ValueError(t("runtime not built: %s", "実行系がまだ無い: %s") % exe)
    if (proc.RUN / ("mp_%s.pid" % tag)).exists():
        raise ValueError(t("runtime tag already in use. Stop it first: %s", "使用中のタグ。先に止める: %s") % tag)
    proc.RUN.mkdir(parents=True, exist_ok=True)
    proc.BIN.mkdir(parents=True, exist_ok=True)
    if not proc.port_available(port):
        raise ValueError(t('port %d is already listening (not starting)', 'port %d は既に待ち受けている (起こさない)') % port)
    muts = [m for m in mut.split(',') if m]
    if kill_on_close:
        muts.append('killjob')
    muts = osplat.P.parent_muts(muts)              # Linux の親は killpar (PR_SET_PDEATHSIG) の名で知っている
    pexe = str(proc.BIN / osplat.P.exe('bled_parent_%s' % tag))
    info = osplat.P.parent.build_parent(pexe, exe, workers=workers, port=port, mem_mb=mem_mb, mut=muts, restart_ms=restart_ms)
    for ext in ('.pid', '.port'):
        (proc.RUN / ('mp_%s%s' % (tag, ext))).unlink(missing_ok=True)
    logpath(tag).unlink(missing_ok=True)
    with open(logpath(tag), 'ab') as out:
        p = subprocess.Popen([pexe], stdin=subprocess.DEVNULL, stdout=out, stderr=out, close_fds=True, **osplat.P.detach_kw())
    (proc.RUN / ('mp_%s.pid' % tag)).write_text(str(p.pid))
    (proc.RUN / ('mp_%s.port' % tag)).write_text(str(port))
    proc.reap_on_exit(p)
    t0 = time.time()
    while time.time() - t0 < wait:
        if port_open(port):
            w, sp, ex, fl = parse_log(tag)
            if len(w) >= workers:
                time.sleep(0.2)
                return p.pid
        if p.poll() is not None:
            stop(tag)
            raise ValueError(t('the parent ended: exit code %s log=%r', '親が終わった: 終了コード %s log=%r') % (p.returncode, logpath(tag).read_text(errors='replace')[-300:]))
        time.sleep(0.05)
    stop(tag)
    raise ValueError(t('the runtime does not listen (parent pid %d): see its log in the run directory', '待ち受けが開かない (親 pid %d)') % p.pid)


def _image_ok(pid, tag, parent=False):
    stem = ('bled_parent_' if parent else 'bled_rt_') + tag
    return osplat.P.is_image(pid, proc.BIN / osplat.P.exe(stem))


def _sweep(tag):
    """親を止めた後に生まれた働き手 (log に S が残らなかった物) の取りこぼしを、この tag の実行 file (bin/bled_rt_<tag>.exe) を command line に持つ process だけ、pid で止める"""
    out = []
    key = osplat.P.norm(proc.BIN / osplat.P.exe('bled_rt_%s' % tag))
    for _ in range(3):
        pids = [pid for pid, cl in osplat.P.procs()
                if osplat.P.norm(cl).strip('"') == key and _image_ok(pid, tag)]
        if not pids:
            break
        for pid in pids:
            osplat.P.kill(pid)
            out.append(t('leftover pid=%d', '取りこぼし pid=%d') % pid)
        time.sleep(0.2)
    return out


def stop(tag='main'):
    d = pids(tag)
    if not d:
        return t('%s: no pid file (nothing to stop)', '%s: pid file なし') % tag
    msgs = []
    if d["sup"] <= 0:
        raise ValueError("invalid supervisor PID")
    if pid_alive(d["sup"]) and not _image_ok(d["sup"], tag, parent=True) and pid_alive(d["sup"]):
        raise ValueError(t("Supervisor PID does not match this run. No signal sent.",
                           "この起動先と親の PID が合わない。停止信号は送っていない。"))
    # 親を先に止める (起こし直されないように)・次に働き手 (log の pid の中で、今も生きていて image が bled_ の物だけ)
    # The supervisor records each exit before restarting that slot. Avoid probing
    # old PIDs that may have been reassigned. The image checks and final sweep
    # below also cover children that were still starting when the log was read.
    pending = set(d['workers'].items())
    f = logpath(tag)
    if f.exists():
        for ln in f.read_text(errors='replace').splitlines():
            m = re.fullmatch(r'S(\d+) (\d+)', ln)
            if m:
                pending.add((m.group(1), int(m.group(2))))
                continue
            m = re.fullmatch(r'X(\d+) (\d+) \d+', ln)
            if m:
                pending.discard((m.group(1), int(m.group(2))))
    allw = {pid for _, pid in pending}
    for who, pid in [(t('parent', '親'), d['sup'])] + [(t('worker', '働き手'), p) for p in sorted(allw)]:
        if pid_alive(pid) and _image_ok(pid, tag, parent=pid == d["sup"]):
            osplat.P.kill(pid)
            msgs.append('%s pid=%d' % (who, pid))
    t0 = time.time()
    while time.time() - t0 < 8 and (port_open(d.get('port') or 0) or any(pid_alive(p) for p in allw) or pid_alive(d['sup'])):
        time.sleep(0.05)
    msgs += _sweep(tag)
    if ((pid_alive(d["sup"]) and _image_ok(d["sup"], tag, parent=True))
            or any(pid_alive(pid) and _image_ok(pid, tag) for pid in allw)):
        raise ValueError(t("a runtime process is still running. The PID file has been kept.",
                           "実行系がまだ動いているため PID ファイルを保持した。"))
    for ext in ('.pid', '.port'):
        (proc.RUN / ('mp_%s%s' % (tag, ext))).unlink(missing_ok=True)
    return t('%s: stopped (%s)', '%s: 止めた (%s)') % (tag, ', '.join(msgs) or t('nothing left', '何も残っていない'))


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['start', 'stop'])
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--port', type=int, default=8391)
    ap.add_argument('--tag', default='main')
    ap.add_argument('--exe', default=None)
    a = ap.parse_args()
    if a.cmd == 'start':
        print('親 pid=%d' % start(a.workers, a.port, a.exe, a.tag))
    else:
        print(stop(a.tag))
