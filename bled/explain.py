# -*- coding: utf-8 -*-
"""explain.py -- turn a refusal of `conform` and of `seal verify` into three lines: what is wrong (which operation, which step),
where (which part of the flow / the contract / which file), and how to fix it. The raw paths are shown only with --verbose."""
from __future__ import annotations

import re
from pathlib import Path

from bled.i18n import t as _t
from bled import messages as M


def t(en, ja=""):
    """English text; a Japanese text only where one is given"""
    return _t(en, ja) if ja else en


W, WH, FX = _t("what ", "何が "), _t("where", "どこで"), _t("fix  ", "直し方")


def _head(s):
    m = re.match(r'\s*\["([^"]*)"', s)
    return m.group(1) if m else ""


def _describe(a, b, contract=None):
    """a = the path atom on the mouth's side, b = the closest atom on the contract+flow side (JSON text, maybe cut short).
    Returns (kind, what, where)."""
    ha, hb = _head(a), _head(b)
    if ha == "param" and hb == "param":
        ma = re.match(r'\s*\["param", \[[^\]]*\], "([^"]+)", (\d+), (\d+), (\d+)', a)
        mb = re.match(r'\s*\["param", \[[^\]]*\], "([^"]+)", (\d+), (\d+), (\d+)', b)
        if ma and mb:
            fname = ma.group(1).split(".")[-1]
            decl = ""
            for fl in ((contract or {}).get("input", {}).get("fields") or []):
                if fl.get("name") == fname:
                    decl = " (it declares type '%s', required %s)" % (fl.get("type"), str(fl.get("required")).lower())
            old = {"0": "str", "1": "int"}.get(ma.group(2))
            new = {"0": "str", "1": "int"}.get(mb.group(2))
            if old and new and old != new:
                what = t("input field %s: its type changed from %s (what the mouth was built for) to %s (what the contract says now)", "") % (ma.group(1), old, new)
            else:
                what = t("input field %s: the mouth was built for another type or setting than the contract declares now%s", "") % (ma.group(1), decl)
            return "type", what, t("contract: input.fields, the field %s (its type, required and nullable entries)", "") % fname
        return "type", t("an input field is read with different settings in the mouth and in the contract", ""), t("contract: input.fields", "")
    if ha == "if" and hb == "if":
        ma, mb = re.search(r'"cmp", "([^"]+)"', a), re.search(r'"cmp", "([^"]+)"', b)
        if ma and mb and ma.group(1) != mb.group(1):
            return "condition", t("an if step has the opposite direction: the mouth tests `%s`, the flow now says `%s`", "") % (ma.group(1), mb.group(1)), t("flow: the if step that compares a value with `%s` (in the procedure main)", "") % mb.group(1)
        return "condition", t("an if step differs between the mouth and the flow", ""), t("flow: an if step of the procedure main", "")
    if ha == "call" and hb == "call":
        ma, mb = re.match(r'\s*\["call", "[^"]*", "([^"]+)"', a), re.match(r'\s*\["call", "[^"]*", "([^"]+)"', b)
        if ma and mb and ma.group(1) != mb.group(1):
            keys = {e.get("key") for e in (contract or {}).get("exprs", [])}
            if contract and mb.group(1) not in keys:
                return "unknown_expr", t("the flow calls expression %s, which the contract does not declare (the mouth calls %s)", "") % (mb.group(1), ma.group(1)), t("flow: the call step of %s; contract: exprs[].key", "") % mb.group(1)
            return "expression", t("the mouth calls expression %s where the flow calls %s", "") % (ma.group(1), mb.group(1)), t("flow: a call step; contract: exprs[].key", "")
        return "expression", t("a call has different arguments in the mouth and in the flow", ""), t("flow: a call step; contract: the expression's args", "")
    if hb == "call":                                    # the mouth has another step here (for example the role check written before a call), and the flow calls an expression the contract does not have
        mb = re.match(r'\s*\["call", "[^"]*", "([^"]+)"', b)
        if mb and contract and mb.group(1) not in {e.get("key") for e in (contract or {}).get("exprs", [])}:
            return "unknown_expr", t("the flow calls expression %s, which the contract does not declare", "") % mb.group(1), t("flow: the call step of %s; contract: exprs[].key", "") % mb.group(1)
    if ha == "err" and hb == "err":
        ma, mb = re.match(r'\s*\["err", (\d+), "([^"]+)"', a), re.match(r'\s*\["err", (\d+), "([^"]+)"', b)
        if ma and mb:
            return "error", t("an error answer differs: the mouth answers %s %s, the flow %s %s", "") % (ma.group(1), ma.group(2), mb.group(1), mb.group(2)), t("flow: a fail step; contract: branches[] and texts", "")
    if ha == "(終わり)" or hb == "(終わり)":
        return "end", t("a path ends in a different place in the mouth and in the flow", ""), t("flow: the steps of the procedure main", "")
    return "step", t("a step of the path (%s in the mouth, %s in the flow) is not the same", "") % (ha or "?", hb or "?"), t("flow: the steps of the procedure main", "")


def _contract_of(path):
    import json
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")) if path else None
    except (OSError, ValueError):
        return None


def conform_lines(r, mouth, contract, flow, verbose=False):
    """r = the result of conform.check (verdict ng). Returns the lines to print after the first NG line."""
    errs = r["errors"]
    mouth, contract, flow = Path(mouth), Path(contract), Path(flow)
    op = mouth.name[:-len(".mouth.blex")] if mouth.name.endswith(".mouth.blex") else mouth.stem
    diffs = []
    for x in errs:
        m = re.search(r"\(頭から (\d+) 個は合う\)。ここで違う: こちら (.*) / 相手 (.*)$", x)
        if not m:
            continue
        if x.lstrip().startswith("binary にだけ"):
            diffs.append((int(m.group(1)), m.group(2), m.group(3)))
    if not diffs:                                    # only the mirror lines: read them the other way round
        for x in errs:
            m = re.search(r"\(頭から (\d+) 個は合う\)。ここで違う: こちら (.*) / 相手 (.*)$", x)
            if m:
                diffs.append((int(m.group(1)), m.group(3), m.group(2)))
    out = []
    if diffs:
        k, a, b = diffs[0]
        kind, what, where = _describe(a, b, _contract_of(contract))
        newer = [n for n, p in (("the contract", contract), ("the flow", flow)) if p.is_file() and mouth.is_file() and p.stat().st_mtime > mouth.stat().st_mtime]
        cmd = "bled emit %s %s --out %s" % (contract, flow, mouth.parent)
        if newer:
            fix = t("%s changed after the mouth was built: run `%s` again", "") % (" and ".join(newer), cmd)
        else:
            fix = t("the mouth does not come from these files: run `%s`; if the mouth is the one you want, change the contract or the flow to match it", "") % cmd
        if kind == "unknown_expr":
            fix = t("add the expression to the contract's exprs, or correct its name in the flow (`bled flow check %s %s` lists every such problem); then run `%s` again", "") % (contract, flow, cmd)
        if kind == "condition":
            fix += t(" (if the new condition in the flow is a mistake, put it back first)", "")
        out.append("  %s %s (%s, procedure main, step %d: the path agrees up to step %d)" % (W, what, t("operation %s", "") % op, k + 1, k))
        out.append("  %s %s" % (WH, where))
        out.append("  %s %s" % (FX, fix))
        if len(diffs) > 1:
            out.append("  " + t("(%d more differing path(s); --verbose prints the raw paths)", "") % (len(diffs) - 1))
    for x in errs:
        if "(頭から" in x or x.lstrip().startswith("手続き"):
            continue
        out.append("  %s %s" % (W, M.localize_conform(x)))
    if verbose:
        out.append("  " + t("raw:", ""))
        out += ["    " + M.localize_conform(x) for x in errs]
    return out


SEAL = {
    31: ("a seal file or a store file cannot be read, or the seal has the wrong shape", "the store directory (SEAL.bin, BUNDLE.bin, lib.blex, STORE.json)",
         "check the path of the store; if a file is gone, build and seal again: `bled chain build ...` then `bled seal sign ...`"),
    33: ("the bundle or the library is not the one that was sealed", "BUNDLE.bin or lib.blex (the message above names which)",
         "do not edit a sealed store; build it again (`bled chain build ...`) and seal it again (`bled seal sign ...`)"),
    34: ("the signature does not match: the seal or its manifest was changed, or the public key is not the one that sealed it", "SEAL.bin, the manifest, or the --pub file",
         "use the seal.pub that goes with the seal.priv that signed; if a file was edited, build and seal again"),
    35: ("the seal is older than the oldest version allowed", "the version inside SEAL.bin against the floor",
         "seal again with a newer --version"),
    36: ("files in the store changed, vanished or appeared after the seal", "the files named above (store/)",
         "do not edit a sealed store; build it again (`bled chain build ...`) and seal it again (`bled seal sign ...`)"),
}


def seal_lines(code, why):
    what, where, fix = SEAL.get(code, (None, None, None))
    out = ["%s (%d)" % (M.say(why), code)]
    if what:
        if code == 33:
            where = "lib.blex" if "lib" in why else "BUNDLE.bin"
        if code == 36:
            m = re.search(r"書き換え (\[.*?\])・消えた (\[.*?\])・足された (\[.*?\])", why)
            if m:
                where = t("changed %s, missing %s, added %s (files of the store directory)", "") % m.groups()
        out += ["  %s %s" % (W, what), "  %s %s" % (WH, where), "  %s %s" % (FX, fix)]
    return out
