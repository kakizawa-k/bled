# -*- coding: utf-8 -*-
"""scan.py -- 出してはいけない語の走査 (使う人の語の表で)。語の表 = JSON {"words": [...], "regex": [...]} (任意)。
固定で見る物: 秘密の形 (PEM・password=... ・長い 16 進)・利用者の path・メールの形。"""
import json
import re
from pathlib import Path

TEXT_EXT = {".py", ".md", ".json", ".toml", ".txt", ".sql", ".js", ".yaml", ".yml", ".sh"}
FIXED = {
    "secret_pem": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    "secret_assign": re.compile(r"""(?i)\b\w*(token|passwd|password|api_?key|credential)\w*\s*[:=]\s*['"][^'"]{3,}['"]"""),
    "userpath": re.compile(r"[Cc]:[\\/]+Users|/Users/\w+|App" + "Data"),       # (語を 2 つに分けて書く: この行そのものが、走査に当たらない様に)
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
        t = json.loads(Path(words_file).read_text(encoding="utf-8"))
        ws = [re.escape(w) for w in t.get("words", [])] + list(t.get("regex", []))
        if ws:
            pats["word"] = re.compile("|".join(ws))
    hits, nfiles = [], 0
    root = Path(root)
    files = [root] if root.is_file() else sorted(root.rglob("*"))
    for p in files:
        if not p.is_file() or "__pycache__" in p.parts or p.suffix.lower() not in TEXT_EXT:
            continue
        nfiles += 1
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            hits.append((str(p), 0, "utf8", "", ""))
            continue
        for i, line in enumerate(lines, 1):
            for kind, rx in pats.items():
                for m in rx.finditer(line):
                    if kind == "email" and _reserved_mail(m.group(0)):
                        continue
                    hits.append((str(p), i, kind, m.group(0), line.strip()[:120]))
    return nfiles, hits
