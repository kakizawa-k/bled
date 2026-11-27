"""launcher.py -- 機械語の親 (bin\bled_parent_<tag>.exe) を起こす・止める・pid を読む。試験の道具 (Python)。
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
from bled.runtime.proc import RUN, BIN, port_open, pid_alive
from bled.runtime import rtparent


def logpath(tag):
    return RUN / ('mp_%s.log' % tag)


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
    pf = RUN / ('mp_%s.pid' % tag)
    if not pf.exists():
        return None
    workers, spawned, exits, fails = parse_log(tag)
    n = len(workers)
    return {'sup': int(pf.read_text()), 'workers': workers, 'restarts': max(0, spawned - n), 'exits': exits, 'fails': fails, 'port': int(pf.with_suffix('.port').read_text()) if pf.with_suffix('.port').exists() else None, 'kind': 'machine'}


def start(workers=8, port=8473, exe=None, tag='main', mut='', kill_on_close=False, mem_mb=256, wait=15, restart_ms=50, quiet=False):
    exe = os.path.abspath(exe or str(BIN / 'bled_rt.exe'))
    RUN.mkdir(parents=True, exist_ok=True)
    BIN.mkdir(parents=True, exist_ok=True)
    if port_open(port):
        raise SystemExit(t('port %d is already listening (not starting)', 'port %d は既に待ち受けている (起こさない)') % port)
    muts = [m for m in mut.split(',') if m]
    if kill_on_close:
        muts.append('killjob')
    pexe = str(BIN / ('bled_parent_%s.exe' % tag))
    info = rtparent.build_parent(pexe, exe, workers=workers, port=port, mem_mb=mem_mb, mut=muts, restart_ms=restart_ms)
    for ext in ('.pid', '.port'):
        (RUN / ('mp_%s%s' % (tag, ext))).unlink(missing_ok=True)
    logpath(tag).unlink(missing_ok=True)
    out = open(logpath(tag), 'ab')
    p = subprocess.Popen([pexe], stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=0x00000008 | 0x00000200 | 0x08000000, close_fds=True)
    out.close()
    (RUN / ('mp_%s.pid' % tag)).write_text(str(p.pid))
    (RUN / ('mp_%s.port' % tag)).write_text(str(port))
    t0 = time.time()
    while time.time() - t0 < wait:
        if port_open(port):
            w, sp, ex, fl = parse_log(tag)
            if len(w) >= workers:
                time.sleep(0.2)
                return p.pid
        if p.poll() is not None:
            raise SystemExit(t('the parent ended: exit code %s log=%r', '親が終わった: 終了コード %s log=%r') % (p.returncode, logpath(tag).read_text(errors='replace')[-300:]))
        time.sleep(0.05)
    raise SystemExit(t('the runtime does not listen (parent pid %d): see its log in the run directory', '待ち受けが開かない (親 pid %d)') % p.pid)


def _image_ok(pid):
    """止めてよいのは、command line の実行 file の path が、この dir の bin の下の物だけ (名前だけでは止めない。)"""
    r = subprocess.run(['powershell', '-NoProfile', '-Command', "(Get-CimInstance Win32_Process -Filter 'ProcessId=%d').CommandLine" % pid], capture_output=True, text=True, errors='replace', timeout=30)
    bs = chr(92)
    p = (r.stdout or '').strip().lower().replace('/', bs)
    return bool(p) and str(BIN).lower().replace('/', bs) in p


def _sweep(tag):
    """親を止めた後に生まれた働き手 (log に S が残らなかった物) の取りこぼしを、この tag の実行 file (bin/bled_rt_<tag>.exe) を command line に持つ process だけ、pid で止める"""
    out = []
    bs = chr(92)
    key = str(BIN / ('bled_rt_%s.exe' % tag)).lower().replace('/', bs)
    for _ in range(3):
        r = subprocess.run(['powershell', '-NoProfile', '-Command', "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId);;$($_.CommandLine)\" }"], capture_output=True, text=True, errors='replace', timeout=30)
        pids = []
        for ln in (r.stdout or '').splitlines():
            if ';;' in ln:
                a, b = ln.split(';;', 1)
                if key in b.lower().replace('/', bs):
                    pids.append(int(a))
        if not pids:
            break
        for pid in pids:
            subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
            out.append(t('leftover pid=%d', '取りこぼし pid=%d') % pid)
        time.sleep(0.2)
    return out


def stop(tag='main'):
    d = pids(tag)
    if not d:
        return t('%s: no pid file (nothing to stop)', '%s: pid file なし') % tag
    msgs = []
    # 親を先に止める (起こし直されないように)・次に働き手 (log の pid の中で、今も生きていて image が bled_ の物だけ)
    allw = set(d['workers'].values())
    f = logpath(tag)
    if f.exists():
        for ln in f.read_text(errors='replace').splitlines():
            m = re.match(r'^S\d+ (\d+)$', ln)
            if m:
                allw.add(int(m.group(1)))
    for who, pid in [(t('parent', '親'), d['sup'])] + [(t('worker', '働き手'), p) for p in sorted(allw)]:
        if pid_alive(pid) and _image_ok(pid):
            subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
            msgs.append('%s pid=%d' % (who, pid))
    t0 = time.time()
    while time.time() - t0 < 8 and (port_open(d.get('port') or 0) or any(pid_alive(p) for p in allw) or pid_alive(d['sup'])):
        time.sleep(0.05)
    msgs += _sweep(tag)
    for ext in ('.pid', '.port'):
        (RUN / ('mp_%s%s' % (tag, ext))).unlink(missing_ok=True)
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
