"""Part 5 of decompile_roundtrip.py: machine-made edits of the Python text of the sample flows.

The expected flow E is built by the same edit on the flow itself (a key travels with its step; a name is renamed
exactly as written). Reading the edited text back must either refuse or give exactly E. A key on another step, two
names made one, or any other difference is a violation. Scenarios: structural edits (delete, insert, swap), edits with
carried keys, renaming one local to the full-width form of another (collapse) or of itself, a homoglyph, unstable
flows, a pass through ast.unparse, and stripping comments.
"""
from __future__ import annotations

import ast
import copy
import json
import random
import time

TP = FP = T = None

CANON_OPS = ("set", "setitem", "if", "for", "return", "do", "in", "body")


def canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True)


def make_text(flow):
    src, meta, _ = TP.to_python(flow)          # checked form: may refuse
    meta = dict(meta)
    meta["order"] = list(flow)
    return src, meta


def read_back(src, meta):
    return FP.from_python(src, meta)


def step_lists(steps, out=None):
    """Every list of steps of the flow body (main, then/else, for-do), as references."""
    out = [] if out is None else out
    out.append(steps)
    for s in steps:
        if s.get("op") == "if":
            step_lists(s["then"], out)
            step_lists(s["else"], out)
        elif s.get("op") == "for":
            step_lists(s["do"], out)
    return out


def all_steps(steps):
    return [s for l in step_lists(steps) for s in l]


def add_markers(flow, rnd):
    n = 0
    for s in all_steps(flow["main"]["steps"]):
        if s.get("op") in CANON_OPS and rnd.random() < 0.5:
            n += 1
            s["marker"] = "K%d_%d" % (rnd.randrange(10 ** 6), n)
            if rnd.random() < 0.3:
                s["gloss"] = {"why": "note %d" % n, "tags": ["a", "b"]}
    return n


def locals_of(flow):
    out = []
    for s in all_steps(flow["main"]["steps"]):
        if s.get("op") in ("set", "in", "body") and isinstance(s.get("to"), str) and s["to"] not in out:
            out.append(s["to"])
        if s.get("op") == "for":
            for t in ([s["to"]] if isinstance(s["to"], str) else s["to"]):
                if t not in out:
                    out.append(t)
    return out


def rename_flow(x, old, new):
    if isinstance(x, dict):
        if "op" in x and x.get("op") in ("set", "in", "body") and x.get("to") == old:
            x["to"] = new
        if x.get("op") == "for":
            if x["to"] == old:
                x["to"] = new
            elif isinstance(x["to"], list):
                x["to"] = [new if t == old else t for t in x["to"]]
        for v in x.values():
            rename_flow(v, old, new)
    elif isinstance(x, list):
        if len(x) == 2 and x[0] == "l" and x[1] == old:
            x[1] = new
        for v in x:
            rename_flow(v, old, new)


def fullwidth(s):
    return "".join(chr(ord(c) + 0xFEE0) if c.isalnum() and c.isascii() else ("\uff3f" if c == "_" else c) for c in s)


HOMO = {"a": "\u0430", "e": "\u0435", "o": "\u043e", "p": "\u0440", "c": "\u0441", "x": "\u0445", "y": "\u0443", "i": "\u0456"}


def homoglyph(s):
    for i, c in enumerate(s):
        if c in HOMO:
            return s[:i] + HOMO[c] + s[i + 1:]
    return None


def blocks(stmts, steps, out):
    """Pairs each statement of the text with its step (same walk as the flow). Returns False when the shapes differ."""
    if len(stmts) == 1 and isinstance(stmts[0], ast.Pass) and not steps:
        return True
    if len(stmts) != len(steps):
        return False
    out.append((stmts, steps))
    for st, sp in zip(stmts, steps):
        if isinstance(st, ast.With):
            st = st.body[0]                  # `with flow.keys({...}):` around the statement of the step
        if isinstance(st, ast.If):
            if not blocks(st.body, sp["then"], out):
                return False
            if (st.orelse or sp["else"]) and not blocks(st.orelse, sp["else"], out):
                return False
        elif isinstance(st, ast.For):
            if not blocks(st.body, sp["do"], out):
                return False
    return True


def edit_text(text, E, rnd):
    """One structural edit on the text and, in the same way, on E. Returns (text, label) or None."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    pairs = []
    if not blocks(tree.body[0].body, E["main"]["steps"], pairs):
        return None
    lines = text.split("\n")
    kind = rnd.choice(["delete", "insert", "insert_marked", "swap", "swap", "delete"])
    stmts, steps = rnd.choice(pairs)
    if kind == "delete":
        if len(stmts) < 2:
            return None
        i = rnd.randrange(len(stmts))
        st = stmts[i]
        del lines[st.lineno - 1:st.end_lineno]
        del steps[i]
        return "\n".join(lines), "delete"
    if kind in ("insert", "insert_marked"):
        i = rnd.randrange(len(stmts) + 1)
        name = "fz%d" % rnd.randrange(10 ** 6)
        val = rnd.randrange(100)
        ind = " " * stmts[0].col_offset
        new = {"op": "set", "to": name, "v": ["c", val]}
        line = "%s%s = %d" % (ind, name, val)
        if kind == "insert_marked":
            mk = "N%d" % rnd.randrange(10 ** 6)
            line = "%swith flow.keys({'marker': '%s'}):\n%s    %s = %d" % (ind, mk, ind, name, val)
            new["marker"] = mk
        at = stmts[i].lineno - 1 if i < len(stmts) else stmts[-1].end_lineno
        lines.insert(at, line)
        steps.insert(i, new)
        return "\n".join(lines), kind
    if kind == "swap":
        if len(stmts) < 2:
            return None
        i = rnd.randrange(len(stmts) - 1)
        s1, s2 = stmts[i], stmts[i + 1]
        if s2.lineno != s1.end_lineno + 1:
            return None
        b1, b2 = lines[s1.lineno - 1:s1.end_lineno], lines[s2.lineno - 1:s2.end_lineno]
        lines[s1.lineno - 1:s2.end_lineno] = b2 + b1
        steps[i], steps[i + 1] = steps[i + 1], steps[i]
        return "\n".join(lines), "swap"
    return None


def rename_text(text, old, new):
    tree = ast.parse(text)
    lines = [l.encode("utf-8") for l in text.split("\n")]
    hits = sorted([(n.lineno, n.col_offset) for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == old], reverse=True)
    for ln, col in hits:
        b = lines[ln - 1]
        lines[ln - 1] = b[:col] + new.encode("utf-8") + b[col + len(old.encode("utf-8")):]
    return "\n".join(l.decode("utf-8") for l in lines)


def strip_comments(text):
    import io
    import tokenize
    lines = text.split("\n")
    for t in sorted([t for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT],
                    key=lambda t: t.start, reverse=True):
        r, c = t.start
        lines[r - 1] = lines[r - 1][:c].rstrip()
    return "\n".join(lines)


def marks(flow):
    out = []
    for s in all_steps(flow["main"]["steps"]):
        if "marker" in s:
            out.append((s["marker"], canon({k: v for k, v in s.items() if k not in ("then", "else", "do")})))
    return sorted(out)


def names_of(flow):
    return len(set(locals_of(flow)))




def run(tp, fp, t, base, seed, cases, max_seconds=840.0):
    """Return (cases counted, violations)."""
    global TP, FP, T
    TP, FP, T = tp, fp, t
    buckets = {}
    viol = []

    def add(b, info=None):
        buckets[b] = buckets.get(b, 0) + 1
        if b.startswith("VIOLATION"):
            viol.append((b, info))
    rnd = random.Random("fuzz/%s" % seed)
    t0 = time.time()
    done = 0





    for case in range(cases):
        if time.time() - t0 > max_seconds:
            break
        F = copy.deepcopy(rnd.choice(base))
        scen = rnd.choice(["edit", "edit", "edit", "marked_edit", "marked_edit", "collapse", "self_full", "homoglyph",
                           "unstable_flow", "unstable_flow_edit", "unparse_edit", "unparse_edit", "strip_edit"])
        if scen in ("marked_edit", "collapse", "self_full", "homoglyph", "unstable_flow_edit", "unparse_edit", "strip_edit") or rnd.random() < 0.3:
            add_markers(F, rnd)
        E = None
        try:
            if scen.startswith("unstable_flow"):
                ls = locals_of(F)
                if not ls:
                    add("skip_no_local")
                    continue
                x = rnd.choice(ls)
                z = fullwidth(x)
                rename_flow(F["main"], x, z)
                F["main"]["steps"].insert(0, {"op": "set", "to": x, "v": ["c", 1]})
                F["main"]["steps"].insert(1, {"op": "set", "to": "probe", "v": ["l", x]})
            src, meta = make_text(F)
        except TP.RoundTripError:
            add("to_python_refused:" + scen)
            continue
        except Exception as e:
            add("VIOLATION_crash_to_python", (scen, repr(e)[:150]))
            continue
        E = copy.deepcopy(F)
        text, label = src, scen
        try:
            if scen in ("edit", "marked_edit", "unstable_flow_edit", "unparse_edit", "strip_edit"):
                for _ in range(rnd.randrange(0 if scen in ("unparse_edit", "strip_edit") else 1, 4)):
                    r = edit_text(text, E, rnd)
                    if r:
                        text = r[0]
                if scen == "unparse_edit":
                    text = ast.unparse(ast.parse(text)) + "\n"        # a tool that rewrites the code: comments are gone
                if scen == "strip_edit":
                    text = strip_comments(text)
            elif scen in ("collapse", "self_full", "homoglyph"):
                ls = locals_of(F)
                if not ls:
                    add("skip_no_local")
                    continue
                x = rnd.choice(ls)
                if scen == "collapse":
                    others = [y for y in ls if y != x]
                    if not others:
                        add("skip_no_other_local")
                        continue
                    z = fullwidth(rnd.choice(others))
                elif scen == "self_full":
                    z = fullwidth(x)
                else:
                    z = homoglyph(x)
                    if z is None:
                        add("skip_no_homoglyph")
                        continue
                text = rename_text(text, x, z)
                rename_flow(E["main"], x, z)
        except Exception as e:
            add("skip_edit_failed")
            continue
        try:
            got = read_back(text, meta)
        except FP.Unreadable as e:
            add("refused:" + scen)
            continue
        except Exception as e:
            add("VIOLATION_crash_to_flow", (scen, repr(e)[:150]))
            continue
        if canon(got) == canon(E):
            add("same:" + scen)
            continue
        if marks(got) != marks(E):
            add("VIOLATION_key_moved_or_lost", (scen, [m for m in marks(got) if m not in marks(E)][:2]))
        elif names_of(got) < names_of(E):
            add("VIOLATION_names_merged", (scen, sorted(set(locals_of(E)) - set(locals_of(got)))[:3]))
        else:
            add("VIOLATION_other_difference", (scen, TP.diffs(E, got)[:2] if hasattr(TP, "diffs") else "?"))
        done += 1

    total = sum(buckets.values())
    for k in sorted(buckets):
        print("%-44s %d" % (k, buckets[k]))
    n_ok = sum(v for k, v in buckets.items() if k.startswith(("same", "refused", "to_python_refused")))
    n_skip = sum(v for k, v in buckets.items() if k.startswith("skip"))
    n_viol = len(viol)
    print("cases %d (skipped %d) -> accepted-equal %d, refused %d, violations %d; seed %s impl %s; %.0f s" % (
        total, n_skip, sum(v for k, v in buckets.items() if k.startswith("same")),
        sum(v for k, v in buckets.items() if k.startswith(("refused", "to_python_refused"))), n_viol, seed, "current", time.time() - t0))
    for b, info in viol[:6]:
        print("  e.g.", b, info)
    return total - n_skip, n_viol

