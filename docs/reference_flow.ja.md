# 参照: 流れの file

流れ (`<id>.flow.json`・形 `bled-figure/1`) は、操作が何をするかを段ごとに書いた物です: 入力を読み・契約の式を呼び・分け・契約の枝で終わる。契約と id で対になります。`flow check` が契約と突き合わせ、`emit` が口の binary にします。

## 最上位

<!-- ref:flow_top -->
| 欄 | 必須 | 意味 |
|---|---|---|
| `form` | yes | `bled-figure/1` で固定 |
| `contract` | yes | 対になる契約の id |
| `contract_rev` | yes | 書いた時の契約の版 (1 以上の整数) |
| `frame` | yes | `http_tx1` で固定: 1 要求 = 1 transaction。枠が最初に `c.ctx` を呼ぶ |
| `main` | yes | `{"steps": [...]}`: 操作の本体 |
| `procs` | yes | 名前つきの手続き (`name`・`params`・`steps`・`note`)。`callfn` / `norm` が呼ぶ |
| `filled` | yes | 誰が書いたか: machine・transpiler・run_record・ai |
| `unknown` | yes | まだ分からない所の pointer (空でなければ F01) |
| `note` | no | 自由な文 |
| `differs` | yes | 元との、意図した差の宣言 (一覧・下) |

### `differs` の項

<!-- ref:differs_field -->
| 欄 | 必須 | 意味 |
|---|---|---|
| `id` | yes | `d1`・`d2` ... 重ならない |
| `type` | yes | 差の型 `N` + 数字 2 桁 (+ 文字) |
| `at` | yes | 差の出る段 |
| `removed` | yes | 消した物 |
| `what` | yes | 何が違うか |
| `why` | yes | なぜ |
| `when` | yes | いつ決めたか |
| `detail` | no | 詳しい文 |
| `shows` | yes | `{response, db, audit, egress}`: 各場所に差がどう出るか (文字列か null) |
| `contract_at` | no | 契約の中の pointer |

## 段 (`op`)

段は `op` を持つ object で、下の欄と、省略できる `note` (文)・`fix` (差の宣言 `d<n>` の一覧) だけを持ちます。ほかの key は許されません。`authz`・`gate`・`in`・`body`・`check`・`norm` は `main` の先頭にしか置けません (F44)。出し手が作れるのは、最後の列が yes の段で、ほかは `emit` が `cannot emit` で止まります (出し手の節)。

<!-- ref:flow_op -->
| op | 必須の欄 | 省略できる欄 | 意味 | 出し手が作る |
|---|---|---|---|---|
| `authz` | `expr`, `gates` | - | 認可の読み: 呼び手の権限を読む式を走らせ、門と結ぶ | yes |
| `gate` | `gate` | `via`, `col`, `deny`, `would`, `deny_audit`, `would_audit` | 門の検査 (role・panel・admin_tier・lv・entitlement など)。断る時は門の枝で終わる | yes |
| `in` | `field`, `to` | - | 入力 (path・query・header) の値を 1 つ、局所の値に読む | yes |
| `body` | `to`, `fields` | - | 要求の本体の欄を、局所の値に読む | yes |
| `check` | `branches` | - | 入力の誤りをまとめて出す。誤りが在れば、名指した input の枝で終わる | yes |
| `norm` | `local`, `proc` | - | 局所の値を手続きで整える | no |
| `set` | `to`, `v` | - | 局所の値を式の値にする | yes |
| `setitem` | `on`, `key`, `v` | - | 辞書か一覧の項を置く | yes |
| `do` | `v` | - | 式を効果の為に走らせ、値は捨てる | yes |
| `commit` | - | - | 流れの途中の commit の印 (N11 が指す) | no |
| `if` | `cond`, `then`, `else` | - | 条件で分ける | yes |
| `for` | `to`, `in`, `do` | - | 一覧の loop | yes |
| `while` | `cond`, `do` | - | 条件の間の loop | no |
| `break` | - | - | loop を出る | no |
| `continue` | - | - | loop の次の回へ | no |
| `return` | - | `v` | 手続きから戻る。`v` を省略すると null を返す | yes |
| `end` | `branch` | `v` | 契約の枝 (たいてい ok) と値で、要求を終える | yes |
| `fail` | `msg`, `det` | `branch`, `status`, `code` | 誤りで終える: 状態・code・文・詳細 | yes |
| `raise` | `type`, `branch` | - | 例外を上げる | no |
| `reraise` | - | - | 捕まえた例外を上げ直す | no |
| `todo` | `branch`, `why` | - | 翻訳で作れなかった枝の印 (why に理由) | no |
| `try` | `do`, `else`, `catch` | - | 例外を捕まえる: do・catch・else | no |

### 段ごとの欄

<!-- ref:flow_op_field -->
| op | 欄 | 必須 | 意味 |
|---|---|---|---|
| `authz` | `note` | no | - |
| `authz` | `expr` | yes | 契約の認可の式の名前 |
| `authz` | `gates` | yes | 覆う門の key |
| `authz` | `fix` | no | - |
| `gate` | `note` | no | - |
| `gate` | `gate` | yes | 門の key (login は枠が含む) |
| `gate` | `via` | no | 門の事実を運ぶ式 (entitlement・claim) |
| `gate` | `col` | no | 読む結果の列 |
| `gate` | `deny` | no | 断る時の文 |
| `gate` | `would` | no | 断るとしたら出す文 |
| `gate` | `deny_audit` | no | 断る時に書く監査 |
| `gate` | `would_audit` | no | 書くはずの監査 |
| `gate` | `fix` | no | - |
| `in` | `note` | no | - |
| `in` | `field` | yes | `path.x`・`query.x`・`header.x` |
| `in` | `to` | yes | 値を受ける局所の名前 |
| `in` | `fix` | no | - |
| `body` | `note` | no | - |
| `body` | `to` | yes | 値を受ける局所の名前 |
| `body` | `fields` | yes | 本体の欄の一覧 (null = 全部) |
| `body` | `fix` | no | - |
| `check` | `note` | no | - |
| `check` | `branches` | yes | 誤りの時に終わる input の枝 |
| `check` | `fix` | no | - |
| `norm` | `note` | no | - |
| `norm` | `local` | yes | 整える局所の値 |
| `norm` | `proc` | yes | 手続きの名前 |
| `norm` | `fix` | no | - |
| `set` | `note` | no | - |
| `set` | `to` | yes | 値を受ける局所の名前 |
| `set` | `v` | yes | 値の式 (式の節) |
| `set` | `fix` | no | - |
| `setitem` | `note` | no | - |
| `setitem` | `on` | yes | 入れ物の式 |
| `setitem` | `key` | yes | 項の key の式 |
| `setitem` | `v` | yes | 値の式 (式の節) |
| `setitem` | `fix` | no | - |
| `do` | `note` | no | - |
| `do` | `v` | yes | 値の式 (式の節) |
| `do` | `fix` | no | - |
| `commit` | `note` | no | - |
| `commit` | `fix` | no | - |
| `if` | `note` | no | - |
| `if` | `cond` | yes | 条件の式 |
| `if` | `then` | yes | 段 |
| `if` | `else` | yes | 段 (空でもよい) |
| `if` | `fix` | no | - |
| `for` | `note` | no | - |
| `for` | `to` | yes | 値を受ける局所の名前 |
| `for` | `in` | yes | 一覧の式 |
| `for` | `do` | yes | 段 |
| `for` | `fix` | no | - |
| `while` | `note` | no | - |
| `while` | `cond` | yes | 条件の式 |
| `while` | `do` | yes | 段 |
| `while` | `fix` | no | - |
| `break` | `note` | no | - |
| `break` | `fix` | no | - |
| `continue` | `note` | no | - |
| `continue` | `fix` | no | - |
| `return` | `note` | no | - |
| `return` | `v` | no | 値の式（式の節）。省略すると null を返す |
| `return` | `fix` | no | - |
| `end` | `note` | no | - |
| `end` | `branch` | yes | 終わりにする契約の枝の key |
| `end` | `v` | no | 値の式 (式の節) |
| `end` | `fix` | no | - |
| `fail` | `note` | no | - |
| `fail` | `branch` | no | 終わりにする契約の枝の key |
| `fail` | `msg` | yes | 文の式の一覧 |
| `fail` | `det` | yes | 詳しい式の一覧 |
| `fail` | `status` | no | HTTP の状態 400-599 |
| `fail` | `code` | no | 誤りの code `E_...` |
| `fail` | `fix` | no | - |
| `raise` | `note` | no | - |
| `raise` | `type` | yes | 例外の型の名前 |
| `raise` | `branch` | yes | 終わりにする契約の枝の key |
| `raise` | `fix` | no | - |
| `reraise` | `note` | no | - |
| `reraise` | `fix` | no | - |
| `todo` | `note` | no | - |
| `todo` | `branch` | yes | 終わりにする契約の枝の key |
| `todo` | `why` | yes | 理由 |
| `todo` | `fix` | no | - |
| `try` | `note` | no | - |
| `try` | `do` | yes | 段 |
| `try` | `else` | yes | 段 (空でもよい) |
| `try` | `catch` | yes | catch の節 |
| `try` | `fix` | no | - |

## 式 (値の書き方)

値は、最初の項が種類の名前の JSON 配列です: `["l", "user"]`。下が `flow check` が受ける種類の全部です。最後の列は、出し手が作れるかどうか。

<!-- ref:expr_kind -->
| 種類 | 形 | 意味 | 出し手が作る |
|---|---|---|---|
| `c` | `["c", value]` | 定数 (文字列・整数・true・false・null) | yes |
| `l` | `["l", name]` | 流れの中で先に置いた値 | yes |
| `ctx` | `["ctx"]` | 呼び手の文脈 (共通の式 c.ctx の結果)。tenant_id・user_id など | yes |
| `text` | `["text"] or ["text", [args]]` | 枝の文言 | no |
| `ga` | `["ga", expr, "attr"]` | 値の属性 (user.tenant_id) | yes |
| `gad` | `["gad", expr, "attr", default]` | 既定つきの属性 | no |
| `gi` | `["gi", expr, key_expr]` | key か番号で取る項 | yes |
| `sl` | `["sl", expr, lo, hi]` | 切り出し | no |
| `bin` | `["bin", op, a, b]` | 算術 (+ - * / // % **) | no |
| `neg` | `["neg", expr]` | 符号の反転 | no |
| `not` | `["not", expr]` | 否定 | no |
| `str` | `["str", expr]` | 文字列にする | no |
| `col0` | `["col0", expr]` | 行の最初の列 | no |
| `first` | `["first", expr]` | 結果の最初の行 (無ければ null) | no |
| `one` | `["one", expr]` | 結果のただ 1 つの行 | no |
| `cmp` | `["cmp", op, a, b]` | 比べる (== != < <= > >= in notin is isnot) | no |
| `role` | `["role", "name"]` | 役の調べ: 要求した人の券の役の一覧に `name` が在るか (相手を書く所は無い。`if` の条件に書き、出し手はそこで作る)。分かれを選ぶだけ: 式が宣言した `roles` は、出し手が契約から、式を呼ぶ手前に出す確かめが強制する (流れが何を書いても) | no |
| `isinst` | `["isinst", expr, type]` | 型の検査 (none・bool・int・float・str・list・dict・set) | no |
| `and` | `["and", [exprs]]` | かつ (左から評価) | no |
| `or` | `["or", [exprs]]` | または (左から評価) | no |
| `ife` | `["ife", cond, a, b]` | 条件式 (a if cond else b) | no |
| `fstr` | `["fstr", [parts]]` | 部分から作る文字列 | no |
| `list` | `["list", [exprs]]` | 一覧 | yes |
| `dict` | `["dict", [[key_expr, value_expr], ...]]` | 辞書 | yes |
| `builtin` | `["builtin", name, [args]]` | 組み込みの関数 (下の表)。部品 lib.bi.<名> を使う | yes |
| `range` | `["range", [a, b, c]]` | range (3 つの部分) | no |
| `meth` | `["meth", name, obj, [args]]` | method の呼び出し (下の表)。部品 lib.<族>.<名> を使う | no |
| `opt` | `["opt", name, expr, expr]` | あれば束縛する | no |
| `lc` | `["lc", "list"\|"dict"\|"set", elem, [generators]]` | 内包表記 | no |
| `callfn` | `["callfn", proc_name, [args]]` | 流れの手続き (procs) の呼び出し | no |
| `rows` | `["rows", expr_key, [args], [col_types]]` | 読む式を走らせ、行を返す | yes |
| `write` | `["write", expr_key, [args]]` | 書く式を走らせ、{rowcount} を返す | yes |
| `audit` | `["audit", expr_key, [args]]` | 監査の式を走らせる。category・action は契約から | yes |
| `outbox` | `["outbox", egress_key, [args]]` | 外の相手への呼び出しを outbox に積む | yes |
| `enqueue` | `["enqueue", job_id, [args]]` | 仕事を積む | yes |
| `commit` | `["commit"]` | commit の印 (枠が終わりに commit する) | no |

## 出し手が作れる物

`emit` が口を作るのは下の形だけです。ほかは `cannot emit: ...` で止まります (終了 code 2・`flow check` は通ります)。一覧は脚本が `bled/emit/emit.py` から読みました: 式 `c`, `l`, `ctx`, `ga`, `gi`, `list`, `dict`, `rows`, `write`, `outbox`, `enqueue`, `audit`, `builtin`・段 `set`, `do`, `setitem`, `authz`, `gate`, `in`, `body`, `check`, `if`, `for`, `fail`, `end`。`if` の条件は `["not", x]` か `["cmp", op, a, b]` (op は `==`・`!=`・`<`・`>`・`<=`・`>=`)。`builtin` は引数 1 つの `len` だけ (例 `len(rows) == 0`)。ほかの組み込み (例 `sorted`) は `emit` が止まります。本文の欄は、型・必須・長さだけを調べます。本文の欄の `min`・`max`・`enum`・`pattern` は `emit` が止まります。門は `login` と `role` だけ。出し手が作れない流れでも、`contract check`・`flow check`・`figures check` は通ります。



<!-- ref:emit_expr -->
| `emit` が作る式の種類 |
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
| `emit` が作る段 |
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

## 組み込みの関数と method

`builtin` と `meth` の式は、共有の部品を使います。契約の `parts` に、その部品を書かなければなりません (書かなければ F36・書いて使わなければ I36)。builtin の部品の id は `lib.bi.<名>`、method は族ごとに `lib.<族>.<名>`。

<!-- ref:builtin -->
| 組み込みの名前 | 部品の id |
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
| method | 部品の id (族ごと) | 対象を書き換える |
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
| `bin` の演算 |
|---|
| `%` |
| `*` |
| `**` |
| `+` |
| `-` |
| `/` |
| `//` |

<!-- ref:cmpop -->
| `cmp` の比べ方 |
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
| `isinst` の型 |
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
| 列の型 (`rows` の 3 つ目・`col_types`) |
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
| 例外の型 (`try` / `raise`) |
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

## 共有の部品の lib

`python -m bled lib build --out lib.blex` が、全部の口が前提にする共有の部品を組み、`lib.blex.names.json` を書きます。手続きは 122 個。口は番号で呼びます。出し手が使うのは自分の表の分だけで、下は組んだ物の全部の名前 (build から読みました)。

<!-- ref:lib_proc -->
| 手続き |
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

## 流れの門

`gate` の段が受ける門の種類は `admin_tier`, `claim`, `entitlement`, `entitlement_view`, `lv`, `panel`, `role`。`authz` は `panel`・`role`・`admin_tier`・`lv` を `expr` の式で読みます。枠 (流れではない) が最初に `c.ctx` を呼び、断る時に `c.audit_perm` / `c.audit_auth` を書きます。契約の `gate_<key>` の枝が、それを `must` / `may` に挙げます。

## 初めて書く人が落とした段と規則

役の門: 流れは、段 `{"op": "authz", "expr": "authz_facts", "gates": ["g2"]}` と段 `{"op": "gate", "gate": "g2"}` で始めます (契約の側は `reference_contract` の「配線」)。403 で終わる枝は、`c.audit_perm` を `must` に挙げます (F34)。書く式が複数在る時は、監査の呼びが書く式の全部の行数を運びます (N02x・`chain build` で初めて出る)。送られなかった任意の入力は、式には null でなく、文字列 U+0001 + `N` で届きます。

### 本文の欄の長さの範囲 (流して確かめた)

契約は、本文の欄 `title` に `min_len` 1・`max_len` 100 を言います。流れは、`check` の段のすぐ後で、その両方を調べます。比べは、body の局所の値の属性 (`gi` でなく `ga`) に書き、定数は契約と同じにします。この段が無いと、`chain build` は N04 で口を断ります。契約の `parts` に `lib.bi.len` を書きます。`examples/notes` の PATCH で試した結果: `contract check`・`flow check`・`emit`・`conform` が通り、`chain build` は 6 つを入れ、`seal sign` と `seal verify` が通りました。

```json
{"op": "if", "cond": ["cmp", ">", ["builtin", "len", [["ga", ["l", "body"], "title"]]], ["c", 100]],
 "then": [{"op": "fail", "branch": "input_body", "msg": ["text"], "det": ["c", null]}], "else": []}
{"op": "if", "cond": ["cmp", "<", ["builtin", "len", [["ga", ["l", "body"], "title"]]], ["c", 1]],
 "then": [{"op": "fail", "branch": "input_body", "msg": ["text"], "det": ["c", null]}], "else": []}
```

本文の欄の `min`・`max`・`enum` と、どの欄の `pattern` も、この形では調べられません。前の 3 つは `emit` が止まり (`cannot emit: min, max, enum and pattern of a body field cannot be emitted yet (only its length)`)、pattern は `chain build` が N04p を出します。原因: 出し手に規則がまだ無い。次の線: 本文の欄の数の範囲を作る。

## 式の番号の file

`<id>.exprno.json` は、契約の式の key から番号への表です (`reference_contract` の「式の番号」)。`emit` が口の隣 (`w/<id>.exprno.json`) に、`w/lib.names.json` と一緒に書き、`conform` は両方を引数 (`--exprno`・`--names`) で受けます。流れ自身には番号は出ず、式の key だけです。
