"""freeze.py -- freeze the tools before the one run that counts.

`write()` records the sha256 of every tool file (line endings normalised). `check()` lists what changed after the freeze:
changed, missing and added files. Run the sealed group only when check() reports nothing. When a tool has to change after
the freeze, report the list of changed files and the numbers before and after, both.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import time

DEFAULT_PATTERNS = ("*.py", "*.json", "*.sql", "*.md", "*.txt", "*.toml", "*.sh")
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache", "node_modules"}
FROZEN_NAME = "FROZEN.json"


def _hash(path: str) -> str:
    with open(path, "rb") as f:
        b = f.read().replace(b"\r\n", b"\n")
    return hashlib.sha256(b).hexdigest()


def collect(root: str, patterns=DEFAULT_PATTERNS, exclude=(FROZEN_NAME,)) -> dict:
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for fn in sorted(files):
            if fn in exclude or not any(fnmatch.fnmatch(fn, p) for p in patterns):
                continue
            p = os.path.join(d, fn)
            out[os.path.relpath(p, root).replace("\\", "/")] = _hash(p)
    return out


def total(files: dict) -> str:
    h = hashlib.sha256()
    for k in sorted(files):
        h.update(f"{files[k]}  {k}\n".encode())
    return h.hexdigest()


def write(root: str, patterns=DEFAULT_PATTERNS, name: str = FROZEN_NAME) -> dict:
    files = collect(root, patterns)
    rec = {"total": total(files), "frozen_at": time.strftime("%Y-%m-%d %H:%M:%S"), "patterns": list(patterns), "files": files}
    with open(os.path.join(root, name), "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1)
    return rec


def check(root: str, name: str = FROZEN_NAME) -> dict:
    """Returns {"changed": [...], "missing": [...], "added": [...], "ok": bool}. Raises FileNotFoundError when never frozen."""
    with open(os.path.join(root, name), encoding="utf-8") as f:
        rec = json.load(f)
    now = collect(root, tuple(rec.get("patterns", DEFAULT_PATTERNS)))
    old = rec["files"]
    changed = sorted(k for k in old if k in now and now[k] != old[k])
    missing = sorted(k for k in old if k not in now)
    added = sorted(k for k in now if k not in old)
    return {"changed": changed, "missing": missing, "added": added, "ok": not (changed or missing or added), "total_frozen": rec["total"]}
