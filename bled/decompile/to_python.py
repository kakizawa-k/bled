# -*- coding: utf-8 -*-
"""Flow (the JSON source of truth) -> readable Python.

to_python(flow) -> (source, meta, stats)
One flow step becomes one Python statement; one flow expression becomes one Python expression.
Expression calls are written db.rows / db.write / db.audit / ..., things that come from the request
or the contract are written flow.*, and procedures of the flow are written fns.*.
meta holds what a Python statement cannot carry (header keys of the flow, extra keys of a step).
A head that is not in the tables below falls back to flow.raw(...) / flow.raw_step(...): the round trip
still holds, and the fallback is counted in stats.
The tables are data: no rule here depends on an operation name or an expression number."""
import json
import keyword
import math
import unicodedata

RESERVED = {"flow", "db", "fns", "main"}
CMP_HEADS = ("==", "!=", "<", "<=", ">", ">=", "is", "isnot", "in", "notin")
CMP_TXT = {"isnot": "is not", "notin": "not in"}
DB_HEADS = {"rows": 4, "write": 3, "audit": 3, "outbox": 3, "enqueue": 3}
NULLARY = ("ctx", "commit")
# flow.<head>(...) expressions: head -> kinds of the arguments (E = expression, J = plain value)
GENERIC = {"first": "E", "one": "E", "col0": "E", "str": "E", "neg": "E", "fmt": "EJ", "isinst": "EJ", "gad": "EJE",
           "sl": "EEE", "bin": "JEE", "role": "J"}
STEP_GENERIC = ("end", "fail", "gate", "check", "authz", "todo")
STEP_EXPR_KEYS = ("v", "det")
CANON = {"set": {"op", "to", "v"}, "setitem": {"op", "on", "key", "v"},
         "if": {"op", "cond", "then", "else"}, "for": {"op", "to", "in", "do"},
         "try": {"op", "do", "catch", "else"}, "return": {"op", "v"}, "do": {"op", "v"},
         "in": {"op", "field", "to"}, "body": {"op", "to", "fields"}}
LIMIT = 100
HEADER = "# Python view of a flow. One step = one statement. Edit it, then turn it back with to-flow."

# Test-only fault switch: the name of one wrong rule (see FAULTS). None = correct rules.
FAULT = None
FAULTS = ("cmp_eq_ne", "and_or", "not_drop", "if_neg", "const_trunc", "db_args_rev", "dict_drop")


class Fallback(Exception):
    pass


class RoundTripError(ValueError):
    """The Python view of a flow would not read back as the same flow: nothing is written."""


def _stable(s):
    """Python reads an identifier through NFKC. A spelling that NFKC changes would be read as another name
    (two names of a flow could become one), so it is never written as an identifier."""
    return unicodedata.normalize("NFKC", s) == s


def is_name(s):
    return (isinstance(s, str) and s.isidentifier() and not keyword.iskeyword(s) and s not in RESERVED
            and _stable(s))


def is_attr(s):
    return isinstance(s, str) and s.isidentifier() and not keyword.iskeyword(s) and _stable(s)


def lit(v):
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        raise Fallback()
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join("%r: %s" % (k, lit(x)) for k, x in v.items()) + "}"
    return repr(v)


STATS = {"raw": 0, "raw_step": 0}


def X(e):
    try:
        return X1(e)
    except (Fallback, IndexError, TypeError, KeyError, ValueError):
        STATS["raw"] += 1
        return "flow.raw(%s)" % lit(e)


def atom(e):
    s = X(e)
    simple = isinstance(e, list) and e and e[0] in ("l", "ga", "gi", "meth", "callfn", "builtin", "list")
    if (simple or s.startswith("flow.") or s.startswith("db.")) and not s.startswith("{"):
        return s
    return "(" + s + ")"


def opnd(e):
    return X(e) if (isinstance(e, list) and e and e[0] == "c") else atom(e)


def args(a):
    if not isinstance(a, list):
        raise Fallback()
    return ", ".join(X(x) for x in a)


def X1(e):
    if not (isinstance(e, list) and e and isinstance(e[0], str)):
        raise Fallback()
    h, n = e[0], len(e)
    if h == "c" and n == 2:
        v = e[1]
        if FAULT == "const_trunc" and isinstance(v, str) and v:
            return repr(v[:-1])
        plain_num = (isinstance(v, (int, float)) and not isinstance(v, bool)
                     and v >= 0 and v != float("inf")
                     and not (isinstance(v, float) and math.copysign(1.0, v) < 0))
        if v is None or isinstance(v, (bool, str)) or plain_num:
            return repr(v)
        return "flow.c(%s)" % lit(v)
    if h == "l" and n == 2:
        return e[1] if is_name(e[1]) else "flow.l(%s)" % lit(e[1])
    if h in NULLARY and n == 1:
        return "flow.%s()" % h
    if h == "dict" and n == 2 and all(isinstance(p, list) and len(p) == 2 for p in e[1]):
        pairs = e[1][:-1] if FAULT == "dict_drop" else e[1]
        return "{" + ", ".join("%s: %s" % (X(k), X(v)) for k, v in pairs) + "}"
    if h == "list" and n == 2:
        return "[" + args(e[1]) + "]"
    if h == "ga" and n == 3 and is_attr(e[2]):
        return "%s.%s" % (atom(e[1]), e[2])
    if h == "gi" and n == 3:
        return "%s[%s]" % (atom(e[1]), X(e[2]))
    if h == "cmp" and n == 4 and e[1] in CMP_HEADS:
        op = e[1]
        if FAULT == "cmp_eq_ne":
            op = {"==": "!=", "!=": "=="}.get(op, op)
        return "(%s %s %s)" % (opnd(e[2]), CMP_TXT.get(op, op), opnd(e[3]))
    if h == "bin" and n == 4 and e[1] in ("-", "%"):
        return "(%s %s %s)" % (opnd(e[2]), e[1], opnd(e[3]))
    if h in ("and", "or") and n == 2 and isinstance(e[1], list) and len(e[1]) >= 2:
        word = {"and": "or", "or": "and"}[h] if FAULT == "and_or" else h
        return "(" + (" %s " % word).join(opnd(x) for x in e[1]) + ")"
    if h == "not" and n == 2:
        return ("(%s)" if FAULT == "not_drop" else "(not %s)") % opnd(e[1])
    if h == "ife" and n == 4:
        return "(%s if %s else %s)" % (opnd(e[2]), opnd(e[1]), opnd(e[3]))
    if h == "meth" and n == 4 and is_attr(e[1]):
        return "%s.%s(%s)" % (atom(e[2]), e[1], args(e[3]))
    if h == "builtin" and n == 3 and is_name(e[1]):
        return "%s(%s)" % (e[1], args(e[2]))
    if h == "callfn" and n == 3 and is_attr(e[1]):
        return "fns.%s(%s)" % (e[1], args(e[2]))
    if h in DB_HEADS and n == DB_HEADS[h] and isinstance(e[1], str) and isinstance(e[2], list):
        a = e[2][::-1] if FAULT == "db_args_rev" else e[2]
        return "db.%s(%s, [%s]%s)" % (h, lit(e[1]), args(a), (", " + lit(e[3])) if n == 4 else "")
    if h in GENERIC and n == 1 + len(GENERIC[h]):
        parts = [X(a) if k == "E" else lit(a) for k, a in zip(GENERIC[h], e[1:])]
        return "flow.%s(%s)" % (h, ", ".join(parts))
    raise Fallback()


def body(steps, ind, path, meta, out):
    n0 = len(out)
    for i, s in enumerate(steps):
        S(s, ind, "%s/%d" % (path, i), meta, out)
    if len(out) == n0:
        out.append(ind + "pass")


def S(s, ind, path, meta, out):
    n0 = len(out)
    raw0 = STATS["raw"]
    try:
        S1(s, ind, path, meta, out)
    except (Fallback, IndexError, TypeError, KeyError, ValueError, AttributeError):
        del out[n0:]
        STATS["raw"] = raw0
        STATS["raw_step"] += 1
        out.append(ind + "flow.raw_step(%s)" % lit(s))


def S1(s, ind, path, meta, out):
    op = s["op"]
    if op in CANON:
        extra = {k: v for k, v in s.items() if k not in CANON[op]}
        if op != "return" and set(s) - set(extra) != CANON[op]:
            raise Fallback()
        if extra:
            # the keys travel in the code: the statement is wrapped in `with flow.keys({...}):`, so that they stay
            # with it when it is moved or deleted and survive any tool that rewrites the code (a comment would not).
            # lit() refuses (Fallback below) a key that JSON cannot carry.
            out.append(ind + "with flow.keys(%s):" % lit(extra))
            ind = ind + "    "
    if op == "set" and is_name(s["to"]):
        out.append(ind + "%s = %s" % (s["to"], X(s["v"])))
    elif op == "setitem":
        out.append(ind + "%s[%s] = %s" % (atom(s["on"]), X(s["key"]), X(s["v"])))
    elif op == "if":
        out.append(ind + ("if not %s:" if FAULT == "if_neg" else "if %s:") % X(s["cond"]))
        body(s["then"], ind + "    ", path + "/then", meta, out)
        if s["else"]:
            out.append(ind + "else:")
            body(s["else"], ind + "    ", path + "/else", meta, out)
    elif op == "for" and (is_name(s["to"]) or (isinstance(s["to"], list) and len(s["to"]) >= 2
                                               and all(is_name(t) for t in s["to"]))):
        to = s["to"] if isinstance(s["to"], str) else ", ".join(s["to"])
        out.append(ind + "for %s in %s:" % (to, X(s["in"])))
        body(s["do"], ind + "    ", path + "/do", meta, out)
    elif op == "try" and s["catch"] and all(
            set(c) == {"types", "as", "do"} and c["types"] and all(is_attr(t) for t in c["types"])
            and (c["as"] is None or is_name(c["as"])) for c in s["catch"]):
        out.append(ind + "try:")
        body(s["do"], ind + "    ", path + "/do", meta, out)
        for i, c in enumerate(s["catch"]):
            alias = (" as " + c["as"]) if c["as"] else ""
            out.append(ind + "except (%s,)%s:" % (", ".join(c["types"]), alias))
            body(c["do"], ind + "    ", "%s/catch/%d" % (path, i), meta, out)
        if s["else"]:
            out.append(ind + "else:")
            body(s["else"], ind + "    ", path + "/else", meta, out)
    elif op == "return":
        out.append(ind + ("return %s" % X(s["v"]) if "v" in s else "return"))
    elif op == "do":
        out.append(ind + X(s["v"]))
    elif op == "in" and is_name(s["to"]):
        out.append(ind + "%s = flow.input(%s)" % (s["to"], lit(s["field"])))
    elif op == "body" and is_name(s["to"]):
        out.append(ind + "%s = flow.body(%s)" % (s["to"], lit(s["fields"])))
    elif op in STEP_GENERIC and all(is_attr(k) for k in s):
        kv = ["%s=%s" % (k, X(v) if k in STEP_EXPR_KEYS else lit(v)) for k, v in s.items() if k != "op"]
        out.append(ind + "flow.%s(%s)" % (op, ", ".join(kv)))
    else:
        raise Fallback()


def _spans(line):
    """Bracket pairs at depth 0 of a line: [(open index, close index)]. Quotes are skipped."""
    out, stack, q, i = [], [], None, 0
    while i < len(line):
        ch = line[i]
        if q:
            if ch == "\\":
                i += 1
            elif ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch == "#":
            break
        elif ch in "([{":
            stack.append(i)
        elif ch in ")]}" and stack:
            o = stack.pop()
            if not stack:
                out.append((o, i))
        i += 1
    return out


def _split_commas(text):
    out, depth, q, start, i = [], 0, None, 0, 0
    while i < len(text):
        ch = text[i]
        if q:
            if ch == "\\":
                i += 1
            elif ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(text[start:i].strip())
            start = i + 1
        i += 1
    out.append(text[start:].strip())
    return out


def wrap(line, limit=LIMIT):
    """Breaks a long statement inside its widest bracket pair (Python reads it as the same statement)."""
    if len(line) <= limit:
        return [line]
    spans = _spans(line)
    if not spans:
        return [line]
    o, c = max(spans, key=lambda p: p[1] - p[0])
    ind = line[:len(line) - len(line.lstrip())]
    items = _split_commas(line[o + 1:c])
    trailing = len(items) > 1 and items[-1] == ""
    if trailing:
        items = items[:-1]
    if not any(items):
        return [line]
    out = [line[:o + 1]]
    for i, it in enumerate(items):
        comma = "," if (i < len(items) - 1 or trailing) else ""
        out += wrap(ind + "    " + it + comma, limit)
    tail = ind + line[c:]
    out += wrap(tail, limit) if (len(tail) > limit and len(tail) < len(line)) else [tail]
    return out


def meta_of(flow):
    """What the Python text cannot carry and a statement does not own: the header keys of the flow, whether it has
    procs, and the order of its keys."""
    return {"top": {k: v for k, v in flow.items() if k not in ("main", "procs")},
            "has_procs": "procs" in flow, "order": list(flow)}


def canon(x, path="flow"):
    """The flow as one JSON text (sorted keys, ASCII) so that 1, 1.0 and true differ. Raises ValueError on a value
    that a JSON file could not hold."""
    try:
        return json.dumps(x, sort_keys=True, ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError) as e:
        raise ValueError("%s holds a value that a flow file cannot hold: %s" % (path, e))


def diffs(a, b, path="flow", out=None, limit=3):
    """The first places where two flows differ: [(path, what)]."""
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a:
            if k not in b:
                out.append(("%s/%s" % (path, k), "only in the original: %.60r" % (a[k],)))
        for k in b:
            if k not in a:
                out.append(("%s/%s" % (path, k), "only in the read-back: %.60r" % (b[k],)))
        for k in a:
            if k in b:
                diffs(a[k], b[k], "%s/%s" % (path, k), out, limit)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            diffs(x, y, "%s/%d" % (path, i), out, limit)
    elif type(a) is not type(b) or a != b:
        out.append((path, "%.60r became %.60r" % (a, b)))
    return out[:limit]


def to_python(flow, verify=True, wrap_lines=True):
    """Returns (source, meta, stats). See _to_python; a value that no form can carry (NaN, infinity) is refused."""
    try:
        return _to_python(flow, verify, wrap_lines)
    except Fallback:
        raise RoundTripError("a value of the flow (NaN, infinity) cannot be written in the Python view or in a flow "
                             "file: fix the flow file")
    except RecursionError:
        raise RoundTripError("the flow is nested too deeply for the Python view")


def _to_python(flow, verify, wrap_lines=True):
    """Returns (source, meta, stats). With verify (the default) the text is read back with from_python and must give
    the same flow; otherwise RoundTripError names the place that differs and nothing is returned."""
    STATS.update(raw=0, raw_step=0)
    if not isinstance(flow, dict) or not isinstance(flow.get("main"), dict) or not isinstance(flow["main"].get("steps"), list):
        raise ValueError("the flow has no main.steps: fix the flow file")
    meta = meta_of(flow)
    out = []
    out.append("def main():")
    extra = {k: v for k, v in flow["main"].items() if k != "steps"}
    if extra:
        out.append("    flow.keys(%s)" % lit(extra))      # the keys of a def: its first statement
    body(flow["main"]["steps"], "    ", "main", meta, out)
    for i, p in enumerate(flow.get("procs", [])):
        ok = (is_name(p.get("name")) and isinstance(p.get("params"), list)
              and all(is_name(a) for a in p["params"]) and len(set(p["params"])) == len(p["params"])
              and isinstance(p.get("steps"), list))
        if not ok:
            raise ValueError("procedure %d of the flow has no usable name, params or steps (a name must be a Python "
                             "identifier that NFKC leaves as it is): fix the flow file" % i)
        out.append("")
        out.append("")
        extra = {k: v for k, v in p.items() if k not in ("name", "params", "steps")}
        out.append("def %s(%s):" % (p["name"], ", ".join(p["params"])))
        if extra:
            out.append("    flow.keys(%s)" % lit(extra))
        body(p["steps"], "    ", "procs/%d" % i, meta, out)
    lines = [HEADER, ""]
    if wrap_lines:
        for ln in out:
            lines += wrap(ln)
    else:
        lines += out
    source = "\n".join(lines) + "\n"
    stats = dict(STATS)
    if verify:
        from bled.decompile import from_python as FP
        try:
            back = FP.read(source, meta)
            same = canon(back) == canon(flow) and list(back) == list(flow)
            where = [] if same else diffs(flow, back)
        except (FP.Unreadable, ValueError, RecursionError) as e:
            raise RoundTripError("the Python view does not read back: %s" % e)
        if not same:
            raise RoundTripError("the Python view does not read back as the same flow: " + "; ".join(
                "%s: %s" % w for w in where or [("flow", "the order of the keys differs")]))
    return source, meta, stats
