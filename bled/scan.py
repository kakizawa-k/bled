# -*- coding: utf-8 -*-
"""scan.py -- 出してはいけない語の走査 (使う人の語の表で)。語の表 = JSON {"words": [...], "regex": [...]} (任意)。
固定で見る物: 秘密の形・鍵や環境設定の file・利用者の path・メールの形。"""
import json
import re
from pathlib import Path

TEXT_EXT = {
    ".py", ".md", ".json", ".toml", ".txt", ".sql", ".js", ".yaml", ".yml", ".sh",
    ".ps1", ".cmd", ".bat", ".ini", ".cfg", ".csv", ".jsonl", ".html", ".xml", ".svg",
    ".rs", ".c", ".h", ".cpp", ".go", ".swift", ".cff", ".in", ".ts", ".tsx", ".css",
}
SECRET_EXT = {".priv", ".pem", ".key", ".p12", ".pfx", ".pw"}
TEXT_NAMES = {".gitignore", ".gitattributes", "Dockerfile", "LICENSE", "NOTICE", "Makefile"}
FIXED = {
    "secret_pem": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    "secret_assign": re.compile(r"""(?i)\b\w*(token|passwd|password|api_?key|credential)\w*\s*[:=]\s*['"][^'"]{3,}['"]"""),
    "userpath": re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+|/(?:Users|home)/[\w.-]+|App" + "Data"),       # (語を 2 つに分けて書く: この行そのものが、走査に当たらない様に)
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
}
RESERVED_MAIL = ("example.com", "example.org", "example.net", "test", "example", "invalid", "localhost")      # 文書と試験の為に取ってある名前 (RFC 2606・6761): 実在の宛先に成らない


def _reserved_mail(addr):
    """メールの形の当たりが、取ってある名前 (example.com・….test 等) の物か。そうなら、当たりに数えない。"""
    d = addr.rsplit("@", 1)[-1].lower().rstrip(".")
    return any(d == r or d.endswith("." + r) for r in RESERVED_MAIL)


def scan_dir(root, words_file=None):
    pats = dict(FIXED)
    if words_file:
        t = json.loads(Path(words_file).read_text(encoding="utf-8-sig"))
        if not isinstance(t, dict) or any(not isinstance(t.get(k, []), list) or
                any(not isinstance(word, str) or not word for word in t[k]) for k in ("words", "regex") if k in t):
            raise ValueError("use a JSON object with words and regex arrays of nonempty strings")
        ws = [re.escape(w) for w in t.get("words", [])] + list(t.get("regex", []))
        if ws:
            try:
                pats["word"] = re.compile("|".join(ws))
            except re.error:
                raise ValueError("invalid regular expression in --words") from None
    hits, nfiles = [], 0
    root = Path(root)

    def finding(p, kind):
        hits.append((str(p), 0, kind, "", ""))

    def paths():
        if root.is_symlink() or root.is_junction() or root.is_file():
            yield root
            return
        for parent, dirs, files in root.walk(on_error=lambda e: finding(e.filename or root, "unreadable")):
            dirs[:] = sorted(name for name in dirs if name not in (".git", "__pycache__"))
            for name in list(dirs):
                entry = parent / name
                if entry.is_symlink() or entry.is_junction():
                    finding(entry, "link")
                    dirs.remove(name)
            for name in sorted(files):
                yield parent / name

    for p in paths():
        if p.is_symlink() or p.is_junction():
            finding(p, "link")
            continue
        if p.suffix.lower() in SECRET_EXT or p.name.lower() == ".env" or p.name.lower().startswith(".env."):
            # Never read the contents of key files just to report their presence.
            nfiles += 1
            finding(p, "sensitive_file")
            continue
        if p.suffix.lower() not in TEXT_EXT and p.name not in TEXT_NAMES:
            continue
        nfiles += 1
        if not p.is_file():
            finding(p, "unreadable")
            continue
        try:
            with p.open(encoding="utf-8-sig") as stream:
                for i, line in enumerate(stream, 1):
                    for kind, rx in pats.items():
                        for match in rx.finditer(line):
                            if kind == "email" and _reserved_mail(match.group(0)):
                                continue
                            hits.append((str(p), i, kind, "", ""))
                            break
        except UnicodeDecodeError:
            finding(p, "utf8")
        except OSError:
            finding(p, "unreadable")
    return nfiles, hits
