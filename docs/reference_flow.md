# Reference: the flow file

A flow (`<id>.flow.json`, form `bled-figure/1`) is what the operation does, step by step: read the input, call expressions of the contract, branch, end with a contract branch. It pairs with the contract by id. `flow check` compares it with the contract; `emit` turns it into a mouth binary.

## Top level

<!-- ref:flow_top -->
| field | required | meaning |
|---|---|---|
| `form` | yes | fixed `bled-figure/1` |
| `contract` | yes | id of the contract it pairs with (`op_` or `job_` + 10 hex) |
| `contract_rev` | yes | revision of the contract it was written for (integer, 1 or more) |
| `frame` | yes | fixed `http_tx1`: one HTTP request, one transaction; the frame calls `c.ctx` first |
| `main` | yes | `{"steps": [...]}`: the body of the operation |
| `procs` | yes | named procedures (`name`, `params`, `steps`, optional `note`) that `callfn` / `norm` call |
| `filled` | yes | who wrote it: machine / transpiler / run_record / ai |
| `unknown` | yes | JSON pointers still unknown (must be empty) |
| `note` | no | free text |
| `differs` | yes | declared intended differences from the original (list; see below) |

### `differs` items

<!-- ref:differs_field -->
| field | required | meaning |
|---|---|---|
| `id` | yes | `d1`, `d2` ... unique |
| `type` | yes | difference type `N` + two digits (+ letter) |
| `at` | yes | steps where it shows |
| `removed` | yes | what was removed |
| `what` | yes | what differs |
| `why` | yes | why |
| `when` | yes | when it was decided |
| `detail` | no | more text |
| `shows` | yes | `{response, db, audit, egress}` each a string or null: what the difference shows there |
| `contract_at` | no | pointers into the contract |

## Steps (`op`)

Every step is an object with `op`, plus the fields below, plus optional `note` (text) and `fix` (list of `d<n>` ids that explain a declared difference). No other key is allowed. `authz`, `gate`, `in`, `body`, `check`, `norm` stand only at the top of `main` (F44). The emitter builds the steps marked yes in the last column; any other step ends `emit` with `cannot emit` (see the emitter section).

<!-- ref:flow_op -->
| op | required fields | optional fields | meaning | emitter builds it |
|---|---|---|---|---|
| `authz` | `expr`, `gates` | - | Authorization read: runs the expression that reads the caller's rights, tied to gates | yes |
| `gate` | `gate` | `via`, `col`, `deny`, `would`, `deny_audit`, `would_audit` | A gate check (role, panel, admin_tier, lv, entitlement ...); refuses with the gate branch | yes |
| `in` | `field`, `to` | - | Read one input value (path / query / header) into a local | yes |
| `body` | `to`, `fields` | - | Read the request body fields into a local | yes |
| `check` | `branches` | - | Flush the input errors; ends with the named input branches if any error was found | yes |
| `norm` | `local`, `proc` | - | Normalise a local through a procedure | no |
| `set` | `to`, `v` | - | Set a local to the value of an expression | yes |
| `setitem` | `on`, `key`, `v` | - | Set an item of a dict or list | yes |
| `do` | `v` | - | Run an expression for its effect and drop the value | yes |
| `commit` | - | - | Commit marker in the middle of the flow (flagged by N11) | no |
| `if` | `cond`, `then`, `else` | - | Branch on a condition | yes |
| `for` | `to`, `in`, `do` | - | Loop over a list | yes |
| `while` | `cond`, `do` | - | Loop while a condition holds | no |
| `break` | - | - | Leave the loop | no |
| `continue` | - | - | Next turn of the loop | no |
| `return` | - | `v` | Return from a procedure. Omitting `v` returns null. | yes |
| `end` | `branch` | `v` | End the request with a contract branch (usually ok) and a value | yes |
| `fail` | `msg`, `det` | `branch`, `status`, `code` | End with an error: status, code, message and detail | yes |
| `raise` | `type`, `branch` | - | Raise an exception of a type, ending in a branch | no |
| `reraise` | - | - | Raise the caught exception again | no |
| `todo` | `branch`, `why` | - | Marks a branch the translation could not build (why states the reason) | no |
| `try` | `do`, `else`, `catch` | - | Catch exceptions: do / catch / else | no |

### Fields of each step

<!-- ref:flow_op_field -->
| op | field | required | meaning |
|---|---|---|---|
| `authz` | `note` | no | - |
| `authz` | `expr` | yes | name of an authz expression of the contract |
| `authz` | `gates` | yes | gate keys it covers |
| `authz` | `fix` | no | - |
| `gate` | `note` | no | - |
| `gate` | `gate` | yes | gate key (login is implied by the frame) |
| `gate` | `via` | no | expression that carries the gate fact (entitlement, claim) |
| `gate` | `col` | no | result column to read |
| `gate` | `deny` | no | text when refused |
| `gate` | `would` | no | text if it would refuse |
| `gate` | `deny_audit` | no | audit written on refusal |
| `gate` | `would_audit` | no | audit it would write |
| `gate` | `fix` | no | - |
| `in` | `note` | no | - |
| `in` | `field` | yes | `path.x`, `query.x` or `header.x` |
| `in` | `to` | yes | name of the local that receives the value |
| `in` | `fix` | no | - |
| `body` | `note` | no | - |
| `body` | `to` | yes | name of the local that receives the value |
| `body` | `fields` | yes | list of body fields, or null for all |
| `body` | `fix` | no | - |
| `check` | `note` | no | - |
| `check` | `branches` | yes | input branches to end with when errors were found |
| `check` | `fix` | no | - |
| `norm` | `note` | no | - |
| `norm` | `local` | yes | local to normalise |
| `norm` | `proc` | yes | procedure name |
| `norm` | `fix` | no | - |
| `set` | `note` | no | - |
| `set` | `to` | yes | name of the local that receives the value |
| `set` | `v` | yes | value expression (see Expressions) |
| `set` | `fix` | no | - |
| `setitem` | `note` | no | - |
| `setitem` | `on` | yes | container expression |
| `setitem` | `key` | yes | item key expression |
| `setitem` | `v` | yes | value expression (see Expressions) |
| `setitem` | `fix` | no | - |
| `do` | `note` | no | - |
| `do` | `v` | yes | value expression (see Expressions) |
| `do` | `fix` | no | - |
| `commit` | `note` | no | - |
| `commit` | `fix` | no | - |
| `if` | `note` | no | - |
| `if` | `cond` | yes | condition expression |
| `if` | `then` | yes | steps |
| `if` | `else` | yes | steps (may be empty) |
| `if` | `fix` | no | - |
| `for` | `note` | no | - |
| `for` | `to` | yes | name of the local that receives the value |
| `for` | `in` | yes | list expression |
| `for` | `do` | yes | steps |
| `for` | `fix` | no | - |
| `while` | `note` | no | - |
| `while` | `cond` | yes | condition expression |
| `while` | `do` | yes | steps |
| `while` | `fix` | no | - |
| `break` | `note` | no | - |
| `break` | `fix` | no | - |
| `continue` | `note` | no | - |
| `continue` | `fix` | no | - |
| `return` | `note` | no | - |
| `return` | `v` | no | value expression (see Expressions). Omitting it returns null |
| `return` | `fix` | no | - |
| `end` | `note` | no | - |
| `end` | `branch` | yes | key of a contract branch to end with |
| `end` | `v` | no | value expression (see Expressions) |
| `end` | `fix` | no | - |
| `fail` | `note` | no | - |
| `fail` | `branch` | no | key of a contract branch to end with |
| `fail` | `msg` | yes | message expression list |
| `fail` | `det` | yes | detail expression list |
| `fail` | `status` | no | HTTP status 400-599 |
| `fail` | `code` | no | error code `E_...` |
| `fail` | `fix` | no | - |
| `raise` | `note` | no | - |
| `raise` | `type` | yes | exception type name |
| `raise` | `branch` | yes | key of a contract branch to end with |
| `raise` | `fix` | no | - |
| `reraise` | `note` | no | - |
| `reraise` | `fix` | no | - |
| `todo` | `note` | no | - |
| `todo` | `branch` | yes | key of a contract branch to end with |
| `todo` | `why` | yes | reason |
| `todo` | `fix` | no | - |
| `try` | `note` | no | - |
| `try` | `do` | yes | steps |
| `try` | `else` | yes | steps (may be empty) |
| `try` | `catch` | yes | catch clauses |
| `try` | `fix` | no | - |

## Expressions

A value is a JSON array whose first item names the kind: `["l", "user"]`. These are all the kinds the flow checker (`flow check`) accepts. The last column says whether the emitter can build it.

<!-- ref:expr_kind -->
| kind | form | meaning | emitter builds it |
|---|---|---|---|
| `c` | `["c", value]` | constant: string, integer, true, false or null | yes |
| `l` | `["l", name]` | local value set earlier in the flow | yes |
| `ctx` | `["ctx"]` | the caller context (common expression c.ctx); fields tenant_id, user_id ... | yes |
| `text` | `["text"] or ["text", [args]]` | message text of the branch | no |
| `ga` | `["ga", expr, "attr"]` | attribute of a value (user.tenant_id) | yes |
| `gad` | `["gad", expr, "attr", default]` | attribute with a default | no |
| `gi` | `["gi", expr, key_expr]` | item by key or index | yes |
| `sl` | `["sl", expr, lo, hi]` | slice | no |
| `bin` | `["bin", op, a, b]` | arithmetic: + - * / // % ** | no |
| `neg` | `["neg", expr]` | negation | no |
| `not` | `["not", expr]` | logical not | no |
| `str` | `["str", expr]` | string conversion | no |
| `col0` | `["col0", expr]` | first column of a row | no |
| `first` | `["first", expr]` | first row of a result or null | no |
| `one` | `["one", expr]` | the only row of a result | no |
| `cmp` | `["cmp", op, a, b]` | comparison: == != < <= > >= in notin is isnot | no |
| `role` | `["role", "name"]` | role test: the caller's ticket carries the role `name` (no operand; written as the condition of an `if`, where the emitter builds it). It only chooses a branch: the roles an expression declares are enforced by a check the emitter writes from the contract before the call, whatever the flow says | no |
| `isinst` | `["isinst", expr, type]` | type test: none bool int float str list dict set | no |
| `and` | `["and", [exprs]]` | short-circuit and | no |
| `or` | `["or", [exprs]]` | short-circuit or | no |
| `ife` | `["ife", cond, a, b]` | conditional expression | no |
| `fstr` | `["fstr", [parts]]` | string built from parts | no |
| `list` | `["list", [exprs]]` | list | yes |
| `dict` | `["dict", [[key_expr, value_expr], ...]]` | dictionary | yes |
| `builtin` | `["builtin", name, [args]]` | built-in function (table below); uses part lib.bi.<name> | yes |
| `range` | `["range", [a, b, c]]` | range with three parts | no |
| `meth` | `["meth", name, obj, [args]]` | method call (table below); uses parts lib.<family>.<name> | no |
| `opt` | `["opt", name, expr, expr]` | optional binding | no |
| `lc` | `["lc", "list"\|"dict"\|"set", elem, [generators]]` | comprehension | no |
| `callfn` | `["callfn", proc_name, [args]]` | call a procedure of the flow (procs) | no |
| `rows` | `["rows", expr_key, [args], [col_types]]` | run a read expression; returns rows | yes |
| `write` | `["write", expr_key, [args]]` | run a write expression; returns {rowcount} | yes |
| `audit` | `["audit", expr_key, [args]]` | run the audit expression; category and action come from the contract | yes |
| `outbox` | `["outbox", egress_key, [args]]` | queue a call to an outside party through the outbox | yes |
| `enqueue` | `["enqueue", job_id, [args]]` | put a job on the queue | yes |
| `commit` | `["commit"]` | commit marker (the frame commits at the end) | no |

## What the emitter can build

`emit` builds the mouth only for the shapes below. Everything else stops with `cannot emit: ...` (exit code 2); `flow check` still accepts it. The lists are read from `bled/emit/emit.py` by a script: expressions `c`, `l`, `ctx`, `ga`, `gi`, `list`, `dict`, `rows`, `write`, `outbox`, `enqueue`, `audit`, `builtin`; steps `set`, `do`, `setitem`, `authz`, `gate`, `in`, `body`, `check`, `if`, `for`, `fail`, `end`. In an `if`, the condition may be `["not", x]` or `["cmp", op, a, b]` with op one of `==`, `!=`, `<`, `>`, `<=`, `>=`. The only `builtin` is `len` with one argument (for example `len(rows) == 0`); any other (for example `sorted`) stops `emit`. A body field is checked for type, required and length only: `min`, `max`, `enum` and `pattern` of a body field stop `emit`. Gates: `login` and `role` only. A flow that the emitter cannot build can still pass `contract check`, `flow check` and `figures check`.



<!-- ref:emit_expr -->
| expression kind built by `emit` |
|---|
| `c` |
| `l` |
| `ctx` |
| `ga` |
| `gi` |
| `list` |
| `dict` |
| `rows` |
| `write` |
| `outbox` |
| `enqueue` |
| `audit` |
| `builtin` |

<!-- ref:emit_step -->
| step built by `emit` |
|---|
| `set` |
| `do` |
| `setitem` |
| `authz` |
| `gate` |
| `in` |
| `body` |
| `check` |
| `if` |
| `for` |
| `fail` |
| `end` |

## Built-in functions and methods

A `builtin` or `meth` expression uses a shared part of the library; the contract's `parts` must list it (F36 if not; I36 if listed but unused). The part id of a builtin is `lib.bi.<name>`; of a method `lib.<family>.<name>`, one id per family.

<!-- ref:builtin -->
| builtin name | part id |
|---|---|
| `len` | `lib.bi.len` |
| `int` | `lib.bi.int` |
| `float` | `lib.bi.float` |
| `str` | `lib.bi.str` |
| `bool` | `lib.bi.bool` |
| `list` | `lib.bi.list` |
| `dict` | `lib.bi.dict` |
| `set` | `lib.bi.set` |
| `sorted` | `lib.bi.sorted` |
| `min` | `lib.bi.min` |
| `max` | `lib.bi.max` |
| `sum` | `lib.bi.sum` |
| `any` | `lib.bi.any` |
| `all` | `lib.bi.all` |
| `enumerate` | `lib.bi.enumerate` |
| `zip` | `lib.bi.zip` |
| `reversed` | `lib.bi.reversed` |
| `abs` | `lib.bi.abs` |
| `round` | `lib.bi.round` |
| `tuple` | `lib.bi.tuple` |
| `repr` | `lib.bi.repr` |

<!-- ref:method -->
| method | part ids (one per family) | changes the object |
|---|---|---|
| `strip` | `lib.str.strip` | no |
| `lstrip` | `lib.str.lstrip` | no |
| `rstrip` | `lib.str.rstrip` | no |
| `lower` | `lib.str.lower` | no |
| `upper` | `lib.str.upper` | no |
| `startswith` | `lib.str.startswith` | no |
| `endswith` | `lib.str.endswith` | no |
| `split` | `lib.str.split` | no |
| `replace` | `lib.str.replace` | no |
| `find` | `lib.str.find` | no |
| `isdigit` | `lib.str.isdigit` | no |
| `capitalize` | `lib.str.capitalize` | no |
| `title` | `lib.str.title` | no |
| `encode` | `lib.str.encode` | no |
| `casefold` | `lib.str.casefold` | no |
| `zfill` | `lib.str.zfill` | no |
| `count` | `lib.str.count`, `lib.list.count` | no |
| `isoformat` | `lib.dt.isoformat`, `lib.str.isoformat` | no |
| `splitlines` | `lib.str.splitlines` | no |
| `partition` | `lib.str.partition` | no |
| `ljust` | `lib.str.ljust` | no |
| `rjust` | `lib.str.rjust` | no |
| `format` | `lib.str.format` | no |
| `rsplit` | `lib.str.rsplit` | no |
| `rfind` | `lib.str.rfind` | no |
| `removeprefix` | `lib.str.removeprefix` | no |
| `removesuffix` | `lib.str.removesuffix` | no |
| `append` | `lib.list.append` | yes |
| `extend` | `lib.list.extend` | yes |
| `pop` | `lib.list.pop`, `lib.dict.pop` | yes |
| `index` | `lib.list.index` | no |
| `copy` | `lib.list.copy`, `lib.dict.copy`, `lib.set.copy` | no |
| `sort` | `lib.list.sort` | yes |
| `reverse` | `lib.list.reverse` | yes |
| `insert` | `lib.list.insert` | yes |
| `remove` | `lib.list.remove`, `lib.set.remove` | yes |
| `clear` | `lib.list.clear`, `lib.dict.clear`, `lib.set.clear` | yes |
| `get` | `lib.dict.get` | no |
| `keys` | `lib.dict.keys` | no |
| `values` | `lib.dict.values` | no |
| `items` | `lib.dict.items` | no |
| `update` | `lib.dict.update`, `lib.set.update` | yes |
| `setdefault` | `lib.dict.setdefault` | yes |
| `add` | `lib.set.add` | yes |
| `discard` | `lib.set.discard` | yes |
| `union` | `lib.set.union` | no |
| `intersection` | `lib.set.intersection` | no |
| `difference` | `lib.set.difference` | no |
| `issubset` | `lib.set.issubset` | no |
| `date` | `lib.dt.date` | no |

<!-- ref:binop -->
| `bin` operator |
|---|
| `%` |
| `*` |
| `**` |
| `+` |
| `-` |
| `/` |
| `//` |

<!-- ref:cmpop -->
| `cmp` operator |
|---|
| `!=` |
| `<` |
| `<=` |
| `==` |
| `>` |
| `>=` |
| `in` |
| `is` |
| `isnot` |
| `notin` |

<!-- ref:isinst_type -->
| `isinst` type |
|---|
| `none` |
| `bool` |
| `int` |
| `float` |
| `str` |
| `list` |
| `dict` |
| `set` |

<!-- ref:coltype -->
| column type (`rows` third item, `col_types`) |
|---|
| `text` |
| `int` |
| `float` |
| `num` |
| `bool` |
| `ts` |
| `date` |
| `json` |

<!-- ref:exc_type -->
| exception type (`try` / `raise`) |
|---|
| `any` |
| `app` |
| `KeyError` |
| `IndexError` |
| `TypeError` |
| `ValueError` |
| `ZeroDivisionError` |
| `AttributeError` |
| `other` |
| `egress` |

## The shared library (`lib`)

`python -m bled lib build --out lib.blex` builds the shared library every mouth is built for and writes `lib.blex.names.json`. It has 122 procedures. Mouths call them by number; the emitter uses only the ones in its own table, but the full list of the build is below (read from the build).

<!-- ref:lib_proc -->
| procedure |
|---|
| `begin` |
| `route` |
| `rv_init` |
| `v_ne` |
| `v_isinstance` |
| `v_is_none` |
| `v_getitem` |
| `v_le` |
| `v_ge` |
| `v_setitem` |
| `verr_flush` |
| `set_path` |
| `req_path` |
| `req_header` |
| `body_pre` |
| `body_is_dict` |
| `bchk` |
| `param_conv` |
| `req_query` |
| `ctx_get` |
| `rv_ridstr` |
| `rv_ipstr` |
| `cell_true` |
| `rv_ctx_build` |
| `x_rows` |
| `x_exec` |
| `out_ok` |
| `head` |
| `rid` |
| `gate` |
| `chk500` |
| `pathprep` |
| `f404` |
| `f405` |
| `rt_u8off` |
| `rt_norm_idx` |
| `app_err` |
| `ap_body` |
| `param_one` |
| `v_from_json` |
| `v_rows` |
| `ap_dec` |
| `x_run` |
| `out_exc` |
| `decode` |
| `v_lt` |
| `v_gt` |
| `v_builtin` |
| `m_lower` |
| `ap_vt` |
| `ap_cell` |
| `ap_rcell` |
| `v_list_len` |
| `v_list_get` |
| `f500` |
| `v_getattr` |
| `v_to_json` |
| `v_leni` |
| `v_str_of` |
| `rt_float_cvt` |
| `rt_round` |
| `v_neg` |
| `rt_sorted` |
| `rt_bi2` |
| `verr_add` |
| `ap_sys` |
| `ap_jval` |
| `ap_jval_X2` |
| `ap_jstr` |
| `ap_jwint` |
| `rt_u8count` |
| `v_getattr_d` |
| `rt_repr_cont` |
| `rt_ftext` |
| `rt_fneg` |
| `v_bool` |
| `v_truthy` |
| `v_iter` |
| `v_in` |
| `rt_cmpv` |
| `v_add` |
| `v_lit` |
| `v_dict` |
| `v_dset` |
| `ap_jexp` |
| `ap_jlit` |
| `ap_jstrval` |
| `ap_jnum` |
| `ap_jmem` |
| `ap_jb` |
| `rt_sb_scalar` |
| `rt_fmk` |
| `v_str` |
| `v_list` |
| `rt_u8clen` |
| `v_eq` |
| `rt_find_pos` |
| `v_push` |
| `rt_lcopy` |
| `ap_jc` |
| `ap_jws` |
| `ap_jscan` |
| `v_int` |
| `rt_sb_put` |
| `v_flit` |
| `rt_mk_txt` |
| `rt_lget` |
| `rt_dval` |
| `rt_dfind` |
| `rt_mk_seq` |
| `rt_thr` |
| `rt_dkey` |
| `rt_eqs` |
| `rt_deccmp` |
| `rt_decparse` |
| `rt_raise` |
| `rt_ival` |
| `rt_sb_begin` |
| `rt_sb_end` |
| `rt_sb_int` |
| `rt_alloc` |
| `rt_sb_c` |

## Gates in the flow

The step `gate` covers the gate kinds `admin_tier`, `claim`, `entitlement`, `entitlement_view`, `lv`, `panel`, `role`; `authz` carries `panel`, `role`, `admin_tier`, `lv` (read by the expression named in `expr`). The frame (not the flow) calls `c.ctx` first and writes `c.audit_perm` / `c.audit_auth` on a refusal; the contract's `gate_<key>` branch lists them in `must` / `may`.

## Steps and rules that first-time writers missed

Role gate: the flow starts with the step `{"op": "authz", "expr": "authz_facts", "gates": ["g2"]}` and the step `{"op": "gate", "gate": "g2"}` (the contract side is in `reference_contract`, Wiring). A branch that ends with 403 lists `c.audit_perm` in its `must` (F34). With several writes, the audit call carries the row count of every write (N02x; only `chain build` shows it). An optional input that was not sent arrives in the expression as the string U+0001 + `N`, not as null.

### A length range on a body field (run and checked)

The contract says `min_len` 1 and `max_len` 100 on a body field `title`. The flow tests both, right after the `check` step, with the comparison written on the attribute of the body local (`ga`, not `gi`) and the constants equal to the contract's. Without these steps `chain build` rejects the mouth with N04. `parts` of the contract lists `lib.bi.len`. Tried on `examples/notes` (PATCH): `contract check`, `flow check`, `emit`, `conform` pass, `chain build` admits 6 and `seal sign` / `seal verify` pass.

```json
{"op": "if", "cond": ["cmp", ">", ["builtin", "len", [["ga", ["l", "body"], "title"]]], ["c", 100]],
 "then": [{"op": "fail", "branch": "input_body", "msg": ["text"], "det": ["c", null]}], "else": []}
{"op": "if", "cond": ["cmp", "<", ["builtin", "len", [["ga", ["l", "body"], "title"]]], ["c", 1]],
 "then": [{"op": "fail", "branch": "input_body", "msg": ["text"], "det": ["c", null]}], "else": []}
```

`min`, `max`, `enum` of a body field and `pattern` of any field cannot be checked this way: `emit` stops for the first three (`cannot emit: min, max, enum and pattern of a body field cannot be emitted yet (only its length)`), and `chain build` reports N04p for a pattern. Cause: the emitter has no rule for them yet; next line: a number range on a body field built.

## The expression-number file

`<id>.exprno.json` maps each expression key of the contract to its number (see `reference_contract`, Expression numbers). `emit` writes it next to the mouth (`w/<id>.exprno.json`) together with `w/lib.names.json`; `conform` takes both on the command line (`--exprno`, `--names`). The flow itself never contains numbers, only expression keys.
