# -*- coding: utf-8 -*-
"""build.py -- 共有の部品 (lib) を、source (rvlib_*.py と bledlib.py) から組む。binary は木に置かず、使う人が組む (`bled lib build --out FILE`)。
口の出し手 (bled.emit) が呼ぶ部品の名前の表と、組んだ lib の名前の表を突き合わせる (check_names)。"""
from __future__ import annotations

import json
from pathlib import Path

from bled.lib import link


def emitter_roots():
    from bled.emit import emit as E
    return [n for n, _a, _b in E.LIB_NAMES]


def build(roots=None):
    """戻り = (lib の binary, [[名前, nin, nout]] (手続きの番号の順))。roots = 残す部品 (既定: 口の出し手が呼ぶ物)。"""
    binary, info = link.link(roots=list(roots) if roots is not None else emitter_roots())
    return binary, [[n, a, b] for n, a, b in info.procs]


def check_names(names=None):
    """口の出し手が呼ぶ部品と、組んだ lib の差。戻り = (欠けている [名前], 署名が違う [(名前, 出し手, lib)])。"""
    from bled.emit import emit as E
    if names is None:
        names = build()[1]
    have = {n: (a, b) for n, a, b in names}
    missing, differ = [], []
    for n, a, b in E.LIB_NAMES:
        if n not in have:
            missing.append(n)
        elif have[n] != (a, b):
            differ.append((n, (a, b), have[n]))
    return missing, differ


def write(out):
    binary, names = build()
    out = Path(out)
    out.write_bytes(binary)
    Path(str(out) + ".names.json").write_text(json.dumps(names), encoding="utf-8")
    return len(binary), len(names)
