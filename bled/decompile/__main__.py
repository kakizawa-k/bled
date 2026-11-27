# -*- coding: utf-8 -*-
"""python -m bled.decompile to-python <flow file> [-o x.py]
python -m bled.decompile to-flow <x.py> --like <original flow file> [-o flow file]
python -m bled.decompile run <x.py> --contract <contract file> [--db <fake returns file>] [--req <request file>]
(run reads x.py as data, makes a binary of the flow it gives and runs that; it never executes the Python text)
Exit code 0 = done, 1 = refused (the text or the flow says something that has no flow or no binary: the line and the reason
are printed), 2 = an input cannot be read (a file is missing, empty, not JSON or not of the form: one line says which file,
what is wrong and how to fix it, with a smallest example) or wrong usage. No input makes a traceback."""
import argparse
import json
import os
import sys

from bled.decompile import from_python as FP
from bled.decompile import to_python as TP

EX_CONTRACT = "examples/notes/op_0000000a01.contract.json"
EX_FLOW = "examples/notes/op_0000000a01.flow.json"
EX_DB = '{"list_notes": {"status": 0, "cols": ["", "[{\\"id\\":\\"1\\",\\"title\\":\\"hello\\"}]"]}}'
EX_REQ = '{"method": "GET", "path": "/notes"}'


class InputError(Exception):
    """An input cannot be read: the message is one line (file, what is wrong, how to fix it)."""


def _read_text(path, what, example):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        raise InputError("%s: the %s file does not exist: give the path of an existing file%s" % (path, what, example))
    except IsADirectoryError:
        raise InputError("%s: the %s path is a directory: give a file%s" % (path, what, example))
    except UnicodeDecodeError:
        raise InputError("%s: the %s file is not UTF-8 text: save it as UTF-8%s" % (path, what, example))
    except OSError as e:
        raise InputError("%s: the %s file cannot be read (%s): check the path and the permission" % (path, what, e.strerror or e))
    if not text.strip():
        raise InputError("%s: the %s file is empty: it needs content%s" % (path, what, example))
    return text


def _read_json(path, what="JSON", example="", kind=dict):
    text = _read_text(path, what, example)
    try:
        v = json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(ValueError("%s is not JSON" % c)))
    except (ValueError, RecursionError) as e:
        raise InputError("%s: the %s file is not JSON (%s): fix the syntax%s" % (path, what, str(e).split(":")[0][:60], example))
    if kind is not None and not isinstance(v, kind):
        raise InputError("%s: the %s file holds %s, not %s: it must be %s%s"
                         % (path, what, type(v).__name__, kind.__name__, "one JSON object { ... }" if kind is dict else kind.__name__, example))
    return v


def _write(path, text):
    if path:
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        except OSError as e:
            raise InputError("%s: cannot write the output (%s): give a path that can be written" % (path, e.strerror or e))
    else:
        sys.stdout.write(text)


def _refuse(what, e):
    print("refused: %s: %s" % (what, e), file=sys.stderr)
    return 1


def _flow_file(path, what):
    return _read_json(path, what, " (for example %s)" % EX_FLOW)


def cmd_to_python(a):
    flow = _flow_file(a.flow, "flow")
    try:
        src, _meta, stats = TP.to_python(flow)
    except (TP.RoundTripError, ValueError, KeyError, TypeError, AttributeError) as e:
        return _refuse(a.flow, e)
    _write(a.out, src)
    if stats["raw"] or stats["raw_step"]:
        print("note: %d expression(s) and %d step(s) have no Python form and are kept as flow.raw / "
              "flow.raw_step" % (stats["raw"], stats["raw_step"]), file=sys.stderr)
    return 0


def cmd_to_flow(a):
    like = _flow_file(a.like, "--like flow")
    try:
        meta = TP.meta_of(like)
    except (ValueError, AttributeError) as e:
        return _refuse(a.like, e)
    source = _read_text(a.py, "Python", " (the file that to-python wrote)")
    try:
        flow = FP.from_python(source, meta)
    except FP.Unreadable as e:
        print("refused: %s: %s" % (a.py, e), file=sys.stderr)
        return 1
    _write(a.out, json.dumps(flow, ensure_ascii=False, indent=1) + "\n")
    return 0


def _contract(path):
    c = _read_json(path, "contract", " (for example %s)" % EX_CONTRACT)
    need = [k for k in ("trigger", "exprs", "branches", "gates", "input", "texts") if k not in c]
    bad = need or [k for k, t in (("trigger", dict), ("exprs", list), ("branches", list), ("gates", list), ("input", dict)) if not isinstance(c.get(k), t)]
    if bad or not all(k in c["trigger"] for k in ("method", "path")) or not all(isinstance(e, dict) and "key" in e for e in c["exprs"]):
        raise InputError("%s: the contract file is not a contract (missing or wrong: %s): give a *.contract.json file, for example %s"
                         % (path, ", ".join(bad) or "trigger.method / trigger.path / exprs[].key", EX_CONTRACT))
    return c


def _exprno(path, contract, EM):
    side = path[:-len(".contract.json")] + ".exprno.json" if path.endswith(".contract.json") else ""
    if side and os.path.exists(side):
        no = _read_json(side, "expression numbers", "")
    else:
        no = EM.default_exprno(contract)
    keys = {e["key"] for e in contract["exprs"]}
    if not all(isinstance(v, (int, list)) for v in no.values()) or not keys <= set(no):
        raise InputError("%s: the expression numbers do not cover the expressions of the contract (%s): write them again with bled emit, "
                         "or delete this file to use the default numbers" % (side or path, ", ".join(sorted(keys - set(no))) or "wrong value"))
    return no


def _db(path, exprno):
    db = _read_json(path, "fake returns (--db)", ' (smallest example: %s)' % EX_DB)
    own = sorted(k for k in exprno if isinstance(k, str)) + ["ctx", "audit_auth", "audit_perm"]
    unknown = [k for k in db if k not in own and not str(k).isdigit()]
    if unknown:
        raise InputError("%s: the fake returns name %s, which this contract does not have: keep only the expressions of this contract (%s); "
                         "one entry looks like \"%s\": {\"status\": 0, \"cols\": [\"\", \"1\"]}"
                         % (path, ", ".join(repr(k) for k in unknown[:3]), ", ".join(own[:6]), own[0]))
    for k, v in db.items():
        ok = (isinstance(v, dict) and set(v) <= {"status", "cols"} and isinstance(v.get("status", 0), int) and not isinstance(v.get("status", 0), bool)
              and isinstance(v.get("cols", []), list) and all(x is None or isinstance(x, (str, int, float)) for x in v.get("cols", [])))
        if not ok:
            raise InputError("%s: the fake return of %r must be {\"status\": 0, \"cols\": [\"\", \"1\"]} (status a number, cols a list of texts; "
                             "column 0 is the gate mark, empty = pass; a read gives a JSON list of rows in column 1, a write the number of rows)" % (path, k))
    return db


def _req(path, contract):
    if not path:
        return {"method": contract["trigger"]["method"], "path": contract["trigger"]["path"]}
    r = _read_json(path, "request (--req)", " (smallest example: %s)" % EX_REQ)
    types = {"method": str, "path": str, "headers": dict, "ticket": str}
    bad = [k for k in r if k not in types and k != "body"] + [k for k, t in types.items() if k in r and not isinstance(r[k], t)]
    if bad:
        raise InputError("%s: the request file has a wrong or unknown field (%s): it is {\"method\": \"GET\", \"path\": \"/notes\"} with "
                         "optional \"headers\" (an object), \"body\" and \"ticket\"" % (path, ", ".join(bad)))
    return r


def cmd_run(a):
    from bled import runref
    from bled.decompile import runtime as RT
    from bled.emit import emit as EM
    source = _read_text(a.py, "Python", " (the file that to-python wrote)")
    contract = _contract(a.contract)
    exprno = _exprno(a.contract, contract, EM)
    common_path = os.path.join(os.path.dirname(os.path.abspath(EM.__file__)), "..", "contract", "common.json")
    common = _read_json(common_path, "shared contract part", "")
    req = _req(a.req, contract)
    db = _db(a.db, exprno) if a.db else {}
    try:
        r = RT.run(source, contract, exprno, common, runref.req_env(req), runref.db_env(db, exprno))
    except RT.Unsupported as e:
        print("refused: the runtime does not model this: %s" % e, file=sys.stderr)
        return 1
    except FP.Unreadable as e:
        return _refuse(a.py, e)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
        raise InputError("%s: the contract and the Python do not fit each other (%s: %s): check that the Python came from the flow of this "
                         "contract and that the contract file is whole" % (a.contract, type(e).__name__, str(e)[:80]))
    names = {v: k for k, v in exprno.items() if isinstance(v, int)}
    out = {"status": r["status"], "body": r["body"].decode("utf-8", "replace"),
           "calls": [[names.get(no, no), [x.decode("utf-8", "replace") for x in args]] for no, args in r["calls"]]}
    if r.get("stop"):
        out["stop"] = r["stop"]        # the binary stops with no answer (for example its heap is used up): so does the run
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m bled.decompile", description="flow <-> readable Python")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("to-python", help="flow file -> readable Python")
    p.add_argument("flow")
    p.add_argument("-o", "--out")
    p.set_defaults(fn=cmd_to_python)
    p = sub.add_parser("to-flow", help="edited Python -> flow file")
    p.add_argument("py")
    p.add_argument("--like", required=True, help="the flow file the Python came from")
    p.add_argument("-o", "--out")
    p.set_defaults(fn=cmd_to_flow)
    p = sub.add_parser("run", help="run the Python view against fake database returns")
    p.add_argument("py")
    p.add_argument("--contract", required=True)
    p.add_argument("--db")
    p.add_argument("--req")
    p.set_defaults(fn=cmd_run)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except InputError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
