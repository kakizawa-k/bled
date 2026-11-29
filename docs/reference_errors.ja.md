# 参照: 終了 code と誤りの番号

## 終了 code

<!-- ref:exit_code -->
| code | どこで | 意味 | どうする |
|---|---|---|---|
| 0 | every command | 合う | - |
| 1 | every command | 合わない・検査が落ちた | その前の行を読む。規則は下の表で引く |
| 2 | every command | 入力が読めない (file が無い・JSON が壊れている・形が違う)。`emit` が流れを作れない (`cannot emit: ...`) 時も | path と file を確かめる |
| 31 | `seal verify` (printed), `runtime build` (refusal) | 判が無い・形が違う | store に `seal sign` を流す |
| 33 | `seal verify` (printed), `runtime build` | 束 (`BUNDLE.bin`) か lib の SHA-256 が、判と違う | 判の後に束が変わった: `chain build` からやり直して判を押す |
| 34 | `seal verify` (printed), `runtime build` | 署名が公開鍵と合わない | 署名した鍵の組の公開鍵を使う |
| 35 | `seal verify` (printed), `runtime build` | 判の版が床より古い | 床以上の `--version` で判を押し直す |
| 36 | `seal verify` (printed; checked by `bled.seal.seal.verify_store`) | 封の後で、store の file が変わった・消えた・足された。または記録 (MANIFEST) が無い・読めない | store を作り直して、判を押し直す。封をした store は手で直さない |

`seal verify` は番号を括弧で出し (`ok (0)`・`... (33)`)、process の終了状態は 0 か 1 です。番号は `runtime build` が断る時の code。`seal verify` が覆うのは束 (`BUNDLE.bin`)・lib の hash・署名・版で、store の全部の file を覆います: 封の後に file が変わる・足される・消える、または記録が無い・読めないと 36 です (理由の行は日本語で出ます)。`seal sign` の `not sealed: ...` と、条件の `cannot emit` の理由も、既定で日本語です。契約・流れ・図の規則・conform の行は、`BLED_LANG=ja` でなければ英語です。

## 検査の規則の番号

文字: `J` = 契約の形 (schema)・`S` = 契約の意味・`F` = 流れと契約・`N` = 流れと、意図した振る舞い (継承の検査・`chain build` の `inherit` の段)・`conform` = binary と契約・流れ。行は `NG F20 main[3]: <英語の見出し> | <詳細> [fix: ...]` の形です。直し方の列は、道具が `[fix: ...]` に出す文 (英語) です。

<!-- ref:check_code -->
| 番号 | 意味 | 直し方 (道具が出す文のまま) |
|---|---|---|
| `J` | 契約が schema の形に合わない | edit the file at the path shown so that it has the shape the message names |
| `S01` | 契約の kind と引き金の type が合わない | make the contract's kind and trigger type a pair that exists (an http trigger for read and write, a job trigger for a job) |
| `S02` | http の操作に job の欄がある | remove the job fields from this http operation, or make it a job operation |
| `S03` | 入力の欄が重なっている | rename or delete one of the two input fields with the same name |
| `S04` | 身元の門がちょうど 1 つでない | give the operation exactly one gate of the identity kind (login or similar) |
| `S05` | operator の門の scope の段が正しくない | fix the scope step of the operator gate so that it names an existing step |
| `S06` | 引数が、無い式を指している | name an expression that exists in `exprs`, or add that expression to the contract |
| `S07` | 引数が、無い列を指している | name a column that the expression returns, or add the column to `cols` |
| `S08` | 引数の出どころの式が、after / after_any に無い | add the source expression to `after` or `after_any` of this expression |
| `S09` | 式が自分を先に要る式に挙げている | remove the expression's own key from its `after` list |
| `S10` | 引数が、無い入力の欄を指している | name an input field declared in `input.fields` (or the path / query), or declare the field |
| `S11` | 書く・監査の式の、行を指す引数を、口に任せている | pass the row id from the input (src input), not a value left to the mouth |
| `S12` | この身元の門に scope は許されない | remove `scope` from the expression, or use an identity gate that allows it |
| `S13` | 文に範囲の印が無い (または範囲が合わない) | put the scope marker into the statement, or correct the declared scope |
| `S14` | 読む式が書いている | make the expression a write, or remove the write from its statement |
| `S15` | 文が空か、頭が違う | start the statement with select, insert, update, delete or with, and do not leave it empty |
| `S16` | 宣言した表と文の表が違う | make `reads` and `writes` list exactly the tables the statement touches |
| `S17` | 宣言した認可の部品が文に無い | add the declared authorization condition to the statement, or remove the declaration |
| `S18` | 監査の種類が文に固定されていない (読む式に監査の欄がある) | write the audit kind into the statement as fixed values, and give audit fields only to audit expressions |
| `S20` | 監査の要る書きの成功の枝が、監査を名指していない | name the audit of the write in the success branch, or declare `effect: none` |
| `S21` | events は sse の出力にだけ、必ず要る | give `events` for sse outputs and for no other output |
| `S22` | outbox に積む式が無い | add an expression that enqueues to the outbox, or remove the egress entry |
| `S23` | 仕事を積む式が無い | add an expression that enqueues the job, or remove the enqueue entry |
| `S24` | 冪等の様式が操作の種類に合わない | set `idempotency.mode` to `na` for a read and to a real mode for a write |
| `S25` | 本体なしの入力に required か max_bytes がある | for a no-body input remove `required` and `max_bytes` |
| `S26` | unknown の印が、何も指していない | remove the unknown marker or point it at something that exists |
| `S27` | 受け入れの版が契約の版より新しい | lower the `accept` revisions to the contract's `rev`, or raise the contract's `rev` |
| `S29` | どの枝も使わない文言がある | use the text in a branch or remove it from `texts` |
| `S30` | 読む・書く型は 1 要求 = 1 transaction (tx は 1) | set `tx` to 1 on every expression |
| `S31` | 成功の枝の状態は 1 つ | give the success branch one status code |
| `S32` | 門の強制が契約と文で食い違う | make the gate's enforcement the same in the contract and in the statement |
| `S33` | target_tenant の式に、scope の入力の欄から来る行指しの引数が無い | add the row-addressing argument that comes from the scope input field |
| `S34` | null は {"null": true} と書く | write a null argument as {"null": true} |
| `S35` | 書く式に、その式を呼んでよい役 (`roles`) が無い | 式の `roles` に、その式を呼んでよい役を書く (役の門の `roles` の中から) |
| `S36` | 書く式の役 (`roles`) が、その式が従う役の門の `roles` と違う | 式の `roles` を、従う役の門の `roles` と同じにする。1 つの書き込みだけを少ない役に絞るなら、狭い役の門を足して、式をそれに従わせる |
| `S37` | 式の文が名指す役 (`bled.has_role(array[...])`) が、契約の役の門の `roles` と違う | 文の役を、契約の役の門の `roles` と丁度同じにする |
| `S38` | 読む式の select の列の名前が、cols と違う | select の列の名前 (as …) と cols を、同じ並びで同じにする。計算した列には as で名前を付ける |
| `S39` | 門の枝の監査が、枠が書く監査と違う | 門の枝の audit に、共通の表のその門の種類の deny の audit を書く (login は c.unauth・role は c.permission_denied) |
| `S40` | 式の番号が、expr_base + slot - 1 と違う | `bled emit` をし直して、番号を expr_base と slot から出す。expr_base は整数にする |
| `F01` | unknown が残っている | settle every item in `unknown` of the flow and empty the list |
| `F02` | 式の番号の帯が割り当たっていない (または式の形が違う) | assign the expression number band for this operation |
| `F03` | 塊が決まっていない (図の契約の id が違う場合も) | decide the open block in the flow |
| `F04` | 門の合流の振る舞いが未確認 | confirm how the gates merge and record it in the flow |
| `F05` | 未翻訳の枝が残っている | translate the remaining branch into flow steps |
| `F10` | 届かない段 | remove the unreachable step or make a path reach it |
| `F11` | end か fail で終わらない道がある | end the path with an `end` or `fail` step |
| `F12` | 値を定義の前に使う | set the value before the step that uses it |
| `F20` | 流れが、契約に無い式 (か種類違い) を呼ぶ | call only expressions listed in the contract, with the right kind |
| `F21` | 式の引数の数が違う | pass as many arguments as the contract expression declares |
| `F22` | 引数の出どころが契約と流れで違う | pass the value the contract names as the argument's source |
| `F23` | 列の型の数が式の列と違う | make the column types in the flow match the expression's columns |
| `F24` | 式が、先に要る式より前に呼ばれる | call the required expression first |
| `F25` | 式が max_calls より多く呼ばれる | call the expression no more often than its `max_calls` |
| `F26` | 流れが契約の式を 1 つも呼ばない | call the contract's expression in the flow, or remove it from the contract |
| `F30` | 流れが、契約に無い門か枝を指す | use a gate or branch that the contract declares, or declare it there |
| `F31` | 契約の門の枝に、流れの gate の段が無い | add a gate step for the contract's gate branch to the flow |
| `F32` | 式が門より前に呼ばれる | move the gate step before the first expression call |
| `F33` | 門を通らずに成功する道がある | make every path that succeeds pass its gate first |
| `F34` | 未翻訳の枝の後の式が、must / may に無い | list the expression in `must` or `may` of the branch |
| `F35` | 書いたのに、成功の道が監査の式を呼ばない | call the audit expression on every success path after the write |
| `F36` | 契約が宣言していない部品を流れが使う | declare the part in the contract, or stop using it in the flow |
| `F37` | 契約が宣言していない outbox の宛先を流れが使う | declare the destination or job in the contract, or remove it from the flow |
| `F38` | 認可の段が入力の値に左右される | authorize from the ticket, not from an input value |
| `F40` | fail の文と契約の文言が合わない | make the fail message equal the contract's text for that branch |
| `F41` | 入力の欄が契約に無い | declare the input field in the contract, or stop reading it in the flow |
| `F43` | 流れに無い手続きを呼ぶ | define the procedure in the flow, or remove the call |
| `F44` | 段が main の先頭にしか置けない | move the step to the top of `main` |
| `F45` | authz / gate の段の置き場所か中身が正しくない | put the complete authz / gate step at the top of `main` |
| `F46` | loop の外の break / continue | move break / continue inside a loop |
| `F47` | catch の外の reraise | move reraise inside a catch |
| `F48` | 成功の状態は 1 つ | give the success ending one status code |
| `F50` | 宣言の id が重なっている | give each declaration its own id |
| `F51` | 成功の end の値が、契約の応答の形と違う | 成功の end から、応答の欄と丁度同じ鍵 (open: true なら含む) と同じ型の、定数の鍵の dict (か書く式の結果) を返す |
| `F52` | 行から読む列が、その式の cols に無い | 式の cols に在る列だけを読む。要るなら、select と cols の両方に列を足す |
| `F53` | 書く式の結果を、rowcount 以外の名前で読む | 書く式の結果からは rowcount を読む |
| `N01a` | 監査の失敗を握りつぶしている | do not swallow the audit failure: let it fail the request |
| `N01b` | 失敗を握りつぶして先へ進む | do not swallow the failure: let the flow end in its failure branch |
| `N02a` | 行指しの書きの結果を見ずに成功の監査を書く | check the write's row count before writing the success audit |
| `N02b` | 成功の監査に書いた行数が無い | carry the write's row count into the success audit |
| `N02x` | 書いた行数を監査に運べない | carry the write's row count into the audit (use a value the flow can pass on) |
| `N02c` | 書きの結果を見ず、見つからない終わりも不明 | check the write's result and end with the not-found branch when no row changed |
| `N03` | 成功の監査を門より前に書く | write the success audit after the gate, not before |
| `N04` | 契約の入力の範囲を流れが調べていない | check the input range that the contract states, in the flow |
| `N04p` | 契約の pattern を流れが調べられない | state the pattern in a form the flow can check, or drop the pattern |
| `N05` | 書いたのに監査なしで成功する道がある | write an audit on every path that wrote |
| `N06a` | 門でなく流れの中で認可を調べている | move the authorization check into a gate |
| `N06c` | 行に依る認可を流れの中で調べている | move the row-dependent authorization into the statement |
| `N06b` | 門を宣言したのに、流れで断らない | make the flow refuse when the gate says no, or remove the gate |
| `N07` | 入力の値が認可の対象を変える | take the authorization target from the ticket, not from an input value |
| `N08a` | 文に tenant の境界が無い | add the tenant condition bled.tenant() to the statement |
| `N08b` | tenant の境界を口の中で比べている | remove the tenant comparison from the mouth and rely on the statement |
| `N08c` | tenant の境界を口の中で比べている (機械では消せない) | remove the tenant comparison from the mouth by hand |
| `N09a` | ある段が必ず 500 で終わる | remove the step that always ends in a 500 |
| `N09b` | null の列を読んで 500 で終わる道がある | handle the null column before using it |
| `N10a` | 届かない段 (継承) | remove the unreachable step |
| `N10b` | 呼ばれない手続きがある | call the procedure or delete it |
| `N10c` | 置いたが読まれない値がある | read the value or stop setting it |
| `N10d` | 使われない文言がある | use the text or remove it |
| `N11` | 流れの途中の commit の印 | remove the commit marker from the middle of the flow |
| `N12` | 監査の対象の id が行の id でない | audit a row id, not another value |
| `N12x` | 書く引数が口の作った値 | pass the write argument from the input or the ticket, not from a value the mouth made |
| `N16` | 空の if (翻訳で枝が落ちたかもしれない) | fill the empty if with its steps, or remove it |
| `N13` | 門と文の認可の条件が食い違う | make the gate and the statement's authorization condition say the same |
| `N15` | 行の持ち主を口の中でだけ調べている | check the row owner in the statement, not only in the mouth |
| `N15x` | 行の持ち主を口の中でだけ調べている (機械では直せない) | check the row owner in the statement by hand |
| `conform` | 口の binary が契約と流れに合わない | run `bled emit` again for this contract and flow; if it still fails, the contract or the flow changed after the mouth was built |

情報の行 (`I..`) は失敗ではありません: `I07`・`I12`・`I36` (契約が部品を宣言したが流れが使わない)・`I41`・`I43`。

## 全体の図の規則

`reference_figures` の規則の表を見ます (`R1_exists` ... `R4_limit`)。規則の名前が番号で、`R2_write_owner` を、人は「R2」と呼びます。数は 22。

## 図の 4 つの file の形の誤り

<!-- ref:fig_form_code -->
| 番号 | 意味 | 直し方 |
|---|---|---|
| `E01` | 図が無い・form か figure の印が違う | give all four files (org, relation, correlation, dependency) with form bled-whole/2 and the right figure name |
| `E02` | 未知の要素の型 | use only the element types of the table in reference_figures |
| `E03` | id が無い・keys の欄が違う | give an id string and exactly the keys the type needs |
| `E04` | 同じ型の中で id が重なっている | make ids unique |
| `E05` | fields が無い・欄が欠けている | give every field of the element type |
| `E06` | 未知の欄 | remove the field |
| `E07` | 欄が {v, src} の形でない | write every field as {src, v, ...} |
| `E08` | 出どころ (src) の値が違う | use a src value from form.src_values |
| `E09` | 規則名が無い・候補の印が違う | give rule for declared / inferred; cand true only for inferred |
| `E10` | 空の欄の形が違う | write {src: empty, v: null, why: <allowed reason>} |
| `E11` | 値の型が違う | give the type the field declares |
| `E12` | 参照切れ | point to an existing id |
| `E13` | 親子の輪 | break the loop in parent |
| `E14` | 葉でない塊に入っている | put the op in a leaf block |
| `E15` | あるべき図の要素が無い | add the element to the other figure |
| `E16` | 持ってはいけない鍵がある | remove the key |
| `E17` | 集合が整っていない (重複か順序)・小さい | sort the list, remove duplicates, meet the minimum |
| `E18` | 1 個でなければならない要素が 0 個か複数 | keep exactly one |
| `E19` | keys の参照切れ | point from / to at existing blocks |
| `E20` | 判を押した人の記録が無い | give by for src stamped |
| `E21` | 1 個だけの要素の id が、決まった id と違う | use the id the form fixes for that element |
| `E22` | 要素の id が、keys から決まる id と違う | id を keys から作る: 名前そのまま・link は `from->to`・操作は `METHOD path` |
| `E23` | keys の値が、空でない文字列でない | keys の値は、どれも、空でない文字列で書く |
| `E24` | 組織図の根 (親の無い塊) が、丁度 1 つでない | 1 つを除いて、どの塊にも親を書く |
| `D1_pair` | 契約 (操作の契約と世界の契約) と図が、名指した要素と欄で、同じ事を言っていない | どちらが正しいかを決めて、もう片方を直す。行は、文章の側の値と置き場・図の側の値を言う |
| `D2_roles` | 役の門の無い操作は、どの役も入れるのに、その書く式が、操作の契約の全部が名指す役より少ない役しか許していない | 書く式に、その役を全部書く。または、操作に役の門を足して、式をそれに従わせる |

## 束の段 (`chain build`)

<!-- ref:chain_stage -->
| 段 | 流す物 |
|---|---|
| `contract` | 契約の検査 (J・S) |
| `flow` | 流れの検査 (F) |
| `inherit` | 流れと意図の検査 (N) |
| `conform` | binary と契約・流れ |
| `audit_flow` | 流れの、成功の道の監査 |
| `audit_mouth` | binary の、成功の道の監査 |
| `gates` | binary の門の段と契約 |
| `allow` | 契約の式から作る許可の表 |
| `whole` | 全体の図 (集合に 1 回) |

段の状態は `ok`・`ng`・`unmodeled` (検査が読めない・通さない)・`error` (検査が例外・通さない)・`absent` (whole だけ。`--figures` が無いと `whole figures absent`)。段に落ちた口は `rejected` に入り、その行が段を名指します。落ちた口は store に入りません。

## `conform` の文

<!-- ref:conform_msg -->
| 文の頭 | 意味 | 直し方 |
|---|---|---|
| `paths exist only in the binary / only in the contract and flow` | 口に、契約と流れに無い道が在る (逆も) | 今の契約と流れから `emit` で口を作り直す |
| `param ...` (numbers only) | 入力の型や範囲が違う (例 `path.id` の str と int) | `emit` をやり直す |
| `the number of called procedures differs` | binary が呼ぶ部品の数が違う | 同じ lib で `emit` し直す |
| `the mouth compares a route string ...` | 口の経路の照合が契約の経路と合わない | `emit` し直す |
| `cannot read: ...` | 入力 file が読めない。契約に無い名前の事が多い | 先に `flow check` を流す |
