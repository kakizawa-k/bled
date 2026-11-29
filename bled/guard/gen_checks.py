"""Build the rule table (bled.x_expr) of the guard from contracts (form bled-contract/2). Knows no operation by name; the same input gives the same text.

  python -m bled.guard gen-checks [--product DIR] [--out FILE]

DIR holds <id>.contract.json and <id>.exprno.json per operation (default: examples/notes). Numbering (see db/product.sql in DIR):
  the n-th contract (sorted by file name, 1-based), expression with number k in its exprno file and base b = contract["expr_base"] -> n*1000 + (k - b)
  common expressions c.<name> -> COMMON (c.ctx = 1, c.audit_perm = 3); their own rules are written in db/product.sql.
Mapping of a contract expression to a rule row:
  after [{expr, rows|col}]        rows true or col -> rr (must have returned a row), rows false -> req (must have been called)
  max_calls                       mx
  args[].src                      ticket.tenant|user -> binds 't'|'u'; const/null -> binds 'k'; expr+arg -> binds 'a' (+ keep_a on target); expr+col -> binds 'c' (+ keep_c on target); input/mouth -> free
  audit_need (write expression)   aud = the "category|action" kinds it owes at commit
  audit_emit (audit expression)   akinds = the kinds it may write; the cause of each kind = every write expression of the contract that lists it in audit_need
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

COMMON = {"c.ctx": 1, "c.audit_perm": 3}


def default_product() -> pathlib.Path:
    from bled import paths
    return paths.examples_dir("notes")


def load(product: pathlib.Path) -> list[tuple[dict, dict]]:
    out = []
    for f in sorted(product.glob("*.contract.json")):
        c = json.loads(f.read_text(encoding="utf-8"))
        no = json.loads(f.with_name(f.name.replace(".contract.json", ".exprno.json")).read_text(encoding="utf-8"))
        out.append((c, no))
    if not out:
        raise SystemExit(f"no *.contract.json in {product}")
    return out


def build(contracts: list[tuple[dict, dict]]) -> dict[int, dict]:
    rows: dict[int, dict] = {}
    for idx, (c, no) in enumerate(contracts, 1):
        base = int(c["expr_base"])
        dbno = {key: idx * 1000 + (int(k) - base) for key, k in no.items()}

        def ref(name: str) -> int:
            if name.startswith("c."):
                if name not in COMMON:
                    raise ValueError(f"{c['id']}: common expression {name} has no number")
                return COMMON[name]
            return dbno[name]

        audits = c.get("audits") or {}
        kind_of = lambda a: f"{audits[a]['category']}|{audits[a]['action']}"      # noqa: E731
        writers = [e for e in c["exprs"] if e["rw"] == "w"]
        ex_map = {e["key"]: e for e in c["exprs"]}
        keep_a, keep_c = set(), set()
        for e in c["exprs"]:
            n = dbno[e["key"]]
            req, rr, req_eq, req_any = [], [], [], []
            for a in e.get("after") or []:
                if "col" in a:
                    tgt_key = a["expr"]
                    if tgt_key.startswith("c."):
                        raise ValueError(f"{c['id']}: expression {e['key']} after.col references common expression {tgt_key} (unsupported)")
                    tgt = ex_map.get(tgt_key)
                    if tgt is None:
                        raise ValueError(f"{c['id']}: expression {e['key']} after references unknown expression {tgt_key}")
                    cols = list(tgt.get("cols") or [])
                    if a["col"] not in cols:
                        raise ValueError(f"{c['id']}: expression {e['key']} after references unknown col {a['col']!r} of {tgt_key}")
                    tgt_no = dbno[tgt_key]
                    rr.append(tgt_no)
                    req_eq.append([tgt_no, cols.index(a["col"]), a["eq"]])
                    keep_c.add(tgt_no)
                else:
                    (rr if a.get("rows") else req).append(ref(a["expr"]))
            for a in e.get("after_any") or []:
                if "col" in a:
                    tgt_key = a["expr"]
                    if tgt_key.startswith("c."):
                        raise ValueError(f"{c['id']}: expression {e['key']} after_any.col references common expression {tgt_key} (unsupported)")
                    tgt = ex_map.get(tgt_key)
                    if tgt is None:
                        raise ValueError(f"{c['id']}: expression {e['key']} after_any references unknown expression {tgt_key}")
                    cols = list(tgt.get("cols") or [])
                    if a["col"] not in cols:
                        raise ValueError(f"{c['id']}: expression {e['key']} after_any references unknown col {a['col']!r} of {tgt_key}")
                    tgt_no = dbno[tgt_key]
                    req_any.append({"e": tgt_no, "c": cols.index(a["col"]), "v": a["eq"]})
                    keep_c.add(tgt_no)
                else:
                    req_any.append({"e": ref(a["expr"]), "r": bool(a.get("rows"))})
            binds = []
            for i, a in enumerate(e.get("args") or []):
                s = a.get("src") or {}
                if s.get("ticket") == "tenant":
                    binds.append([i, "t", None, None, None])
                elif s.get("ticket") == "user":
                    binds.append([i, "u", None, None, None])
                elif "const" in s:      # a constant of the contract: the mouth must send exactly it
                    binds.append([i, "k", None, None, s["const"]])
                elif s.get("null"):
                    binds.append([i, "k", None, None, None])
                elif "input" in s and e["rw"] == "a" and any(a2.get("src") == s for w in c["exprs"][:c["exprs"].index(e)] if w["rw"] == "w" for a2 in w.get("args") or []):
                    # an audit argument taken from the same input as an argument of an earlier write: it must equal what that write took (the database reads it from the request's row)
                    w = [w for w in c["exprs"][:c["exprs"].index(e)] if w["rw"] == "w" and any(a2.get("src") == s for a2 in w.get("args") or [])][-1]
                    binds.append([i, "a", ref(w["key"]), [a2.get("src") for a2 in w["args"]].index(s), None])
                    keep_a.add(ref(w["key"]))
                elif "expr" in s:
                    tgt_key = s["expr"]
                    if tgt_key.startswith("c."):
                        raise ValueError(f"{c['id']}: expression {e['key']} arg {i} binds to common expression {tgt_key} (unsupported; common keep_a/keep_c live in product.sql)")
                    tgt = ex_map.get(tgt_key)
                    if tgt is None:
                        raise ValueError(f"{c['id']}: expression {e['key']} arg {i} references unknown expression {tgt_key}")
                    tgt_no = ref(tgt_key)
                    if "arg" in s:
                        arg_names = [x["name"] for x in (tgt.get("args") or [])]
                        if s["arg"] not in arg_names:
                            raise ValueError(f"{c['id']}: expression {e['key']} arg {i} references unknown arg {s['arg']!r} of {tgt_key}")
                        binds.append([i, "a", tgt_no, arg_names.index(s["arg"]), None])
                        keep_a.add(tgt_no)
                    elif "col" in s:
                        cols = list(tgt.get("cols") or [])
                        if s["col"] not in cols:
                            raise ValueError(f"{c['id']}: expression {e['key']} arg {i} references unknown col {s['col']!r} of {tgt_key}")
                        binds.append([i, "c", tgt_no, cols.index(s["col"]), None])
                        keep_c.add(tgt_no)
                    else:
                        raise ValueError(f"{c['id']}: expression {e['key']} arg {i} expr bind must name 'arg' or 'col'")
            roles = sorted(e.get("roles") or [])      # the roles the contract gives THIS expression (one source; the gates' enforces are not read)
            r = dict(max_rows=int(e.get("max_rows", 0)), idem=str((c.get("idempotency") or {}).get("mode", "none")), roles=roles, kind=e["rw"], req=sorted(set(req)), rr=sorted(set(rr)), req_eq=req_eq, req_any=req_any, mx=int(e.get("max_calls", 1)), binds=binds, akinds=None, ac=None, emit=None,
                     aud=sorted(kind_of(a) for a in e.get("audit_need") or []), sac=None, keep_a=False, keep_c=False)
            if e["rw"] == "a":
                ks = {}
                for a in e.get("audit_emit") or []:
                    causes = [dbno[w["key"]] for w in writers if a in (w.get("audit_need") or [])]
                    ks[kind_of(a)] = dict(sa=not causes, after=[{"e": x} for x in sorted(causes)], binds=[])
                if len(ks) != 1:
                    raise ValueError(f"{c['id']}: audit expression {e['key']} must emit exactly one kind (has {len(ks)})")
                r["akinds"] = ks
                r["emit"] = next(iter(ks))
            if n in rows:
                raise ValueError(f"expression number {n} appears twice")
            rows[n] = r
        for x in keep_a:      # the expressions whose arguments / result row a later bind reads keep them in the request's row
            rows[x]["keep_a"] = True
        for x in keep_c:
            rows[x]["keep_c"] = True
    return rows


def wrap_sql(c: dict, e: dict) -> str:
    """The expression's body as the database holds it: the contract's statement in the entrance's one-row shape.
    write / audit: the first column is the number of rows written; read: one text column `items` = a JSON array of the rows (a role-fact read keeps its own single column);
    a call of the role gate names the gate of THIS operation (`<contract id>/<gate key>`), so two operations may use the same key with different roles."""
    sql = "\n".join(e.get("sql") or []).strip()
    sql = re.sub(r"gate_ok\(\s*'([^']+)'\s*\)", lambda m: "gate_ok('%s/%s')" % (c["id"], m.group(1)), sql)
    if e["rw"] in ("w", "a"):
        return "with w as (%s returning 1) select count(*) as n from w" % sql.replace("$1->>5::jsonb", "($1->>5)::jsonb")
    if re.match(r"select\s+bled\.(has_role|gate_ok)\s*\(", sql, re.I):
        return sql
    return "select coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)::text as items from (%s) q" % sql


def build_exprs(contracts) -> dict[int, dict]:
    """the expression table rows, all from the contracts: number -> {kind, sql, descr}."""
    out = {}
    for idx, (c, no) in enumerate(contracts, 1):
        base = int(c["expr_base"])
        for e in c["exprs"]:
            n = idx * 1000 + (int(no[e["key"]]) - base)
            out[n] = dict(kind=e["rw"], sql=wrap_sql(c, e), descr=e["key"])
    return out


def role_gates(contracts) -> dict[str, list]:
    """'<contract id>/<gate key>' -> roles, from the contracts' role gates."""
    out: dict[str, list] = {}
    for c, _no in contracts:
        for gt in c.get("gates") or []:
            if gt.get("kind") == "role":
                out["%s/%s" % (c["id"], gt["key"])] = sorted(gt.get("roles") or [])
    return out


def op_of(contracts, n: int):
    """the contract an expression number belongs to (n // 1000 = position in file order, 1-based; below 1000 = common)."""
    i = n // 1000
    return contracts[i - 1][0] if 1 <= i <= len(contracts) else None


def lint(contracts) -> list[str]:
    """what the generated rules cannot derive: a role list written inside an expression's SQL must be the contract's role list of that contract."""
    bad = []
    for c, _no in contracts:
        want = sorted({x for gt in c.get("gates") or [] if gt.get("kind") == "role" for x in gt.get("roles") or []})
        for e in c["exprs"]:
            for m in re.finditer(r"has_role\s*\(\s*array\s*\[([^\]]*)\]", "\n".join(e.get("sql") or []), re.I):
                got = sorted(x.strip().strip("'") for x in m.group(1).split(",") if x.strip())
                if got != want:
                    bad.append("%s expression %s: the SQL names roles %s, the contract's role gates say %s" % (c["id"], e["key"], got, want))
    return bad


# The one place where "does the ticket's user hold one of these roles" is made: from the product's fact bled.actor() (who the ticket is: user, tenant, role).
# Used by the entrance (the expression's roles from the contract) and by the generated role gate; neither the core nor the product's SQL defines it.
HAS_ROLE_SQL = ("CREATE OR REPLACE FUNCTION bled.has_role(p_roles text[]) RETURNS boolean LANGUAGE sql STABLE AS $$\n"
                "  SELECT coalesce((SELECT a.role = ANY (p_roles) FROM bled.actor() a), false) $$;")


def gate_fn_sql(contracts) -> str:
    arms = "".join(" WHEN %s THEN bled.has_role(%s)" % ("'" + k.replace("'", "''") + "'", _txt_arr(v)) for k, v in sorted(role_gates(contracts).items()))
    return "CREATE OR REPLACE FUNCTION bled.gate_ok(p_gate text) RETURNS boolean LANGUAGE sql STABLE AS $$\n  SELECT CASE p_gate%s ELSE false END $$;" % arms


def _arr(a):
    return "'{" + ",".join(str(x) for x in a) + "}'::int[]"


def _txt_arr(a):
    return "ARRAY[" + ", ".join("'" + x.replace("'", "''") + "'" for x in a) + "]::text[]" if a else "'{}'::text[]"


def _json(x):
    return "'" + json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("'", "''") + "'::jsonb"


def render(rows: dict[int, dict], exprs: dict[int, dict] | None = None, gate_sql: str | None = None) -> str:
    out = ["-- Rules (bled.x_expr), expressions (bled.exprs, numbers >= 1000) and the role gate (bled.gate_ok) generated from the contracts by bled.guard gen-checks. Do not edit; change the contract.",
           "\\set ON_ERROR_STOP on"]
    if gate_sql:
        out.append(HAS_ROLE_SQL)
        out.append(gate_sql)
        out.append("REVOKE ALL ON FUNCTION bled.has_role(text[]), bled.gate_ok(text) FROM PUBLIC; GRANT EXECUTE ON FUNCTION bled.has_role(text[]), bled.gate_ok(text) TO bled_exec;")
    out += ["SET ROLE bled_owner;", "DELETE FROM bled.x_expr WHERE query_no >= 1000;"]
    if exprs:
        out.append("DELETE FROM bled.exprs WHERE query_no >= 1000;")
        out.append("INSERT INTO bled.exprs (query_no, kind, sql, descr) VALUES\n" + ",\n".join("(%d, '%s', %s, %s)" % (n, e["kind"], _dq(e["sql"]), _dq(e["descr"])) for n, e in sorted(exprs.items())) + ";")
    out.append("INSERT INTO bled.x_expr (query_no, kind, req, rr, mx, binds, akinds, ac, emit, aud, sac, keep_a, keep_c, max_rows, idem, roles, req_eq, req_any) VALUES")
    vals = []
    for no in sorted(rows):
        r = rows[no]
        vals.append("({no}, '{k}', {req}, {rr}, {mx}, {b}, {ak}, NULL, {em}, {aud}, NULL, {ka}, {kc}, {mr}, {idem}, {roles}, {req_eq}, {req_any})".format(
            no=no, k=r["kind"], req=_arr(r["req"]), rr=_arr(r["rr"]), mx=r["mx"], b=_json(r["binds"]),
            ak=_json(r["akinds"]) if r["akinds"] is not None else "NULL", em=("'" + r["emit"] + "'") if r["emit"] else "NULL",
            aud=_txt_arr(r["aud"]), ka="true" if r["keep_a"] else "false", kc="true" if r["keep_c"] else "false", mr=r["max_rows"], idem=_dq(r["idem"]), roles=_txt_arr(r["roles"]),
            req_eq=_json(r.get("req_eq") or []), req_any=_json(r.get("req_any") or [])))
    out.append(",\n".join(vals) + ";")
    out.append("RESET ROLE;")
    return "\n".join(out) + "\n"


def _dq(s: str) -> str:
    tag = "q"
    while "$" + tag + "$" in s:
        tag += "q"
    return "$%s$%s$%s$" % (tag, s, tag)


def generate(product: pathlib.Path | None = None) -> str:
    cs = load(pathlib.Path(product) if product else default_product())
    bad = lint(cs)
    if bad:
        raise ValueError("contract and expression disagree:\n  " + "\n  ".join(bad))
    return render(build(cs), build_exprs(cs), gate_fn_sql(cs))      # the rules, the expressions' bodies and the role gate: all from the contracts (the product keeps only the two common expressions)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m bled.guard gen-checks")
    ap.add_argument("--product", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    text = generate(a.product)
    if a.out:
        pathlib.Path(a.out).write_text(text, encoding="utf-8")
        print(f"wrote {a.out} ({text.count(chr(10))} lines)")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
