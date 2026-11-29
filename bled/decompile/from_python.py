# -*- coding: utf-8 -*-
"""Readable Python (the form to_python writes, possibly edited by a person) -> flow.

from_python(source, meta) -> flow
Only the forms that have a flow counterpart are accepted. Anything else is refused with
Unreadable("line N: reason"): the flow has no such statement, so nothing is guessed.
meta comes from to_python of the original flow (header keys of the flow, whether it has procs, key order).
The keys of a step that Python cannot show travel in a note at the end of the first line of the statement
("# flow-keys: {...}"), so they move, vanish or stay with that statement and never with a position.
The text is never run: it is read with ast and turned into data only. The result is checked: the flow, written
as Python again and read again, must be the same flow (otherwise Unreadable says where it differs)."""
import ast
import io
import re
import tokenize
import unicodedata

from bled.decompile import to_python as TP

CMP_NODE = {"==": ast.Eq, "!=": ast.NotEq, "<": ast.Lt, "<=": ast.LtE, ">": ast.Gt, ">=": ast.GtE,
            "is": ast.Is, "isnot": ast.IsNot, "in": ast.In, "notin": ast.NotIn}
CMP_R = {v: k for k, v in CMP_NODE.items()}

# Test-only fault switch: the name of one wrong rule (see FAULTS). None = correct rules.
FAULT = None
FAULTS = ("r_cmp_swap", "r_else_drop", "r_not_drop", "r_lt_le", "r_args_drop")


class Unreadable(Exception):
    pass


NOTE_RE = re.compile(r"#\s*flow-keys\s*:")


def _ln(node):
    return getattr(node, "lineno", "?")


def _plain(v, node):
    """A value of a flow file: text, number (finite), True, False, None, list, dict with text keys."""
    if v is None or isinstance(v, (bool, str, int)):
        return v
    if isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")):
        return v
    if isinstance(v, (list, tuple)):
        return [_plain(x, node) for x in v]
    if isinstance(v, dict) and all(isinstance(k, str) for k in v):
        return {k: _plain(x, node) for k, x in v.items()}
    raise Unreadable("line %s: this value (%s) cannot be written in a flow file: use text, a finite number, "
                     "True, False, None, a list or a dict with text keys" % (_ln(node), type(v).__name__))


def L(node):
    for d in ast.walk(node):
        if isinstance(d, ast.Dict):
            ks = [k.value for k in d.keys if isinstance(k, ast.Constant)]
            if len(ks) != len(set(map(repr, ks))):
                raise Unreadable("line %s: a plain value names the same key twice: the second would silently replace "
                                 "the first" % _ln(d))
    try:
        v = ast.literal_eval(node)
    except Exception:
        raise Unreadable("line %s: this place takes a plain value (text, number, list, dict), "
                         "not an expression: write the value itself" % _ln(node))
    return _plain(v, node)


def R(n):
    if isinstance(n, ast.Constant):
        if isinstance(n.value, (bytes, complex)) or n.value is Ellipsis:
            raise Unreadable("line %s: the flow has no %s constant: use text, a number, True, False "
                             "or None" % (_ln(n), type(n.value).__name__))
        return ["c", _plain(n.value, n)]
    if isinstance(n, ast.Name):
        return ["l", n.id]
    if isinstance(n, ast.Dict) and all(k is not None for k in n.keys):
        return ["dict", [[R(k), R(v)] for k, v in zip(n.keys, n.values)]]
    if isinstance(n, ast.List):
        return ["list", [R(x) for x in n.elts]]
    if isinstance(n, ast.Attribute):
        return ["ga", R(n.value), n.attr]
    if isinstance(n, ast.Subscript) and not isinstance(n.slice, ast.Slice):
        return ["gi", R(n.value), R(n.slice)]
    if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in CMP_R:
        op = CMP_R[type(n.ops[0])]
        a, b = R(n.left), R(n.comparators[0])
        if FAULT == "r_cmp_swap":
            a, b = b, a
        if FAULT == "r_lt_le":
            op = {"<": "<=", ">": ">=", "==": "!="}.get(op, op)
        return ["cmp", op, a, b]
    if isinstance(n, ast.BoolOp):
        return ["and" if isinstance(n.op, ast.And) else "or", [R(v) for v in n.values]]
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Sub, ast.Mod)):
        return ["bin", "-" if isinstance(n.op, ast.Sub) else "%", R(n.left), R(n.right)]
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
        return R(n.operand) if FAULT == "r_not_drop" else ["not", R(n.operand)]
    if (isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub)
            and isinstance(n.operand, ast.Constant)
            and isinstance(n.operand.value, (int, float))
            and not isinstance(n.operand.value, bool)):
        return ["c", _plain(-n.operand.value, n)]
    if isinstance(n, ast.IfExp):
        return ["ife", R(n.test), R(n.body), R(n.orelse)]
    if isinstance(n, ast.Call) and not n.keywords:
        f = n.func
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in ("flow", "db", "fns"):
            who, h = f.value.id, f.attr
            if who == "fns":
                return ["callfn", h, [R(a) for a in n.args]]
            if who == "db":
                if h not in TP.DB_HEADS:
                    raise Unreadable("line %d: db.%s is not a kind of expression call: use one of %s"
                                     % (n.lineno, h, ", ".join("db." + k for k in sorted(TP.DB_HEADS))))
                if len(n.args) != TP.DB_HEADS[h] - 1 or not isinstance(n.args[1], ast.List):
                    raise Unreadable("line %d: write db.%s('<expression key>', [arguments]%s)"
                                     % (n.lineno, h, ", [column types]" if TP.DB_HEADS[h] == 4 else ""))
                a = [R(x) for x in n.args[1].elts]
                if FAULT == "r_args_drop":
                    a = a[:-1]
                return [h, L(n.args[0]), a] + ([L(n.args[2])] if TP.DB_HEADS[h] == 4 else [])
            if h in TP.NULLARY and not n.args:
                return [h]
            if h == "raw" and len(n.args) == 1:
                return L(n.args[0])
            if h in ("c", "l") and len(n.args) == 1:
                return [h, L(n.args[0])]
            if h in TP.GENERIC and len(n.args) == len(TP.GENERIC[h]):
                return [h] + [R(a) if k == "E" else L(a) for k, a in zip(TP.GENERIC[h], n.args)]
            raise Unreadable("line %d: flow.%s(...) with %d argument(s) is not an expression of the flow"
                             % (n.lineno, h, len(n.args)))
        if isinstance(f, ast.Attribute):
            return ["meth", f.attr, R(f.value), [R(a) for a in n.args]]
        if isinstance(f, ast.Name):
            return ["builtin", f.id, [R(a) for a in n.args]]
    raise Unreadable("line %s: the flow has no expression of the form %s: rewrite it with names, "
                     "constants, attributes, [..], {..}, comparisons, and/or/not, and db.* / flow.* calls"
                     % (_ln(n), type(n).__name__))




_POS = None          # id(step) -> line, filled by read() when it is given a dict


def steps_of(stmts):
    if len(stmts) == 1 and isinstance(stmts[0], ast.Pass):
        return []
    out = [T(s) for s in stmts]
    if _POS is not None:
        for st, d in zip(stmts, out):
            _POS[id(d)] = st.lineno
    return out


def flow_call(v, names):
    return (isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and isinstance(v.func.value, ast.Name)
            and v.func.value.id == "flow" and v.func.attr in names)


def keys_call(v):
    return flow_call(v, ("keys",)) and len(v.args) == 1 and not v.keywords


def keys_of(call):
    x = L(call.args[0])
    if not isinstance(x, dict) or not x:
        raise Unreadable("line %d: flow.keys takes one dict with at least one key: remove it if there is no key"
                         % call.lineno)
    return x


def T(s):
    """One statement -> one step. `with flow.keys({...}):` around one statement gives that step its extra keys."""
    if isinstance(s, ast.With):
        if (len(s.items) != 1 or s.items[0].optional_vars is not None or not keys_call(s.items[0].context_expr)
                or len(s.body) != 1 or isinstance(s.body[0], ast.With)):
            raise Unreadable("line %d: with is only `with flow.keys({...}):` around exactly one statement" % s.lineno)
        extra = keys_of(s.items[0].context_expr)
        d, carries = T1(s.body[0])
        if not carries:
            raise Unreadable("line %d: flow.keys belongs around a plain assignment, if, for, try, return or "
                             "expression statement: this one is not (write the key as an argument)" % s.lineno)
        clash = [k for k in extra if k in d]
        if clash:
            raise Unreadable("line %d: flow.keys names %s, which the statement already says"
                             % (s.lineno, ", ".join(sorted(clash))))
        d.update(extra)
        return d
    return T1(s)[0]


def T1(s):
    if isinstance(s, ast.Assign) and len(s.targets) == 1:
        t, v = s.targets[0], s.value
        if isinstance(t, ast.Name):
            if t.id in TP.RESERVED:
                raise Unreadable("line %d: the name %s is reserved: pick another name" % (s.lineno, t.id))
            if flow_call(v, ("input",)) and len(v.args) == 1 and not v.keywords:
                return {"op": "in", "field": L(v.args[0]), "to": t.id}, True
            if flow_call(v, ("body",)) and len(v.args) == 1 and not v.keywords:
                return {"op": "body", "to": t.id, "fields": L(v.args[0])}, True
            return {"op": "set", "to": t.id, "v": R(v)}, True
        if isinstance(t, ast.Subscript) and not isinstance(t.slice, ast.Slice):
            return {"op": "setitem", "on": R(t.value), "key": R(t.slice), "v": R(v)}, True
    if isinstance(s, ast.If):
        orelse = steps_of(s.orelse) if s.orelse else []
        if FAULT == "r_else_drop":
            orelse = []
        return {"op": "if", "cond": R(s.test), "then": steps_of(s.body), "else": orelse}, True
    if isinstance(s, ast.For) and not s.orelse:
        if isinstance(s.target, ast.Name):
            if s.target.id in TP.RESERVED:
                raise Unreadable("line %d: the name %s is reserved: pick another name" % (s.lineno, s.target.id))
            to = s.target.id
        elif isinstance(s.target, ast.Tuple) and len(s.target.elts) >= 2 and all(isinstance(x, ast.Name) for x in s.target.elts):
            to = [x.id for x in s.target.elts]
            for nm_ in to:
                if nm_ in TP.RESERVED:
                    raise Unreadable("line %d: the name %s is reserved: pick another name" % (s.lineno, nm_))
        else:
            raise Unreadable("line %d: the target of for must be a name or names" % s.lineno)
        return {"op": "for", "to": to, "in": R(s.iter), "do": steps_of(s.body)}, True
    if isinstance(s, ast.Try) and not s.finalbody and s.handlers and all(
            (isinstance(h.type, ast.Name)
             or (isinstance(h.type, ast.Tuple) and h.type.elts and all(isinstance(x, ast.Name) for x in h.type.elts)))
            for h in s.handlers):
        for h in s.handlers:
            if h.name is not None and h.name in TP.RESERVED:
                raise Unreadable("line %d: the name %s is reserved: pick another name" % (h.lineno, h.name))
        return {"op": "try", "do": steps_of(s.body),
                "catch": [{"types": ([h.type.id] if isinstance(h.type, ast.Name) else [x.id for x in h.type.elts]),
                           "as": h.name, "do": steps_of(h.body)}
                          for h in s.handlers],
                "else": steps_of(s.orelse) if s.orelse else []}, True
    if isinstance(s, ast.Return):
        return ({"op": "return", "v": R(s.value)} if s.value is not None else {"op": "return"}), True
    if isinstance(s, ast.Expr):
        v = s.value
        if flow_call(v, ("raw_step",)) and len(v.args) == 1 and not v.keywords:
            return L(v.args[0]), False
        if flow_call(v, TP.STEP_GENERIC) and not v.args:
            d = {"op": v.func.attr}
            for kw in v.keywords:
                if kw.arg is None:
                    raise Unreadable("line %d: write the arguments as name=value" % s.lineno)
                d[kw.arg] = R(kw.value) if kw.arg in TP.STEP_EXPR_KEYS else L(kw.value)
            return d, False
        return {"op": "do", "v": R(v)}, True
    raise Unreadable("line %d: the flow has no statement of the form %s: use assignment, if/else, for, "
                     "an expression call, or a flow.* step" % (s.lineno, type(s).__name__))


def scan(source):
    """The tokens say what the tree does not: a name that NFKC would change, and a comment in the retired
    note form (the keys of a step travel in `with flow.keys({...}):` now, which no tool drops)."""
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError) as e:
        raise Unreadable("line %s: cannot read the text: %s" % (getattr(e, "lineno", "?") or "?", e))
    for t in toks:
        if t.type == tokenize.NAME:
            n = unicodedata.normalize("NFKC", t.string)
            if n != t.string:
                raise Unreadable("line %d: the name %r is changed by NFKC to %r, and Python would read it as %r (two "
                                 "names could become one): write %r or another name"
                                 % (t.start[0], t.string, n, n, n))
        elif t.type == tokenize.COMMENT and NOTE_RE.match(t.string):
            raise Unreadable("line %d: a flow-keys comment is no longer read (a tool can drop a comment and the "
                             "keys with it): write the keys as `with flow.keys({...}):` around the statement"
                             % t.start[0])


def def_keys(f):
    """The keys of a def are its first statement `flow.keys({...})`. Returns (keys or None, the other statements)."""
    b = f.body
    if b and isinstance(b[0], ast.Expr) and keys_call(b[0].value):
        return keys_of(b[0].value), b[1:]
    return None, b


def read(source, meta=None, lines=None):
    """Python in the form to_python writes -> flow, without the check of the result (see from_python).
    lines: a dict that receives id(step) -> the line of its statement (for messages about a step)."""
    global _POS
    _POS = lines
    try:
        return _read(source, meta)
    finally:
        _POS = None


def _read(source, meta):
    meta = meta or {}
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        raise Unreadable("line %s: not valid Python: %s" % (e.lineno, e.msg))
    except (ValueError, RecursionError, MemoryError) as e:
        raise Unreadable("line 1: cannot read the text: %s" % (e,))
    scan(source)
    fns = list(tree.body)
    for n in fns:
        if not isinstance(n, ast.FunctionDef) or n.decorator_list:
            raise Unreadable("line %s: the top level takes only def main() and the procedures of the flow: "
                             "move this statement into main()" % _ln(n))
    if not fns or fns[0].name != "main":
        raise Unreadable("line 1: the first definition must be def main() with no parameters")
    a0 = fns[0].args
    if a0.args or a0.vararg or a0.kwarg or a0.kwonlyargs or a0.posonlyargs or a0.defaults:
        raise Unreadable("line 1: the first definition must be def main() with no parameters")
    flow = dict(meta.get("top", {}))
    try:
        extra, body = def_keys(fns[0])
        main = dict(steps=steps_of(body))
        if extra:
            if "steps" in extra:
                raise Unreadable("line %d: flow.keys names steps" % fns[0].lineno)
            main = dict(extra, **main)
        flow["main"] = main
        procs, seen = [], {"main"}
        for f in fns[1:]:
            a = f.args
            if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or a.defaults:
                raise Unreadable("line %d: a procedure takes plain positional parameters only" % f.lineno)
            if f.name in TP.RESERVED or f.name in seen:
                raise Unreadable("line %d: the name %s is reserved or defined twice: pick another name"
                                 % (f.lineno, f.name))
            seen.add(f.name)
            ps = [x.arg for x in a.args]
            for nm_ in ps:
                if nm_ in TP.RESERVED:
                    raise Unreadable("line %d: the name %s is reserved: pick another name" % (f.lineno, nm_))
            if len(set(ps)) != len(ps):
                raise Unreadable("line %d: a parameter name is used twice" % f.lineno)
            extra, body = def_keys(f)
            p = dict(name=f.name, params=ps, steps=steps_of(body))
            if extra:
                clash = [k for k in extra if k in p]
                if clash:
                    raise Unreadable("line %d: flow.keys names %s" % (f.lineno, ", ".join(clash)))
                p.update(extra)
            procs.append(p)
    except RecursionError:
        raise Unreadable("line 1: the text is nested too deeply to read")
    if procs or meta.get("has_procs", True):
        flow["procs"] = procs
    key_order = list(meta.get("order") or [])
    if key_order:
        flow = {k: flow[k] for k in key_order if k in flow} | {k: v for k, v in flow.items() if k not in key_order}
    return flow


def from_python(source, meta=None, verify=True, lines=None):
    """Python in the form to_python writes -> flow. Raises Unreadable with the line and the reason.
    With verify (the default) the flow is written as Python again and read again: it must come out the same, or
    Unreadable says where it differs."""
    flow = read(source, meta, lines)
    if verify:
        try:
            c1 = TP.canon(flow)
            src2, meta2, _ = TP.to_python(flow, verify=False, wrap_lines=False)
            meta2["order"] = list(flow)
            again = read(src2, meta2)
            same = TP.canon(again) == c1
        except (Unreadable, TP.RoundTripError, ValueError, RecursionError) as e:
            raise Unreadable("line 1: this text does not give a flow that survives being written as Python and "
                             "read again: %s" % e)
        if not same:
            raise Unreadable("line 1: this text does not give a flow that survives being written as Python and read "
                             "again: " + "; ".join("%s: %s" % w for w in TP.diffs(flow, again)))
    return flow
