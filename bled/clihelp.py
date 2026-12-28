# -*- coding: utf-8 -*-
"""clihelp.py -- the same shape of --help for every command: what it does (one line), one example, the exit codes.
`attach(parser)` walks the parser tree of bled.cli and sets description and epilog from HELP."""
from __future__ import annotations

import argparse

from bled.i18n import t

STD = "0 = ok, 1 = does not match, 2 = cannot read or cannot run"

# command path -> (what it does, example, exit codes)
HELP = {
    "selftest": ("run every check on the bundled sample and the test vectors", "python -m bled selftest", "0 = all pass, 1 = a check failed, 2 = a check could not run here"),
    "doctor": ("check this machine: Python, OS, signing library, runtimes, PostgreSQL client, ports", "python -m bled doctor", "0 = nothing required is missing, 1 = a required item is missing"),
    "new": ("write an editable project and optionally run its first request locally", "python -m bled new ../shop --run", STD),
    "build": ("check every contract, flow and whole figure and write an unsigned store", "python -m bled build ../shop --out ../shop-store", STD),
    "demo": ("check, seal and run an example with simulated replies or a disposable PostgreSQL cluster", "python -m bled demo --no-db --clean", "0 = all steps passed, 1 = a step failed, 2 = invalid options or work directory"),
    "contract check": ("check the shape and the meaning of one contract file", "python -m bled contract check ../shop/op_0000000001.contract.json", STD),
    "flow check": ("check a flow file against its contract", "python -m bled flow check ../shop/op_0000000001.contract.json ../shop/op_0000000001.flow.json", STD),
    "emit": ("build a mouth binary from a contract and a flow", "python -m bled emit ../shop/op_0000000001.contract.json ../shop/op_0000000001.flow.json --out w   (or: emit --all ../shop --out w)", "0 = written, 2 = cannot emit (the message says why)"),
    "conform": ("compare every path of a mouth binary with its contract and flow", "python -m bled conform C.json F.json w/op_0000000001.mouth.blex --names w/lib.names.json --exprno w/op_0000000001.exprno.json", "0 = same, 1 = differs (3 lines: what, where, fix; --verbose adds the raw paths), 2 = cannot read"),
    "run": ("run a project, a sealed store with --pub, or a single binary with --input in the reference runtime", "python -m bled run ../shop", "0 = ran (any HTTP status), 1 = check failed, 2 = cannot read or run"),
    "dev up": ("check, seal, build and start a directory of contracts and flows on this machine (Windows x64 or Linux x86-64)", "python -m bled dev up ../shop --out ../shop-dev", "0 = up, 1 = refused, 2 = cannot start"),
    "dev down": ("stop what dev up started, by pid file and command line (never by name)", "python -m bled dev down --out ../shop-dev", "0 = stopped or already down, 2 = cannot stop"),
    "figures check": ("check the four figures against all project contracts, or pass --figures DIR and explicit contract paths", "python -m bled figures check ../shop", "0 = all fit, 1 = a rule is broken, 2 = a figure is missing or has the wrong shape"),
    "figures emit": ("update the four figures using every project contract and figures/world.json", "python -m bled figures emit ../shop", "0 = updated or already current, 1 = a rule is broken, 2 = cannot read or write"),
    "chain build": ("run the check bundle over a directory of mouths and write the store of admitted ones", "python -m bled chain build w --out store --figures ../shop/figures --lib lib.blex", "0 = all admitted, 1 = a mouth or a figure was refused (--verbose adds the raw paths), 2 = no mouth could be read"),
    "seal keygen": ("make a key pair for sealing (the secret stays out of the repository)", "python -m bled seal keygen --out ../shop-keys", "0 = written, 2 = cannot write"),
    "seal sign": ("re-run every check on the store and seal it only if all pass", "python -m bled seal sign ../shop-store --key ../shop-keys/seal.priv", "0 = sealed, 1 = not sealed"),
    "seal verify": ("verify the seal, the manifest and every sealed file with the public key", "python -m bled seal verify ../shop-store --pub ../shop-keys/seal.pub", "0 = ok, 1 = changed or not sealed (3 lines: what, where, fix)"),
    "runtime build": ("build an executable that verifies the seal when it starts (Windows x64 or Linux x86-64)", "python -m bled runtime build ../shop-store --out rt --pub ../shop-keys/seal.pub --tag t", "0 = built, 31/33/34/35 = the seal or bundle is wrong, 2 = OS not supported"),
    "runtime start": ("start the runtime built with the same --out", "python -m bled runtime start --out rt --port 8721 --tag t", "0 = started, 2 = cannot start"),
    "runtime stop": ("stop what runtime start made, by pid file and command line", "python -m bled runtime stop --out rt --tag t", "0 = stopped or already down, 2 = cannot stop"),
    "lib build": ("build the shared library of mouths and its names table from source", "python -m bled lib build --out lib.blex", "0 = built"),
    "measure": ("measurement tools: init, freeze, holdout, mutants, memwatch, selftest", "python -m bled measure selftest", "0 = ok; see the tool's own message"),
    "guard": ("the database-side guard: install, check, attack, gen-checks", "python -m bled guard install --port 5440 --db demo", "0 = ok, 1 = a check or an attack was not as expected, 2 = cannot run"),
    "ingest read": ("read source into a structured layer-one unit", "python -m bled ingest read cobol field.cob -o field.json", "0 = read, 2 = cannot read"),
    "ingest observe": ("run one layer-two observation on JSON input", "python -m bled ingest observe sql orders.sql rows.json", "0 = evaluated, 2 = unsupported or invalid input"),
    "ingest export": ("emit a target-language fragment from a supported Bled observation", "python -m bled ingest export fee.json --to python -o fee.py", "0 = emitted, 2 = unsupported or invalid input"),
    "ingest verify": ("compare a saved layer-one unit with its source", "python -m bled ingest verify cobol field.cob field.json", "0 = equal, 1 = different, 2 = cannot read"),
    "wasm": ("the WebAssembly entry: selftest, translate, verify, to-python, to-javascript", "python -m bled wasm selftest", "0 = ok, 1 = a check failed"),
    "decompile": ("turn a flow into readable Python and back: to-python, to-flow, run", "python -m bled decompile to-python examples/notes/op_0000000a03.flow.json", "0 = ok, 1 = refused (the line and the reason are printed)"),
    "scan": ("scan a directory for words that must not be published", "python -m bled scan docs", "0 = no hit, 1 = hits, 2 = bad arguments"),
}

FIRST_FIVE = (
    "Your first five minutes",
    [
        ("python -m bled demo --no-db --clean", "try the sample and check a tampered bundle offline"),
        ("python -m bled new ../shop --run", "create a project and see its first response"),
        ("python -m bled doctor", "see what this machine can run (native runtime on Windows x64 or Linux x86-64)"),
    ],
    "Then follow docs/tutorial.md. `python -m bled <command> --help` shows what a command does, one example and its exit codes.",
)


JA_SPECIAL = {
    "demo": "見本を検査して署名し、模擬データか使い捨ての PostgreSQL で試す",
    "guard": "データベース側の防御を導入して検査する",
    "wasm": "WebAssembly の変換と検証",
    "decompile": "手順と読みやすい Python を相互に変換する",
}


def block(key):
    what, ex, ex_codes = HELP[key]
    what = t(what, JA_SPECIAL.get(key, what))
    return "%s\n\nExample:\n  %s\n\nExit code: %s" % (what, ex, ex_codes)


def attach(parser, path=""):
    """set description / epilog on every command that has an entry in HELP"""
    for act in parser._actions:  # noqa: SLF001
        if isinstance(act, argparse._SubParsersAction):  # noqa: SLF001
            for name, sp in act.choices.items():
                key = (path + " " + name).strip()
                if key in HELP:
                    what, ex, codes = HELP[key]
                    localized = next((opt.help for opt in act._choices_actions if opt.dest == name), what)
                    sp.description = t(what, localized)
                    sp.epilog = "Example:\n  %s\n\nExit code: %s" % (ex, codes)
                    sp.formatter_class = argparse.RawDescriptionHelpFormatter
                attach(sp, key)


def intro():
    title, steps, tail = FIRST_FIVE
    title = t(title, "初めての方へ")
    reasons = t([why for _, why in steps], [
        "見本を試し、変更した束が拒否されることを確認する",
        "プロジェクトを作り、最初の応答を見る",
        "この環境で使える機能を確認する",
    ])
    tail = t(tail, "次は docs/tutorial.ja.md へ。各コマンドの例と終了コードは python -m bled <command> --help で確認できます。")
    lines = [title + ":", ""]
    for (cmd, _), why in zip(steps, reasons):
        lines.append("  %-38s %s" % (cmd, why))
    lines += ["", tail, ""]
    return "\n".join(lines)
