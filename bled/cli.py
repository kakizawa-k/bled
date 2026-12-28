# -*- coding: utf-8 -*-
"""cli.py -- `python -m bled <命令>`。各命令は、既に在る道具を呼ぶだけ。終了コード: 0 = 合う・1 = 合わない・2 = 読めない・使えない。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from bled.i18n import t
from bled import messages as M
from bled import explain as EX
from bled.explain import W, WH, FX
from bled.project import Refused, contract_errors as _contract_errors, load as _load, precheck as _precheck

sys.dont_write_bytecode = True


def _ctx():
    from bled.chain import chain as C
    return C.Ctx()


def cmd_contract(a):
    errs = _contract_errors(_load(a.file), _ctx())
    for e in errs[:20]:
        print("NG %s %s: %s" % (e[0], e[1], M.with_fix(e[0], M.localize(e[0], e[2]))))
    print(t("contract %s: %s", "契約 %s: %s") % (a.file, t("%d problem(s)", "合わない %d 件") % len(errs) if errs else t("ok", "合う")))
    return 1 if errs else 0


def cmd_flow(a):
    from bled.flow import check_figure as CF
    ctx = _ctx()
    c, f = _load(a.contract), _load(a.file)
    E, _I, _a = CF.check_pair(c, f, ctx.common, ctx.figure_schema)
    for e in E[:20]:
        print("NG %s %s: %s" % (e[0], e[1], M.with_fix(e[0], M.localize(e[0], e[2]))))
    print(t("flow %s: %s", "流れ %s: %s") % (a.file, t("%d problem(s)", "合わない %d 件") % len(E) if E else t("ok", "合う")))
    return 1 if E else 0


def cmd_conform(a):
    from bled.conform import conform as CONF
    ctx = _ctx()
    try:
        r = CONF.check(_load(a.contract), _load(a.flow), Path(a.mouth).read_bytes(), _load(a.names), _load(a.exprno), ctx.common)
    except KeyError as exc:                       # the flow names something the contract does not have
        from bled.flow import check_figure as CF
        E, _I, _a = CF.check_pair(_load(a.contract), _load(a.flow), ctx.common, ctx.figure_schema)
        print("NG %s  %s" % (Path(a.mouth).name, t("the flow and the contract do not fit each other, so there is nothing to compare the mouth with", "")))
        print("  %s %s" % (W, t("the flow uses %s, which the contract does not declare", "") % exc))
        print("  %s %s" % (WH, t("flow: the step that calls %s; contract: exprs[].key", "") % exc))
        print("  %s %s" % (FX, t("add the expression to the contract, or correct its name in the flow; `bled flow check` lists every such problem (%d now); then run `bled emit` again", "") % len(E)))
        return 1
    verdict = {"ok": "OK", "ng": "NG", "unmodeled": t("UNMODELED", "未対応")}[r["verdict"]]
    print("%s %s  %s" % (verdict, Path(a.mouth).name, t("paths: mouth %d, contract+flow %d, procedures %d, %.3f s", "道 binary %d・契約と図 %d・手続き %d・%.3f 秒") % (r["paths_bin"], r["paths_fig"], r["procs"], r.get("sec", 0))))
    if r["verdict"] == "ng":
        for x in EX.conform_lines(r, a.mouth, a.contract, a.flow, getattr(a, "verbose", False))[:40]:
            print(x)
    else:
        for x in r["errors"][:40]:
            print("    " + M.localize_conform(x))
    for x in r["need"]:
        print("    " + t("needs: ", "要る物: ") + x)
    return {"ok": 0, "ng": 1, "unmodeled": 2}[r["verdict"]]


def _emit_all(a):
    """emit every <id>.contract.json that has an <id>.flow.json next to it"""
    from bled.emit import emit as E
    d = Path(a.all)
    if not d.is_dir():
        print(t("cannot emit: %s is not a directory", "出せない: %s は dir でない") % d, file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ctx = _ctx()
    done = bad = 0
    last_names = None
    for cp in sorted(d.glob("*.contract.json")):
        fp = cp.with_name(cp.name[:-len(".contract.json")] + ".flow.json")
        if not fp.is_file():
            print("NG %s: %s" % (cp.name, t("no %s next to it: write the flow, or remove the contract from this directory", "隣に %s が無い") % fp.name))
            bad += 1
            continue
        c, f = _load(cp), _load(fp)
        pre = _precheck(c, f, ctx=ctx)
        if pre:                                               # 検査に落ちる契約・流れからは、binary を書かない
            for x in pre[:5]:
                print("%s (%s)" % (x, cp.name))
            bad += 1
            continue
        no = E.default_exprno(c)
        try:
            raw, names = E.emit(c, f, no)
        except E.EmitError as exc:
            print("NG %s: %s" % (c.get("id", cp.name), M.say(exc)))
            bad += 1
            continue
        (out / ("%s.mouth.blex" % c["id"])).write_bytes(raw)
        (out / ("%s.exprno.json" % c["id"])).write_text(json.dumps(no), encoding="utf-8")
        last_names = names
        done += 1
        print(t("  %s: %d bytes", "  %s: %d byte") % (c["id"], len(raw)))
    if last_names is not None:
        (out / "lib.names.json").write_text(json.dumps(last_names), encoding="utf-8")
    if not done and not bad:
        print(t("cannot emit: no *.contract.json in %s", "出せない: %s に *.contract.json が無い") % d, file=sys.stderr)
        return 2
    print(t("emitted %d mouth(s) to %s, %d refused", "口 %d 個を %s に書いた・断り %d") % (done, out, bad))
    return 0 if not bad else 2


def cmd_emit(a):
    from bled.emit import emit as E
    if a.all:
        return _emit_all(a)
    if not (a.contract and a.flow):
        print(t("give a contract and a flow, or --all DIR", "契約と流れを渡すか、--all DIR を付ける"), file=sys.stderr)
        return 2
    c, f = _load(a.contract), _load(a.flow)
    pre = _precheck(c, f)
    if pre:                                                   # 検査に落ちる契約・流れからは、binary を書かない (抜け道の引数は無い)
        for x in pre[:20]:
            print(x, file=sys.stderr)
        print(t("cannot emit: the contract and the flow do not pass their checks (%d problem(s)); nothing was written [fix: fix what the lines above name (`bled contract check`, `bled flow check` print the same), then run `bled emit` again]",
                "出せない: 契約と流れが、検査を通らない (%d 件)。何も書いていない [直し方: 上の行が言う所を直す (`bled contract check`・`bled flow check` が同じ物を出す)。その後で `bled emit` を流し直す]") % len(pre), file=sys.stderr)
        return 2
    no = E.default_exprno(c)
    try:
        raw, names = E.emit(c, f, no)
    except E.EmitError as exc:
        print(t("cannot emit: %s", "出せない: %s") % M.say(exc), file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / ("%s.mouth.blex" % c["id"])).write_bytes(raw)
    (out / ("%s.exprno.json" % c["id"])).write_text(json.dumps(no), encoding="utf-8")
    (out / "lib.names.json").write_text(json.dumps(names), encoding="utf-8")
    print(t("wrote a %d-byte mouth to %s", "口 %d byte を %s に書いた") % (len(raw), out))
    return 0


def cmd_figures(a):
    from bled.figures import whole
    if a.sub == "emit":
        from bled.figures import emit
        ctx = _ctx()
        st, lines = emit.update(a.project, lambda c: _contract_errors(c, ctx))
    elif a.figures is not None:
        st, lines = whole.check_dir(a.figures, [_load(x) for x in a.contracts])
    else:
        if len(a.contracts) != 1 or not Path(a.contracts[0]).is_dir():
            raise ValueError(t("give one project directory, or use --figures DIR with contract files",
                               "プロジェクトのディレクトリを1つ指定するか、--figures DIR と契約ファイルを指定してください"))
        project = Path(a.contracts[0])
        ctx = _ctx()
        contracts, errors = whole.project_contracts(project, lambda c: _contract_errors(c, ctx))
        st, lines = ("ng", errors) if errors else whole.check_dir(project / "figures", contracts)
    for x in lines:
        print(M.say(x))
    return {"ok": 0, "ng": 1}.get(st, 2)


def _load_flat(d):
    """<id>.contract.json・<id>.flow.json・<id>.exprno.json・<id>.mouth.blex と lib.names.json が 1 つの dir に在る形。"""
    d = Path(d)
    names_p = d / "lib.names.json"
    if not names_p.is_file():
        return []
    names = _load(names_p)
    items = []
    for cp in sorted(d.glob("*.contract.json")):
        stem = cp.name[:-len(".contract.json")]
        parts = [d / (stem + x) for x in (".flow.json", ".exprno.json", ".mouth.blex")]
        if all(x.is_file() for x in parts):
            items.append(dict(op=stem, contract=_load(cp), figure=_load(parts[0]), exprno=_load(parts[1]), raw=parts[2].read_bytes(), names=names))
    return items


def cmd_seal_keygen(a):
    from bled.seal import seal as S
    out = Path(a.out)
    S.gen_keypair(out, out)
    print(t("wrote seal.priv (secret, keep it out of the repository) and seal.pub to %s", "seal.priv (秘密。repository に置かない) と seal.pub を %s に書いた") % out)
    return 0


def machine_line():
    import os
    import platform
    return "%s, %s logical CPUs, Python %s" % (platform.platform(), os.cpu_count(), platform.python_version())


def print_timing(n, title):
    """chain.TIMES (段ごとの秒) を、段ごと・口 1 つあたりで出す。"""
    from bled.chain import chain as C
    T = C.TIMES or {}
    print(t("timing (%s, %d mouth(s)) on %s", "時間 (%s・口 %d 個): %s") % (title, n, machine_line()))
    print("  %-22s %10s %14s" % (t("stage", "段"), t("total s", "合計 秒"), t("ms per mouth", "口 1 つ ms")))
    tot = 0.0
    for k in sorted(T, key=lambda k: -T[k]):
        if k in ("seal_recheck_total",):
            continue
        tot += T[k]
        print("  %-22s %10.3f %14.2f" % (k, T[k], 1000 * T[k] / max(n, 1)))
    print("  %-22s %10.3f %14.2f" % (t("all stages", "段の合計"), tot, 1000 * tot / max(n, 1)))


def _brief(msg, verbose):
    """the raw path trees of a conform refusal only with --verbose; `bled conform` explains the same refusal in three lines"""
    import re
    if verbose:
        return msg
    return re.sub(r" First difference:.*?(  \[fix:|$)", r" (the differing step: --verbose, or run `bled conform`)\1", msg, flags=re.S)


def _stage_texts(bad, verbose):
    """one text per failed stage; a conform refusal is not told again when the re-emit stage already said the mouth is not the one the contract and flow give"""
    import re
    out, names = [], [n for n, _s, _m in bad]
    for n, st, m in bad[:3]:
        if n == "conform" and "reemit" in names and not verbose:
            k = re.search(r"(\d+) 本", m)
            out.append("conform=%s %s" % (st, t("the paths of the mouth and of the contract and flow differ%s [fix: run `bled conform` on this contract, flow and mouth for the three-line explanation]",
                                              "口と契約・流れの道が違う%s [`bled conform` で 3 行の説明]") % (" (%s path(s) on each side)" % k.group(1) if k else "")))
            continue
        out.append("%s=%s %s" % (n, st, _brief(M.localize_stage(m), verbose)))
    return out[:2]


def cmd_chain(a):
    from bled.chain import chain as C
    if getattr(a, "timing", False):
        C.timing_start()
    ctx = _ctx()
    items = C.load_all(a.dir) or _load_flat(a.dir)
    if not items:
        print(t("no mouth could be read: %s", "口が 1 つも読めない: %s") % a.dir, file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lib = Path(a.lib).read_bytes() if a.lib else b"BLIB-stub:" + json.dumps(items[0]["names"]).encode()
    import contextlib
    import io
    side = io.StringIO()                           # what the build says on stderr on its own; told once, not again in the NG lines below
    with contextlib.redirect_stderr(side):
        r = C.build_store(items, out, ctx, lib, whole_cmd=a.figures, since=a.since)
    if a.since:
        print(t("since %s: reused %d, re-checked %d (the whole-figure check always runs)", "前の束 %s から: 前の結果を使った %d・当て直した %d (全体の図の検査は毎回流す)") % (a.since, r["reused"], r["rechecked"]))
    print(t("admitted %d, rejected %d, whole figures %s", "通った %d・落ちた %d・全体の図 %s") % (len(r["admitted"]), len(r["rejected"]), r["whole"]["status"]))
    shown = []
    for op, bad in r["rejected"]:
        line = "  NG %s: %s" % (op, "; ".join(_stage_texts(bad, getattr(a, "verbose", False))))
        shown.append(line)
        print(line)
    for x in side.getvalue().splitlines():
        body = x.split("refused: ", 1)[-1].strip()
        if x.strip() and not any(body and body in line for line in shown):
            print(x, file=sys.stderr)
    if getattr(a, "timing", False):
        print_timing(len(items), "chain build")
    if r["whole"]["status"] == "absent" and not r["rejected"]:
        print(t("whole figures absent: the store is written but cannot be sealed. Pass --figures DIR (the directory with org, relation, correlation and dependency; `bled new` writes one)",
                "全体の図が無い: store は書いたが、判は押せない。--figures DIR を付ける (org・relation・correlation・dependency の入った dir。`bled new` が書く)"), file=sys.stderr)
        return 1
    return 0 if r["ok"] and not r["rejected"] else 1


def cmd_seal_sign(a):
    from bled.chain import bundle as B
    from bled.chain import chain as C
    from bled.seal import seal as S
    if getattr(a, "timing", False):
        C.timing_start()
    r = S.sign_store(a.store, a.version, a.floor, a.key)
    if getattr(a, "timing", False):
        n = len(_load(Path(a.store) / "STORE.json")["mouths"])
        print_timing(n, "seal sign")
    print(t("OK sealed", "OK 判を押した") if r["ok"] else t("not sealed: %s", "押さない: %s") % M.say(r["why"]))
    return 0 if r["ok"] else 1


def cmd_seal_verify(a):
    from bled.seal import seal as S
    st = Path(a.store)
    code, why = S.verify_store(st, Path(a.pub).read_bytes())      # the whole store: seal, manifest signature, and exactly the sealed files
    for x in EX.seal_lines(code, why) if code else ["%s (%d)" % (M.say(why), code)]:
        print(x)
    return 0 if code == 0 else 1


def cmd_scan(a):
    from bled import scan
    if not Path(a.dir).is_dir():
        print(t("cannot scan %s: it is not a directory", "走査できない %s: dir でない") % a.dir, file=sys.stderr)
        return 2
    n, hits = scan.scan_dir(a.dir, a.words)
    for path, number, kind, *_ in hits[:100]:
        try:
            path = Path(path).relative_to(a.dir)
        except ValueError:
            path = "(entry)"
        print("%s:%d [%s]" % (path, number, kind))
    print(t("scanned %d file(s), %d hit(s)", "走査した file %d・当たり %d") % (n, len(hits)))
    return 1 if hits else 0


def cmd_measure(a):
    from bled.measure.__main__ import main as measure_main
    return measure_main(list(a.rest))


def _runtime_env(a):
    import os
    root = getattr(a, "out", None) or getattr(a, "root", None)
    if root:
        os.environ["BLED_RUN_ROOT"] = str(Path(root).resolve())
        from bled.runtime import proc
        proc.set_root(root)


def cmd_runtime(a):
    _runtime_env(a)                              # 置き場の root は、proc を読む前に決める
    from bled.runtime import control
    if not control.supported():
        print(t("NOTRUN: the machine-code runtime cannot run on this OS (Windows x64 and Linux x86-64 only). Use `bled run` (reference runtime) here.", "NOTRUN: 機械語の実行系は、この OS では流せない (Windows x64 と Linux x86-64 だけ)。ここでは `bled run` (参照の実行系) を使う。"))
        return 2
    from bled.runtime import proc
    proc.check_tag(a.tag)
    if a.sub == "build":
        trust = control.make_trust(proc.ROOT / "trust", Path(a.pub).read_bytes(), a.floor)
        exe, code, why = control.build(a.store, a.tag, trust, headers=dict(ticket=a.header_ticket, idem=a.header_idem))
        print(t("built %s", "組んだ %s") % exe if exe else t("refused (%d): %s", "組まない (%d): %s") % (code, M.say(why)))
        return code
    if a.sub == "start":
        if a.port is None:
            print(t("give --port N (or set BLED_PORT); allowed: %s", "--port N を付ける (か環境変数 BLED_PORT)。許す範囲: %s") % proc.port_range_text(), file=sys.stderr)
            return 2
        from bled.runtime import osplat
        exe = proc.BIN / osplat.P.exe("bled_rt_%s" % a.tag)
        pid = control.start(a.tag, exe, a.port, a.workers)
        print(t("started parent pid=%d port=%d tag=%s", "親 pid=%d port=%d tag=%s") % (pid, a.port, a.tag))
        return 0
    print(control.stop(a.tag))
    return 0


def cmd_lib(a):
    from bled.lib import build as LB
    n, k = LB.write(a.out)
    missing, differ = LB.check_names()
    print(t("built the shared library: %d bytes, %d procedures -> %s (+ .names.json)", "共有の部品を組んだ: %d byte・手続き %d 個 -> %s (と .names.json)") % (n, k, a.out))
    for m in missing:
        print(t("  the emitter calls %s, which the library does not have", "  口の出し手が呼ぶ %s が、lib に無い") % m)
    for nm, e, l in differ:
        print(t("  signature of %s: emitter %s, library %s", "  %s の署名: 出し手 %s・lib %s") % (nm, e, l))
    return 0


def cmd_build(a):
    from bled import project
    count = project.build(a.dir, a.out, _ctx())
    print(t("admitted %d, rejected 0, whole figures ok. Unsigned store written to %s",
            "通った %d・落ちた 0・全体の図 ok。未署名の store を %s に書いた") % (count, a.out))
    return 0


def _run(target, *, input_arg=None, db_path=None, pub=None, lib=None, fuel=30_000_000, calls=False):
    import tempfile
    from bled import project, runref
    from bled.lib import build as LB
    mp = Path(target)
    if fuel < 1:
        raise ValueError(t("--fuel must be positive", "--fuel は正の値を指定する"))
    if not mp.exists():
        raise FileNotFoundError(mp)
    source = mp.is_dir() and pub is None
    if source and any((mp / name).exists() for name in ("store.pack.json", "BUNDLE.bin", "SEAL.bin")):
        raise ValueError(t("a store needs --pub with a trusted public key and --input with a request",
                           "store には信頼する公開鍵 --pub と要求 --input が必要"))
    if mp.is_dir() and lib is not None:
        raise ValueError(t("--lib is for a single binary only", "--lib は単体のバイナリ専用"))
    if not mp.is_dir() and pub is not None:
        raise ValueError(t("--pub requires a sealed store directory", "--pub は封をした store を指定して使う"))
    if input_arg is None and not source:
        raise ValueError(t("a request is required: pass --input FILE", "--input で要求のファイルを指定する"))
    if input_arg is None:
        inp = project.load(mp / "request.json")
    elif input_arg.lstrip().startswith(("{", "[")):
        inp = project.parse_json(input_arg, "--input")
    else:
        inp = project.load(input_arg)
    if not isinstance(inp, dict):
        raise ValueError(t("the request must be a JSON object", "要求は JSON オブジェクトにする"))
    if mp.is_dir():
        if not (isinstance(inp.get("method"), str) and inp["method"].isascii() and inp["method"].isalpha() and
                isinstance(inp.get("path"), str) and inp["path"].startswith("/")):
            raise ValueError(t("request needs method and a path starting with /", "要求には method と / から始まる path が必要"))
        inp["method"] = inp["method"].upper()
    headers = inp.get("headers", {})
    if not isinstance(headers, dict) or any(not isinstance(v, str) for v in headers.values()):
        raise ValueError(t("headers must be an object of strings", "headers は値が文字列のオブジェクトにする"))
    if len({name.lower() for name in headers}) != len(headers):
        raise ValueError(t("duplicate header name", "ヘッダー名が重複している"))
    if source and db_path is None:
        db_path = mp / "dev.db.json"
    db = project.load_db(db_path) if db_path is not None else {}
    if mp.is_dir():
        if source:
            with tempfile.TemporaryDirectory(prefix="bled-run-") as td:
                image, _ = project.trial(mp, Path(td) / "store")
            print(t("checked %d operation(s) and four whole figures. Trial seal verified.",
                    "%d 操作と全体の図 4 枚を検査。試用の署名を確認。") % len(image[0]))
        else:
            image = project.verified(mp, Path(pub).read_bytes())
            print(t("verified sealed store (%d operations)", "署名済みの store を確認 (%d 操作)") % len(image[0]))
        r = project.run(image, inp, db, fuel)
    else:
        ep = mp.with_name(mp.name.removesuffix(".mouth.blex") + ".exprno.json")
        exprno = project.load(ep) if ep.is_file() else {}
        library = Path(lib).read_bytes() if lib else LB.build()[0]
        r = runref.run_mouth(mp.read_bytes(), library, inp, db, exprno, fuel)
    if r["verify"][0]:
        print(t("the runtime checker refuses the mouth: code %d at pc %d", "検証器が口を断る: 番号 %d・pc %d") % r["verify"], file=sys.stderr)
        return 2
    if r["stop"]:
        print(t("stopped with code %d (fuel used %d)", "止まった: 番号 %d・使った燃料 %d") % (r["stop"], r["fuel_used"]), file=sys.stderr)
        return 2
    print("status: %d" % r["status"])
    print(r["body"].decode("utf-8", "replace"))
    if calls:
        for no, args in r["calls"]:
            print("call: %d (%d args)" % (no, len(args)))
    return 0


def cmd_run(a):
    return _run(a.target, input_arg=a.input, db_path=a.db, pub=a.pub, lib=a.lib, fuel=a.fuel, calls=a.calls)


def cmd_dev(a):
    _runtime_env(a)
    from bled import devup
    return devup.up(a) if a.sub == "up" else devup.down(a)


def cmd_demo(a):
    """A five-minute walk through the whole path (bled.demo)."""
    from bled.demo import run as demo_run
    return demo_run(list(a.rest))


def cmd_guard(a):
    """DB の側の守り (bled.guard)。ここは受け渡しだけ。"""
    from bled.guard.__main__ import main as guard_main
    return guard_main(list(a.rest))


def cmd_decompile(a):
    """flow <-> readable Python (bled.decompile): this is only a hand-over"""
    from bled.decompile.__main__ import main as dec_main
    return dec_main(list(a.rest))


def cmd_wasm(a):
    """the WebAssembly entry (bled.wasm_entry): this is only a hand-over"""
    from bled.wasm_entry.__main__ import main as wasm_main
    return wasm_main(list(a.rest))


def _env_port(name, default):
    """a port from an environment variable (127.0.0.1 only; the allowed range is checked where the port is used)"""
    import os
    v = os.environ.get(name)
    if not v:
        return default
    try:
        return int(v)
    except ValueError:
        print(t("ignoring %s: not a port number", "%s は port の数でない: 使わない") % name, file=sys.stderr)
        return default


def cmd_selftest(a):
    from bled import selftest
    return selftest.run()


def cmd_new(a):
    from bled import newproj
    try:
        files = newproj.write(a.dir)
    except ValueError as exc:
        print(t("cannot create: %s", "作れない: %s") % exc, file=sys.stderr)
        return 2
    print(t("wrote a starting project to %s (%d files): follow %s", "雛形を %s に書いた (file %d 個): %s の手順で進む") % (a.dir, len(files), Path(a.dir) / "README.md"))
    return _run(a.dir) if a.run else 0


def cmd_doctor(a):
    from bled import doctor
    return doctor.run()


def build_parser():
    p = argparse.ArgumentParser(prog="bled", description=t("Bled development tools (contract, flow, mouth, check bundle, seal). Exit code: 0 = ok, 1 = does not match, 2 = cannot read", "Bled の開発の道具 (契約・流れ・口・検査の束・判)。終了コード: 0 = 合う・1 = 合わない・2 = 読めない"))
    sub = p.add_subparsers(dest="cmd", metavar="<command>")
    sub.add_parser("selftest", help=t("run every check on the bundled sample and test vectors", "同梱の見本と試験の値で、全部の検査を流す")).set_defaults(fn=cmd_selftest)
    sub.add_parser("doctor", help=t("check this machine: Python, OS, signing library, runtimes, PostgreSQL client, ports", "この機械を確かめる: Python・OS・署名の library・実行系・PostgreSQL の client・port")).set_defaults(fn=cmd_doctor)
    x = sub.add_parser("new", help=t("write a starting project (one contract, one flow, the four whole figures, a README) into a new directory", "新しい project の雛形 (契約 1・流れ 1・全体の図 4・README) を、新しい dir に書く"))
    x.add_argument("dir")
    x.add_argument("--run", action="store_true", help=t("check, seal and run the first request locally", "最初の要求を手元で検査・署名し、実行する"))
    x.set_defaults(fn=cmd_new)
    x = sub.add_parser("build", help=t("check a source project and build an unsigned store", "プロジェクトを検査して未署名の store を組む"))
    x.add_argument("dir")
    x.add_argument("--out", required=True, help=t("new directory for the store", "store 用の新しいディレクトリ"))
    x.set_defaults(fn=cmd_build)
    c = sub.add_parser("contract", help=t("check a contract", "契約を調べる")).add_subparsers(dest="sub", metavar="check")
    x = c.add_parser("check", help=t("check the shape and meaning of a contract file", "契約 file の形と意味を調べる"))
    x.add_argument("file")
    x.set_defaults(fn=cmd_contract)
    f = sub.add_parser("flow", help=t("check a flow (figure)", "流れ (図) を調べる")).add_subparsers(dest="sub", metavar="check")
    x = f.add_parser("check", help=t("check a flow file against its contract", "流れ file を、契約に当てて調べる"))
    x.add_argument("contract")
    x.add_argument("file")
    x.set_defaults(fn=cmd_flow)
    x = sub.add_parser("conform", help=t("check a mouth binary against its contract and flow", "口の binary を、契約と流れに当てる"))
    for n in ("contract", "flow", "mouth"):
        x.add_argument(n)
    x.add_argument("--names", required=True, help=t("names table of the shared parts (JSON)", "共有の部品の名前の表 (JSON)"))
    x.add_argument("--exprno", required=True, help=t("expression-number table (JSON)", "式の番号の表 (JSON)"))
    x.add_argument("--verbose", action="store_true", help=t("also print the raw paths of a refusal", "断りの、生の道も出す"))
    x.set_defaults(fn=cmd_conform)
    x = sub.add_parser("emit", help=t("build a mouth binary from a contract and a flow (minimal emitter)", "契約と流れから、口の binary を作る (最小の出し手)"))
    x.add_argument("contract", nargs="?")
    x.add_argument("flow", nargs="?")
    x.add_argument("--all", metavar="DIR", help=t("emit every <id>.contract.json of DIR that has an <id>.flow.json next to it", "DIR の <id>.contract.json のうち、隣に <id>.flow.json が在る物を全部出す"))
    x.add_argument("--out", default="mouth_out")
    x.set_defaults(fn=cmd_emit)
    x = sub.add_parser("run", help=t("run a project, sealed store or single mouth locally", "プロジェクト、封をした store、または単体の口を手元で実行"))
    x.add_argument("target", help=t("project, store with --pub, or a .mouth.blex file", "プロジェクト、--pub 付きの store、または .mouth.blex"))
    x.add_argument("--pub", help=t("trusted public key for a sealed store", "封を確認するための信頼する公開鍵"))
    x.add_argument("--input", help=t("request JSON or file (project default: request.json)", "要求の JSON かファイル (プロジェクトの既定は request.json)"))
    x.add_argument("--db", help=t("fake expression results (JSON file): {expression: {status, cols}}", "式の偽の返り (JSON の file): {式: {status, cols}}"))
    x.add_argument("--lib", help=t("shared library binary (default: built from source)", "共有の部品の binary (既定: source から組む)"))
    x.add_argument("--calls", action="store_true", help=t("also print the expressions that were called", "呼ばれた式も出す"))
    x.add_argument("--fuel", type=int, default=30_000_000)
    x.set_defaults(fn=cmd_run)
    dv = sub.add_parser("dev", help=t("start the sample on your machine: fake database + machine-code runtime (Windows x64 or Linux x86-64)", "見本を手元に立ち上げる: 偽の DB + 機械語の実行系 (Windows x64 または Linux x86-64)")).add_subparsers(dest="sub", metavar="up|down")
    x = dv.add_parser("up", help=t("check, seal, build and start a directory of contracts and flows (ports 8720-8724 only)", "契約と流れの dir を、検査・判・組み・起動まで (port は 8720〜8724 だけ)"))
    x.add_argument("dir", help=t("project with contracts, flows, figures/ and dev.db.json", "<id>.contract.json と <id>.flow.json と figures/・dev.db.json の入った dir"))
    x.add_argument("--out", required=True, help=t("run root directory", "置き場の root"))
    x.add_argument("--port", type=int, default=_env_port("BLED_PORT", 8720), help=t("runtime port on 127.0.0.1 (default 8720; env BLED_PORT)", "実行系の port (127.0.0.1。既定 8720。環境変数 BLED_PORT)"))
    x.add_argument("--db-port", type=int, default=_env_port("BLED_DB_PORT", 8723), help=t("fake database port on 127.0.0.1 (default 8723; env BLED_DB_PORT)", "偽の DB の port (127.0.0.1。既定 8723。環境変数 BLED_DB_PORT)"))
    x.add_argument("--db", help=t("fake expression results (JSON, keys = expression keys); default: <dir>/dev.db.json", "式の偽の返り (JSON・key は契約の式の key)。既定: <dir>/dev.db.json"))
    x.add_argument("--workers", type=int, default=1)
    x.set_defaults(fn=cmd_dev)
    x = dv.add_parser("down", help=t("stop what `dev up` started (by pid file and command line, never by name)", "`dev up` が起こした物を止める (pid の file と command line で。名前では止めない)"))
    x.add_argument("--out", required=True)
    x.set_defaults(fn=cmd_dev)
    g = sub.add_parser("figures", help=t("check or update whole figures", "全体の図の検査と更新")).add_subparsers(dest="sub", metavar="check|emit")
    x = g.add_parser("emit", help=t("update figures from project contracts", "プロジェクトの契約から図を更新する"))
    x.add_argument("project", help=t("directory with *.contract.json and figures/world.json", "*.contract.json と figures/world.json のあるディレクトリ"))
    x.set_defaults(fn=cmd_figures)
    x = g.add_parser("check", help=t("check whole figures from a set of contracts", "契約の集まりから全体の図を調べる"))
    x.add_argument("contracts", nargs="+", metavar="PROJECT|CONTRACT", help=t("project directory, or contract files with --figures", "プロジェクトのディレクトリ、または --figures と契約ファイル"))
    x.add_argument("--figures", help=t("directory with org.json, relation.json, correlation.json, dependency.json", "org.json・relation.json・correlation.json・dependency.json の入った dir"))
    x.set_defaults(fn=cmd_figures)
    h = sub.add_parser("chain", help=t("run the check bundle and build the store of admissible mouths", "検査の束を通して、載せてよい口の集まりを作る")).add_subparsers(dest="sub", metavar="build")
    x = h.add_parser("build", help=t("check the mouths in <dir> (pair.contract.json etc.) and write the store", "<dir> の口 (pair.contract.json など) を検査して store に書く"))
    x.add_argument("dir")
    x.add_argument("--out", default="store")
    x.add_argument("--figures", help=t("directory with the 4 whole figures (without it the result says: no figures)", "全体の図 4 つの入った dir (無ければ、結果に「図が無い」と出る)"))
    x.add_argument("--lib", help=t("binary of the shared parts", "共有の部品の binary"))
    x.add_argument("--since", help=t("previous bundle (a store directory): re-check only the mouths whose contract, flow, binary or tables changed", "前の束 (store の dir): 契約・流れ・口の binary・式の番号が変わった口だけを当て直す"))
    x.add_argument("--timing", action="store_true", help=t("print the time of each stage (contract, flow, conform, ..., whole figures) and per mouth", "段ごと (契約・流れ・conform・...・全体の図) と口 1 つあたりの時間を出す"))
    x.add_argument("--verbose", action="store_true", help=t("also print the raw paths of a refusal", "断りの、生の道も出す"))
    x.set_defaults(fn=cmd_chain)
    s = sub.add_parser("seal", help=t("sign and verify seals", "判を押す・確かめる")).add_subparsers(dest="sub", metavar="keygen|sign|verify")
    x = s.add_parser("keygen", help=t("make a key pair for sealing (keep the secret out of the repository)", "判を押す鍵の組を作る (秘密は repository に置かない)"))
    x.add_argument("--out", required=True)
    x.set_defaults(fn=cmd_seal_keygen)
    x = s.add_parser("sign", help=t("re-run every check on the store and seal it only if all pass", "store の検査を流し直して、全部通れば判を押す"))
    x.add_argument("store")
    x.add_argument("--key", required=True, help=t("secret seed (a 32-byte file)", "秘密の種 (32 byte の file)"))
    x.add_argument("--version", type=int, default=1)
    x.add_argument("--floor", type=int, default=1)
    x.add_argument("--timing", action="store_true", help=t("print the time of the re-run checks, the bundle and the signature", "流し直した検査・束・署名の時間を出す"))
    x.set_defaults(fn=cmd_seal_sign)
    x = s.add_parser("verify", help=t("verify a seal with the public key", "判を、公開鍵で確かめる"))
    x.add_argument("store")
    x.add_argument("--pub", required=True, help=t("public key (a 32-byte file)", "公開鍵 (32 byte の file)"))
    x.set_defaults(fn=cmd_seal_verify)
    rt = sub.add_parser("runtime", help=t("build, start and stop the machine-code runtime (Windows x64 or Linux x86-64)", "機械語の実行系を組む・起こす・止める (Windows x64 または Linux x86-64)")).add_subparsers(dest="sub", metavar="build|start|stop")
    x = rt.add_parser("build", help=t("build an executable that verifies the seal at start (refuses with 31/33/34/35 when the seal or bundle is wrong)", "判を確かめる実行 file を組む (判か束が違えば 31・33・34・35 で組まない)"))
    x.add_argument("store", help=t("bundle directory (SEAL.bin, BUNDLE.bin, BUNDLE.json, lib.blex)", "束の dir"))
    x.add_argument("--out", required=True, help=t("run root directory (bin/ and run/ are made in it)", "置き場の root (bin と run が出来る)"))
    x.add_argument("--pub", required=True, help=t("public key file (32 bytes)", "公開鍵の file"))
    x.add_argument("--floor", type=int, default=1, help=t("oldest allowed seal version", "載せてよい一番古い版"))
    x.add_argument("--tag", default="run")
    x.add_argument("--header-ticket", default=None, help=t("name of the request header that carries the caller's ticket (default x-bled-ticket)", "券を運ぶ要求の header の名前 (既定 x-bled-ticket)"))
    x.add_argument("--header-idem", default=None, help=t("name of the request header that carries the idempotency key (default x-bled-idem; e.g. idempotency-key)", "冪等の鍵を運ぶ要求の header の名前 (既定 x-bled-idem。例: idempotency-key)"))
    x.set_defaults(fn=cmd_runtime)
    x = rt.add_parser("start", help=t("start the runtime built with the same --out (default range 8720-8724)", "組んだ実行系を起こす (ポートの既定範囲は 8720〜8724)"))
    x.add_argument("--out", required=True)
    x.add_argument("--port", type=int, default=_env_port("BLED_PORT", None), help=t("port on 127.0.0.1 (required unless env BLED_PORT is set)", "port (127.0.0.1。環境変数 BLED_PORT が無ければ必須)"))
    x.add_argument("--workers", type=int, default=2)
    x.add_argument("--tag", default="run")
    x.set_defaults(fn=cmd_runtime)
    x = rt.add_parser("stop", help=t("stop what start made (by the pid file and the command line, never by name)", "起こした物を止める (pid の file と command line で。名前では止めない)"))
    x.add_argument("--out", required=True)
    x.add_argument("--tag", default="run")
    x.set_defaults(fn=cmd_runtime)
    x = sub.add_parser("lib", help=t("build the shared library of mouths from source", "共有の部品 (lib) を source から組む")).add_subparsers(dest="sub", metavar="build")
    y = x.add_parser("build", help=t("build the shared library binary and its names table", "lib の binary と名前の表を組む"))
    y.add_argument("--out", required=True, help=t("output file (names go to <file>.names.json)", "出力の file (名前の表は <file>.names.json)"))
    y.set_defaults(fn=cmd_lib)
    x = sub.add_parser("measure", help=t("measurement tools: init / freeze / holdout / mutants / memwatch / selftest", "測りの道具: init / freeze / holdout / mutants / memwatch / selftest"))
    x.add_argument("rest", nargs=argparse.REMAINDER, help=t("command and its arguments, see `bled measure --help`", "命令とその引数 (`bled measure --help`)"))
    x.set_defaults(fn=cmd_measure)
    x = sub.add_parser("guard", help=t("the database-side guard: install / check / attack / selfmod / gen-checks", "DB の側の守り (install / check / attack / gen-checks)"))
    x.add_argument("rest", nargs=argparse.REMAINDER, help=t("command and its arguments, see `bled guard --help`", "命令とその引数 (`bled guard --help`)"))
    x.set_defaults(fn=cmd_guard)
    x = sub.add_parser("demo", help=t("run a sample with simulated replies (--no-db) or a disposable PostgreSQL cluster", "模擬データ (--no-db) か使い捨ての PostgreSQL で見本を試す"))
    x.add_argument("rest", nargs=argparse.REMAINDER, help=t("options, see `bled demo --help`", "引数 (`bled demo --help`)"))
    x.set_defaults(fn=cmd_demo)
    from bled.ingest import command as ingest_command
    ingest = sub.add_parser("ingest", help=t("read source structure and run supported observations", "ソースの構造を読み取り、対応する処理を実行"))
    actions = ingest.add_subparsers(dest="action", required=True)
    export = actions.add_parser("export", help=t("emit a bounded target-language fragment", "対応する観測範囲で他形式のコードを書き出す"))
    export.add_argument("unit")
    export.add_argument("--to", required=True, dest="target")
    export.add_argument("-o", "--output", required=True)
    export.set_defaults(fn=ingest_command)
    for action in ("read", "verify", "observe"):
        cmd = actions.add_parser(action)
        cmd.add_argument("language")
        cmd.add_argument("source")
        if action == "read":
            cmd.add_argument("-o", "--output", required=True)
        elif action == "observe":
            cmd.add_argument("input", help=t("JSON file containing one observation input", "1回分の観測入力を書いたJSONファイル"))
        else:
            cmd.add_argument("unit")
        cmd.set_defaults(fn=ingest_command)
    x = sub.add_parser("wasm", help=t("the WebAssembly entry: selftest / translate / verify / to-python / to-javascript", "WebAssembly の入口: selftest / translate / verify / to-python / to-javascript"))
    x.add_argument("rest", nargs=argparse.REMAINDER, help=t("command and its arguments, see `bled wasm --help`", "命令とその引数 (`bled wasm --help`)"))
    x.set_defaults(fn=cmd_wasm)
    x = sub.add_parser("decompile", help=t("flow <-> readable Python: to-python / to-flow / run", "流れ ⇄ 読める Python: to-python / to-flow / run"))
    x.add_argument("rest", nargs=argparse.REMAINDER, help=t("command and its arguments, see `bled decompile --help`", "命令とその引数 (`bled decompile --help`)"))
    x.set_defaults(fn=cmd_decompile)
    x = sub.add_parser("scan", help=t("scan for words that must not be published", "出してはいけない語の走査"))
    x.add_argument("dir")
    x.add_argument("--words", help=t("word table (JSON with two lists: words and regex)", "語の表 (JSON)。words と regex の 2 つの list を持つ"))
    x.set_defaults(fn=cmd_scan)
    return p


def main(argv=None):
    if argv is None:
        # Redirected CLI output, including the JSON response, is UTF-8 on every OS.
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure") and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    from bled import clihelp
    av = list(sys.argv[1:] if argv is None else argv)
    if av and av[0] in ("demo", "guard", "wasm", "decompile") and len(av) > 1 and av[1] in ("-h", "--help"):
        print(clihelp.block(av[0]) + "\n\n" + t("Options of this command:", "この命令の引数:"))     # the same three parts, then the tool's own list
        av = [av[0]] + av[1:]
        if av[0] == "demo":
            from bled.demo import run as demo_run
            return demo_run(av[1:])
        if av[0] == "guard":
            from bled.guard.__main__ import main as guard_main
            return guard_main(av[1:])
        if av[0] == "wasm":
            from bled.wasm_entry.__main__ import main as wasm_main
            return wasm_main(av[1:])
        if av[0] == "decompile":
            from bled.decompile.__main__ import main as dec_main
            return dec_main(av[1:])
    if av and av[0] == "demo":                  # its own options (--no-db ...) are read by the demo itself
        from bled.demo import run as demo_run
        return demo_run(av[1:])
    p = build_parser()
    clihelp.attach(p)
    a = p.parse_args(av)
    if not getattr(a, "fn", None):
        if av:
            p.error(t("choose a subcommand. Use --help to see the choices.", "サブコマンドが必要。--help で一覧を表示。"))
        print(clihelp.intro())
        p.print_help()
        return 0
    try:
        return a.fn(a)
    except Refused as exc:
        print(M.say(exc), file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(t("cannot read %s: no such file or directory (check the path)", "読めない %s: file か dir が無い (path を確かめる)") % (getattr(exc, "filename", None) or exc), file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError, RecursionError, MemoryError) as exc:
        print(t("cannot read: %s: %s", "読めない: %s: %s") % (type(exc).__name__, M.say(exc)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
