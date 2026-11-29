# -*- coding: utf-8 -*-
"""Runs the Python view the way the sealed binary runs: the text is read with from_python (ast, data only) into the flow, the
emitter (bled.emit) writes the flow as a binary, and the reference runtime (bled.refvm) runs that binary. Nothing here
interprets a flow, so nothing here can mean something else than the binary: the limits (heap, response buffer), the checks
of the input, the columns of a returned row, the order of the checks are the ones of the emitter and of the shared library.

run(source, contract, exprno, common, req, db) -> dict(status, body, calls[, stop])
req = kind -> bytes (the form of bled.runref.req_env), db = expression number -> (status, [columns]) (bled.runref.db_env).
calls = every expression call as (number, [argument bytes]), the form the reference runtime records.
A form that the emitter cannot write yet is refused with Unsupported (the line and the emitter's reason): it is not run by
any other means. stop is set when the binary stops with no answer (for example the heap is used up): status 0, empty body."""
from bled.decompile import from_python as FP
from bled.emit import emit as EM
from bled.refvm import refvm as RV

FUEL = 30_000_000
_LIB = []


class Unsupported(Exception):
    """The Python view says something that has no binary yet (the emitter cannot write it), so it is not run."""


def _lib():
    if not _LIB:
        _LIB.append(RV.LibImage(EM.real_lib()[0]))
    return _LIB[0]


# Advice only (it decides nothing): how to write the statement so that it runs today. Keyed by what the emitter says.
HINTS = (("expression kind 'meth'", "write it without the method call: let the SQL expression of the contract do the work "
          "(lower, trim, replace), or compare the value as it is; method calls will run when the emitter writes them"),
         ("expression kind 'cmp'", "use a comparison only as the condition of an if: `if a != b:` (not inside not / and / or / a value)"),
         ("expression kind 'not'", "use a comparison with the other operator in the if: `if a != b:` instead of `not (a == b)`"),
         ("expression kind 'and'", "nest the ifs: `if a:` then `if b:`"), ("expression kind 'or'", "write two ifs with the same body, one for each side"),
         ("expression kind 'ife'", "write an if / else that sets the name in each branch"),
         ("expression kind 'callfn'", "write the steps of the procedure in place of the call"),
         ("expression kind 'commit'", "delete the call: the binary commits by itself"),
         ("builtin", "rewrite the call using a loop or a supported builtin: " + ", ".join(sorted(EM.BUILTIN_OK))), ("constant of type", "use text, an integer, True, False or None"),
         ("step 'try'", "check the value with an if before the step that can fail"), ("step 'return'", "end with `flow.end(branch='ok', v=...)`"),
         ("the only branches", "give the if a comparison (==, !=, <, >, <=, >=, in, not in): `if x == True:`, `if x != None:`"),
         ("unhashable", "iterate with one name and read the parts with x[0], x[1]"))


def hint(why):
    for key, text in HINTS:
        if key in why:
            return text
    return "write it with names, constants, attributes, [..], {..}, an if on a comparison, and db.* / flow.* calls"


def locate(flow, lines, contract, exprno, common, error):
    """The line of the first top-level statement (of main, then of a procedure) from which the emitter fails the same way."""
    def fails(f):
        try:
            EM.emit(contract, f, exprno, common)
        except Exception as e:  # noqa: BLE001
            return str(e) == error
        return False
    steps = flow["main"]["steps"]
    for k in range(1, len(steps) + 1):
        if fails(dict(flow, main=dict(flow["main"], steps=steps[:k]), procs=[])):
            return lines.get(id(steps[k - 1]), 1)
    for p in flow.get("procs", []):
        for k in range(1, len(p["steps"]) + 1):
            if fails(dict(flow, procs=[dict(p, steps=p["steps"][:k])])):
                return lines.get(id(p["steps"][k - 1]), 1)
    return 1


def build(source, contract, exprno, common):
    """Text -> (binary, flow). Raises FP.Unreadable (the text has no flow) or Unsupported (the flow has no binary yet)."""
    lines = {}
    flow = FP.from_python(source, lines=lines)
    try:
        raw, _names = EM.emit(contract, flow, exprno, common)
    except Exception as e:  # noqa: BLE001
        why = str(e) if isinstance(e, EM.EmitError) else "%s: %s" % (type(e).__name__, e)
        raise Unsupported("line %d: this form cannot be made into a binary yet, so it is not run (%s). To run it now: %s"
                          % (locate(flow, lines, contract, exprno, common, str(e)), why, hint(why)))
    return raw, flow


def run(source, contract, exprno, common, req, db):
    raw, _flow = build(source, contract, exprno, common)
    r = RV.run(raw, _lib(), FUEL, req=req, db=db)
    if r["verify"][0]:
        raise Unsupported("the binary made from this text does not verify: %s" % (r["verify"],))
    out = dict(status=r["status"], body=bytes(r["body"]), calls=[(no, [bytes(a) for a in args]) for no, args in r["calls"]])
    if r["stop"]:
        out["stop"] = r["stop"]
    return out
