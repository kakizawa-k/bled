"""memcap.py -- run a child process under a memory cap, a time limit and an output limit, and stop it as a whole tree.

  run_capped(cmd, mem_gb, timeout_s)    -> CapResult
  guard_input(data, max_bytes)           refuse machine-made inputs that are too large before feeding them to anything
  stop_own(pid_file, must_contain)       stop a process BY PID, only if its command line still points at your own work dir
  (never stop a process by its name: other people's processes share the name)

Windows: a Job Object with JOB_OBJECT_LIMIT_PROCESS_MEMORY (each process of the job) and KILL_ON_JOB_CLOSE; a timeout
terminates the whole job. Other systems: resource.setrlimit(RLIMIT_AS) in the child, own session, killpg on timeout.
A child that hits the cap usually sees an allocation failure (MemoryError in Python); `mem_exceeded` is the result of
looking for that, so treat it as a strong hint, and `peak_mb` as the measured number.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass

WIN = os.name == "nt"
OUT_LIMIT = 1 << 20  # keep at most 1 MiB of each of stdout / stderr (a runaway print must not fill the machine)


@dataclass
class CapResult:
    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool
    mem_exceeded: bool
    peak_mb: float | None
    elapsed: float
    cap_applied: bool


def guard_input(data, max_bytes: int, what: str = "input") -> None:
    """Raise ValueError when machine-made input is larger than the limit (a huge integer power or repeat can use 50 GB)."""
    n = len(data.encode("utf-8")) if isinstance(data, str) else len(data)
    if n > max_bytes:
        raise ValueError(f"{what} is {n} bytes, limit {max_bytes}")


if WIN:
    import ctypes
    from ctypes import wintypes as wt

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateJobObjectW.restype = wt.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wt.LPCWSTR]
    _k32.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
    _k32.QueryInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p]
    _k32.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
    _k32.TerminateJobObject.argtypes = [wt.HANDLE, wt.UINT]
    _k32.CloseHandle.argtypes = [wt.HANDLE]

    class _BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wt.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]

    class _IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("r", "w", "o", "rb", "wb", "ob")]

    class _EXT(ctypes.Structure):
        _fields_ = [("Basic", _BASIC), ("Io", _IO), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    _EXT_CLASS = 9
    _LIMIT_PROCESS_MEMORY = 0x100
    _KILL_ON_CLOSE = 0x2000

    def _make_job(mem_bytes: int):
        h = _k32.CreateJobObjectW(None, None)
        if not h:
            return None
        info = _EXT()
        info.Basic.LimitFlags = _LIMIT_PROCESS_MEMORY | _KILL_ON_CLOSE
        info.ProcessMemoryLimit = mem_bytes
        if not _k32.SetInformationJobObject(h, _EXT_CLASS, ctypes.byref(info), ctypes.sizeof(info)):
            _k32.CloseHandle(h)
            return None
        return h

    def _peak_mb(h) -> float | None:
        info = _EXT()
        if _k32.QueryInformationJobObject(h, _EXT_CLASS, ctypes.byref(info), ctypes.sizeof(info), None):
            return info.PeakProcessMemoryUsed / 1048576.0
        return None


def _tail(f) -> str:
    f.flush()
    size = f.seek(0, os.SEEK_END)
    f.seek(max(0, size - OUT_LIMIT))
    return f.read().decode("utf-8", "replace")


def run_capped(cmd: list[str], mem_gb: float, timeout_s: float, cwd: str | None = None, env: dict | None = None,
               stdin_bytes: bytes | None = None) -> CapResult:
    """Run `cmd` (a list; use an absolute path for the script) with a per-process memory cap of mem_gb and a time limit.
    On timeout the whole process tree is stopped. Returns what happened; never raises for the child's own failure."""
    mem_bytes = int(mem_gb * (1 << 30))
    t0 = time.time()
    out, err = tempfile.TemporaryFile(), tempfile.TemporaryFile()
    kw: dict = dict(stdout=out, stderr=err, stdin=subprocess.PIPE if stdin_bytes is not None else subprocess.DEVNULL, cwd=cwd, env=env)
    job = None
    cap = False
    if WIN:
        job = _make_job(mem_bytes)
        kw["creationflags"] = 0x00000200  # CREATE_NEW_PROCESS_GROUP
    else:
        import resource

        if sys.platform != "darwin":  # macOS does not enforce RLIMIT_AS.
            # A nested worker may already have a lower soft or hard ceiling.
            # Keep both bounds, including a soft ceiling below the hard limit.
            for inherited in resource.getrlimit(resource.RLIMIT_AS):
                if inherited != resource.RLIM_INFINITY:
                    mem_bytes = min(mem_bytes, inherited)

            def _limit():
                resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))

            kw["preexec_fn"] = _limit
            cap = True
        kw["start_new_session"] = True
    try:
        p = subprocess.Popen(cmd, **kw)
    except BaseException:
        out.close()
        err.close()
        if WIN and job:
            _k32.CloseHandle(job)
        raise
    if WIN and job:
        cap = bool(_k32.AssignProcessToJobObject(job, wt.HANDLE(int(p._handle))))  # the child can run a few ms before this
    timed_out = False
    try:
        p.communicate(stdin_bytes, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        if WIN and job and cap:
            _k32.TerminateJobObject(job, 1)
        elif WIN:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)  # by pid, with its children
        else:
            import signal
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        p.communicate()
    peak = _peak_mb(job) if (WIN and job) else None
    if not WIN:
        import resource
        peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / (1024.0 if sys.platform != "darwin" else 1048576.0)
    stdout, stderr = _tail(out), _tail(err)
    out.close()
    err.close()
    if WIN and job:
        _k32.CloseHandle(job)  # KILL_ON_JOB_CLOSE: anything left behind goes too
    rc = p.returncode
    low = stderr.lower()
    exceeded = (not timed_out) and rc not in (0, None) and ("memoryerror" in low or "bad_alloc" in low or "out of memory" in low or rc in (0xC0000017, 3221225495, -9))
    return CapResult(rc, stdout, stderr, timed_out, exceeded, peak, time.time() - t0, cap)


def _cmdline(pid: int) -> str:
    if WIN:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
                           capture_output=True, text=True, errors="replace", timeout=30)
        return r.stdout.strip()
    if sys.platform == "darwin":
        # Darwin has no /proc. Request the full argument list so a trailing marker is visible.
        try:
            result = subprocess.run(["/bin/ps", "-ww", "-p", str(pid), "-o", "command="],
                                    capture_output=True, text=True, errors="replace", timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return result.stdout.strip() if result.returncode == 0 else ""
    try:
        with open(f"/proc/{int(pid)}/cmdline", "rb") as f:
            return f.read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        return ""


def stop_own(pid_file: str, must_contain: str) -> str:
    """Stop the process whose pid is in `pid_file`, but only if its command line contains `must_contain` (your own work dir).
    A pid file can be stale (after a reboot the number belongs to someone else's process). Returns 'stopped', 'refused' or 'gone'."""
    try:
        with open(pid_file) as f:
            pid = int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return "gone"
    if pid <= 0 or not must_contain.strip():
        return "refused"
    cl = _cmdline(pid)
    if not cl:
        return "gone"
    if must_contain not in cl:
        return "refused"
    if WIN:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        import signal
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            return "gone"
    return "stopped"
