"""Build from paired source files and whole figures. Run only the bytes that verified."""
from __future__ import annotations

import json
import math
from pathlib import Path

from bled import messages as M
from bled.i18n import t


class Refused(ValueError):
    """An input can be read, but it does not pass a check."""


def contract_errors(c, ctx):
    from bled.contract import check_contract as CC
    sch, com = ctx.schema_rev2, ctx.common_rev2
    je = CC.validate(c, sch, sch)
    return [("J", p or "/", m) for p, m in je] if je else CC.semantic(c, com, False)


def precheck(c, f, ctx=None):
    """emit の前に流す、契約の検査と流れの検査 (bled contract check・bled flow check と同じ関数)。戻り = 合わない物の行。空の時だけ、binary を作る。"""
    from bled.flow import check_figure as CF
    if ctx is None:
        from bled.chain import chain
        ctx = chain.Ctx()
    errs = contract_errors(c, ctx)
    if not errs:
        try:
            errs = list(CF.check_pair(c, f, ctx.common, ctx.figure_schema)[0])
        except (KeyError, TypeError, AttributeError, IndexError, ValueError) as exc:
            errs = [("F00", "/", "流れが読めない (%s)" % type(exc).__name__)]
    return ["NG %s %s: %s" % (e[0], e[1], M.with_fix(e[0], M.localize(e[0], e[2]))) for e in errs]


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(t("duplicate JSON field", "JSON のキーが重複している"))
        result[key] = value
    return result


def _invalid_number(_value):
    raise ValueError(t("invalid JSON number", "JSON の数値が不正"))


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        _invalid_number(value)
    return number


def parse_json(text, label):
    try:
        return json.loads(text, object_pairs_hook=_object, parse_constant=_invalid_number, parse_float=_finite_float)
    except ValueError as exc:
        raise ValueError("%s: %s" % (label, exc)) from None


def load(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError(t("missing or not a regular file: %s", "通常のファイルが必要: %s") % path)
    return parse_json(path.read_text(encoding="utf-8-sig"), path)


def compile_items(directory, ctx):
    """Contracts and flows are the sources. Never pick up a prebuilt mouth or run a generator."""
    from bled.emit import emit as E
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError(t("no project directory: %s", "プロジェクトが見つからない: %s") % directory)
    stems = {p.name.removesuffix(".contract.json") for p in directory.glob("*.contract.json")}
    if not stems:
        raise ValueError(t("no *.contract.json in %s", "%s に *.contract.json が無い") % directory)
    for suffix in (".flow.json", ".exprno.json"):
        for path in sorted(directory.glob("*" + suffix)):
            if path.name.removesuffix(suffix) not in stems:
                raise Refused(t("no matching contract for %s", "%s に対応する契約が無い") % path)
    items = []
    for stem in sorted(stems):
        c = load(directory / (stem + ".contract.json"))
        f = load(directory / (stem + ".flow.json"))
        errors = precheck(c, f, ctx)
        if errors:
            raise Refused("%s: %s" % (stem, "\n".join(errors)))
        numbers = E.default_exprno(c)
        ep = directory / (stem + ".exprno.json")
        if (ep.exists() or ep.is_symlink()) and load(ep) != numbers:
            raise Refused(t("%s disagrees with the contract. Regenerate it with emit or remove it.",
                            "%s が契約と合わない。emit で作り直すか、このファイルを外す。") % ep)
        raw, names = E.emit(c, f, numbers)
        items.append(dict(op=stem, contract=c, figure=f, raw=raw, names=names, exprno=numbers))
    return items


def build(directory, out, ctx):
    """Use the same admission chain as a low-level build. No project files are updated."""
    from bled.chain import chain
    from bled.lib import build as library
    directory, out = Path(directory), Path(out)
    if out.exists() or out.is_symlink():
        raise ValueError(t("output already exists: %s. Choose a new directory.",
                           "出力先 %s は既にある。新しいディレクトリを選ぶ。") % out)
    items = compile_items(directory, ctx)
    figs = directory / "figures"
    if figs.is_symlink() or figs.is_junction():
        raise ValueError(t("expected a local figures directory", "全体図のディレクトリへのリンクは使えない"))
    for name in ("world", "org", "relation", "correlation", "dependency"):
        load(figs / (name + ".json"))
    result = chain.build_store(items, out, ctx, library.build()[0], whole_cmd=figs,
                               cache_tags=False, exclusive=True)
    if not result["ok"] or result["rejected"] or result["whole"]["status"] != chain.OK:
        if result["rejected"]:
            op, stages = result["rejected"][0]
            stage, _, reason = stages[0]
            raise Refused("NG %s (%s): %s" % (op, stage, M.localize_stage(reason)))
        raise Refused("NG " + M.say(result["whole"]["note"]))
    return len(result["admitted"])


def verified(store, pub):
    from bled.seal import seal
    code, why, snap = seal.read_verified_store(store, pub)
    if code:
        raise Refused(t("store refused (%d): %s", "封を確認できない (%d): %s") % (code, M.say(why)))
    items, _, lib = seal.read_store(store, snap)
    return items, lib, snap["BUNDLE.bin"]


def trial(directory, store):
    """Build and seal a local trial. There is no saved signing identity."""
    from bled.chain import chain
    from bled.seal import seal
    ctx = chain.Ctx()
    build(directory, store, ctx)
    pub = seal.sign_trial_store(store, ctx)
    return verified(store, pub), pub


def dispatch(image, method, path):
    """Resolve a request through the sealed route table, including its 404/405 fallbacks."""
    from bled.chain import onemap
    items, _, bundle = image
    row = onemap.dispatch(bundle, method, path.partition("?")[0])
    if row:
        _, _, _, length, offset, mid, _ = row
        raw = bundle[offset:offset + length]
        for index, item in enumerate(items):
            if onemap.mouth_id_of(item["contract"]["id"]) == mid and item["raw"] == raw:
                return index, raw
    raise Refused(t("no matching binary for this route", "経路に対応するバイナリが無い"))


def load_db(path):
    db = load(path)

    def valid(row):
        if not isinstance(row, dict) or set(row) - {"status", "cols"}:
            return False
        cols = row.get("cols", [])
        return (type(row.get("status", 0)) is int and isinstance(cols, list)
                and all(c is None or isinstance(c, (str, int, float)) for c in cols))

    if not isinstance(db, dict) or not all(map(valid, db.values())):
        raise ValueError(t("--db needs an object of expression results with integer status and array cols",
                           "--db は式をキーとして status (整数) と cols (配列) を持つオブジェクトにする"))
    return db


def operation_db(db, tables):
    """Resolve names before numbering. Different operations can reuse the same number."""
    from bled import runref
    # Numeric keys are supported for low-level fixtures. Do not silently accept a typo
    # or depend on JSON field order when both a number and a name address one result.
    available = runref.ALIAS
    known = {k for numbers in tables.values() for k in numbers} | set(available)
    ids = {n for numbers in tables.values() for n in numbers.values()} | set(available.values())
    for key in db:
        if key not in known and not (key.isascii() and key.isdecimal() and int(key) in ids):
            raise ValueError(t("unknown expression in --db: %s", "--db に未知の式がある: %s") % key)
    fixtures = {}
    for op, numbers in tables.items():
        names = {**available, **numbers}
        local, used = {}, set()
        for key, row in db.items():
            if key in names:
                number = names[key]
            elif key in known or int(key) not in names.values():
                continue
            else:
                number = int(key)
            if number in used:
                raise ValueError(t("duplicate expression result in --db for %d", "--db の式 %d の返りが重複している") % number)
            used.add(number)
            local[key] = row
        fixtures[op] = local
    return fixtures


def run(image, req, db, fuel):
    from bled import runref
    index, raw = dispatch(image, req["method"], req["path"])
    items, lib, _ = image
    tables = {i: item["exprno"] for i, item in enumerate(items)}
    local = operation_db(db, tables)[index]
    return runref.run_mouth(raw, lib, req, local, tables[index], fuel)
