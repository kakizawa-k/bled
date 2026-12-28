# -*- coding: utf-8 -*-
"""osplat.py -- 道具の側 (Python) の、OS で違う事を 1 か所に集めた物。ほかの file は `osplat.P` (今の OS) か `osplat.Plat('<名>')` だけを見る。
名: 'windows' (Windows x64)・'linux' (Linux x86-64)・'other'。
RUNNABLE lists platforms with a native supervisor and workers."""
from __future__ import annotations

import csv
import ntpath
import os
import re
import platform
import signal
import subprocess
import sys

SEAL_CODES = (31, 33, 34, 35, 36)                 # 判の確かめに落ちた (働き手が立たない)。seal_asm.py と bled.seal が返す番号
# 囲い (Linux の lxsb.py: no_new_privs・資源の上限・Landlock の ruleset/規則/掛け・seccomp・ll_strict) の終了コード。判の SEAL_CODES と重ならない様に 41〜47。
# lxsb.py はこの表から終了の label を組む (表はここの 1 か所)。
SANDBOX_CODES = (41, 42, 43, 44, 45, 46, 47)
RUNNABLE = ('windows', 'linux')
_PS_UTF8 = "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); "
_PS_ALL = (_PS_UTF8 + "Get-CimInstance Win32_Process -Filter \"Name LIKE 'bled[_]%'\" | "
           'ForEach-Object { "$($_.ProcessId);;$($_.CommandLine)" }')


def current_name():
    if os.name == 'nt':
        return 'windows'
    if os.name == 'posix' and platform.system() == 'Linux':
        return 'linux'
    return 'other'


class Plat:
    def __init__(self, name=None):
        self.name = name or current_name()
        assert self.name in ('windows', 'linux', 'other'), self.name

    # ---- 流せるか・名前 ----
    def supported(self, machine=None, bits64=None):
        """機械語の実行系を、この OS で組んで流せるか。x86-64 の 64 bit の Python だけ (native の ARM64 の Python は、組んだ x64 の実行 file を流せない)。"""
        machine = (machine if machine is not None else platform.machine()).lower()
        bits64 = (sys.maxsize > 2 ** 32) if bits64 is None else bits64
        return self.name in RUNNABLE and bits64 and machine in ('amd64', 'x86_64')

    @property
    def target(self):
        return 'linux' if self.name == 'linux' else 'windows'      # rtnet.build_exe(target=...)

    def exe(self, stem):
        return stem + '.exe' if self.name == 'windows' else stem

    def norm(self, path):
        """command line と path を比べる形 (Windows は小文字・区切りは \\)。"""
        s = str(path)
        return s.lower().replace('/', '\\') if self.name == 'windows' else s

    # ---- process ----
    def cmdline(self, pid):
        if pid <= 0:
            return ''
        if self.name == 'windows':
            r = subprocess.run(['powershell', '-NoProfile', '-Command', _PS_UTF8 + "(Get-CimInstance Win32_Process -Filter 'ProcessId=%d').CommandLine" % pid],
                               capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
            return (r.stdout or '').strip()
        try:
            with open('/proc/%d/cmdline' % pid, 'rb') as f:
                return f.read().replace(b'\0', b' ').decode('utf-8', 'replace').strip()
        except OSError:
            return ''

    def is_image(self, pid, path):
        """The supervisor and workers are launched without extra arguments."""
        line = self.cmdline(pid)
        if not line or self.norm(line) not in (self.norm(path), '"' + self.norm(path) + '"'):
            return False
        if self.name == 'linux':
            try:
                return os.path.samefile('/proc/%d/exe' % pid, path)
            except OSError:
                return False
        return self.name == 'windows'

    def is_devdb(self, pid, table):
        """Match the module and its exact per-run argument, including spaces."""
        if pid <= 0:
            return False
        if self.name == 'windows':
            line = self.norm(self.cmdline(pid))
            marker = self.norm(subprocess.list2cmdline(['--operations', str(table)]))
            m = re.fullmatch(r'(?:"([^"]+)"|([^"\s]+)) (?:-p -x utf8 -b )?-m bled\.devdb --port \d+ '
                             r'(?:--db (?:"[^"]+"|[^"\s]+) )?' + re.escape(marker), line)
            if not m:
                return False
            exe = ntpath.basename(m.group(1) or m.group(2))
            return (exe == self.norm(ntpath.basename(sys.executable))
                    or re.fullmatch(r"python(?:\d+(?:\.\d+)?)?(?:\.exe)?", exe) is not None)
        try:
            with open('/proc/%d/cmdline' % pid, 'rb') as f:
                args = f.read().rstrip(b'\0').split(b'\0')
            if not args:
                return False
            flags = [b'-P', b'-X', b'utf8', b'-B']
            args = args[1:]
            if args[:4] == flags:
                args = args[4:]
            return (len(args) in (6, 8) and args[:3] == [b'-m', b'bled.devdb', b'--port']
                    and args[3].isdigit() and (len(args) == 6 or args[4] == b'--db')
                    and args[-2:] == [b'--operations', os.fsencode(table)])
        except OSError:
            return False

    def procs(self):
        """Only runtime candidates, used for finding workers after supervisor exit."""
        out = []
        if self.name == 'windows':
            r = subprocess.run(['powershell', '-NoProfile', '-Command', _PS_ALL], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
            for ln in (r.stdout or '').splitlines():
                if ';;' in ln:
                    a, b = ln.split(';;', 1)
                    if a.strip().isdigit():
                        out.append((int(a), b))
            return out
        try:
            names = os.listdir('/proc')
        except OSError:
            return out
        for n in names:
            if n.isdigit():
                try:
                    if not os.path.basename(os.readlink('/proc/%s/exe' % n)).startswith('bled_'):
                        continue
                except OSError:
                    continue
                c = self.cmdline(int(n))
                if c:
                    out.append((int(n), c))
        return out

    def alive(self, pid):
        if pid <= 0:
            return False
        if self.name != 'windows':
            try:
                os.kill(pid, 0)
                if self.name == 'linux':
                    with open('/proc/%d/stat' % pid, 'rb') as info:
                        return info.read().rsplit(b') ', 1)[-1][:1] != b'Z'
            except (ProcessLookupError, FileNotFoundError):
                return False
            except PermissionError:
                return True
            return True
        r = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/FO', 'CSV', '/NH'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15)
        return any(len(row) > 1 and row[1] == str(pid) for row in csv.reader(r.stdout.splitlines()))

    def kill(self, pid):
        if pid <= 0:
            raise ValueError('expected a positive process ID')
        if self.name == 'windows':
            result = subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True, timeout=15)
            if result.returncode and self.alive(pid):
                raise OSError("could not stop the selected process")
        else:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def detach_kw(self):
        """親を切り離して起こす Popen の引数 (Windows = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW)。"""
        if self.name == 'windows':
            return dict(creationflags=0x00000008 | 0x00000200 | 0x08000000)
        return dict(start_new_session=True)

    # ---- 親と実行 file ----
    def parent_muts(self, muts):
        """launcher の誤りの名を、その OS の親が知っている名に読み替える (Windows = Job Object の killjob・Linux = PR_SET_PDEATHSIG の killpar)。"""
        if self.name == 'linux':
            return ['killpar' if m == 'killjob' else m for m in muts]
        return list(muts)

    @property
    def rt_mixins(self):
        """rtnet.RT の前に混ぜる物。Windows は RT が WinOS を持つので空。"""
        if self.name == 'linux':
            from bled.runtime.lxev import LxEv
            from bled.runtime.lxsb import LxSandbox
            from bled.runtime.lxos import LxOS
            return (LxEv, LxSandbox, LxOS)
        return ()

    @property
    def parent(self):
        """機械語の親を組む module (build_parent(path, exe_path, workers=, port=, mut=, ...))。Windows = rtparent (Job Object)・Linux = lxparent (fork + execve・argv で port と働き手の数)。"""
        if self.name == 'linux':
            from bled.runtime import lxparent
            return lxparent
        from bled.runtime import rtparent
        return rtparent

    @property
    def image(self):
        if self.name == 'linux':
            from bled.runtime.elf import ElfImage
            return ElfImage
        from bled.runtime.x64 import Image
        return Image

    @property
    def exit_codes(self):
        """{名: 番号の組}。判は共通・囲いは Linux だけ。"""
        return dict(seal=SEAL_CODES, sandbox=SANDBOX_CODES if self.name == 'linux' else ())


P = Plat()
