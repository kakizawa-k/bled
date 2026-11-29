# 参照: 全体の図 4 枚と、操作の足し方

全体の図 4 枚 (`org.json`・`relation.json`・`correlation.json`・`dependency.json`・形 `bled-whole/2`) は、service 全体を表します。`figures check` と `chain build` の whole の段が、全部の契約をこれに当てます。図は `{"form": "bled-whole/2", "figure": <名>, "elements": [...]}`、要素の欄は全部 `{"src": ..., "v": ..., "rule": ...}` の形です。

## 要素の型と欄

<!-- ref:fig_element -->
| 図 | 要素の型 | keys | 欄 | 意味 |
|---|---|---|---|---|
| `correlation` | `party` | `name` | `allowed_data` | 外の相手 (id = 契約の `dest`) と、渡してよい data |
| `correlation` | `screen` | `route`, `root` | `calls` | 画面の route と、呼ぶ操作 |
| `correlation` | `table` | `name` | `pii` | 表と、個人情報を持つか (`pii`) |
| `dependency` | `limits` | `name` | `max_chain_len`, `no_cycle` | 1 個だけ: 仕事の鎖の長さの上限 `max_chain_len` と `no_cycle` |
| `dependency` | `op_dep` | `method`, `path` | `recheck` | ある操作の後に確かめ直す操作 |
| `dependency` | `same_group` | `name` | `members` | 一緒に変える操作 (2 つ以上) |
| `dependency` | `task` | `name` | `calls` | 仕事。`calls` = 積む仕事 (id = 契約の `enqueues[].job`) |
| `dependency` | `timer` | `name` | `calls`, `order`, `spec` | 時計で起こす仕事・`order`・`spec` |
| `org` | `block` | `name` | `owner`, `parent`, `purpose` | 持ち主の単位 (`parent` で木)。契約は葉の塊に入る |
| `org` | `job` | `name` | `block` | 裏の仕事と、その塊 |
| `org` | `op` | `method`, `path` | `block` | 操作: keys は `method` と `path`・欄 `block`。全部の契約に要り (R1_op_listed)、契約と同じ塊でなければならない (R1_consistent) |
| `relation` | `link` | `from`, `to` | `link_name`, `read_allowed`, `write_allowed` | 塊 `from` が塊 `to` の表を使ってよいか: `read_allowed`・`write_allowed`・`link_name` |
| `relation` | `table` | `name` | `owner_block` | 表と、持ち主の塊 (`owner_block`) |

### 欄

<!-- ref:fig_field -->
| 要素 | 欄 | 型 (`ref` / `refs` は要素を指す) | 指す先 | 最小の数 |
|---|---|---|---|---|
| `correlation.party` | `allowed_data` | list | - | - |
| `correlation.screen` | `calls` | refs | org.op | - |
| `correlation.table` | `pii` | bool | - | - |
| `dependency.limits` | `max_chain_len` | int | - | - |
| `dependency.limits` | `no_cycle` | any | - | - |
| `dependency.op_dep` | `recheck` | refs | org.op | - |
| `dependency.same_group` | `members` | refs | org.op | 2 |
| `dependency.task` | `calls` | refs | dependency.task | - |
| `dependency.timer` | `calls` | refs | dependency.task | - |
| `dependency.timer` | `order` | int | - | - |
| `dependency.timer` | `spec` | obj | - | - |
| `org.block` | `owner` | text | - | - |
| `org.block` | `parent` | ref | org.block | - |
| `org.block` | `purpose` | obj | - | - |
| `org.job` | `block` | ref | org.block | - |
| `org.op` | `block` | ref | org.block | - |
| `relation.link` | `link_name` | text | - | - |
| `relation.link` | `read_allowed` | bool | - | - |
| `relation.link` | `write_allowed` | bool | - | - |
| `relation.table` | `owner_block` | ref | org.block | - |

`src` は `declared`・`inferred`・`stamped`・`empty` のどれか。`declared` と `inferred` には `rule`、`inferred` には `cand: true`、`stamped` には `by` が要ります。空の欄は `{"src": "empty", "v": null, "why": <`script`・`stamp`・`nodata` のどれか>}`。

## 検査が見る物

3 層あります。まず 4 つの file の形 (E01-E24・`reference_errors`)。最後に、対の比べ: 図のうち、契約が言う部分を、操作の契約と世界の契約から出し直し、置かれた図と丁度同じである事を求めます (`NG <図>:<要素> D1_pair ...`。「契約と図は 2 個 1」の節)。その間に、下の規則を、契約ごとに当てます (`figures check` は `NG <契約の id> <規則>: <文>` を出します。`chain build` は規則に落ちると `whole figures ng` だけなので、理由は `figures check` で見ます)。

<!-- ref:fig_rule -->
| 規則 | 見る物 | 落ちる時の文の例 | 直し方 |
|---|---|---|---|
| `R1_exists` | 契約の塊が組織図に在る | block is not in the org figure: X | add a block element to org.json |
| `R1_leaf` | 塊が葉 (子の塊が無い) | block is not a leaf: X | put the contract in a leaf block |
| `R1_consistent` | 図に操作が在れば、同じ塊を指す | org figure puts the operation in block A, the contract says block B | make org op.block and contract block equal |
| `R2_unknown_table` | 式が触る表が全部、関係図に在る | table is not in the relation figure: T | add a table element to relation.json |
| `R2_write_owner` | 他の塊の表への書きには、write_allowed の link が要る | writes table T of owner block P from block B | add a link B->P with write_allowed true |
| `R2_write_link` | (書きの規則の link の半分の名前。変異の試験用) | same as R2_write_owner | same as R2_write_owner |
| `R2_read_owner` | 他の塊の表の読みには、read_allowed か write_allowed の link が要る | reads table T of owner block P from block B | add a link B->P with read_allowed true |
| `R2_read_link` | (読みの規則の link の半分の名前。変異の試験用) | same as R2_read_owner | same as R2_read_owner |
| `R3_dest_listed` | 外への宛先が全部、相関図の party に在る | destination is not in the list of outside parties: D | add a party element with that id to correlation.json |
| `R4_job_listed` | 積む仕事が全部、依存関係図の task に在る | job is not in the dependency figure: J | add a task element to dependency.json |
| `R4_edge_listed` | 仕事の鎖の辺が、task の calls に在る | chain edge is not in the dependency figure: A -> B | add B to the calls of task A |
| `R4_acyclic` | 仕事の鎖に輪が無い | the job chain has a loop: A -> B -> A | break the loop |
| `R4_limit` | 鎖が max_chain_len を超えない | chain exceeds the limit (N): M | shorten the chain or raise limits.max_chain_len |
| `R1_op_listed` | (集合の検査) 全部の契約の操作 (method と path) が、組織図の op に在る | contract entry is not in the org figure: GET /x | add the op element to org.json |
| `R1_op_has_contract` | (集合の検査) 組織図の op に、契約が在る | an op of the org figure has no contract: GET /x | add the contract, or remove the op |
| `R2_table_used` | (集合の検査) 関係図の表を、どれかの契約が使う | a table of the relation figure is used by no contract: T | remove the table, or use it |
| `R2_link_used` | (集合の検査) 読み書きを許す link を、どれかの契約が使う | a link that allows writing is used by no contract: A->B | remove the link or set the permission to false |
| `R3_party_used` | (集合の検査) 外の相手を、どれかの契約が呼ぶ | an outside party is called by no contract: D | remove the party |
| `R4_task_used` | (集合の検査) 依存関係図の仕事を、どれかの契約が積む (か、timer から届く) | a job of the dependency figure is enqueued by no contract: J | remove the task |
| `R4_no_cycle_off` | (集合の検査) limits の no_cycle が true | the dependency figure allows loops in job chains | set no_cycle to true |
| `R1_block_used` | (集合の検査) 組織図の塊に、契約か、持つ表が在る | no contract is in block B and it owns no table | remove the block, or put a contract or a table in it |
| `R2_own_write` | 式が、自分のデータを、ほかの塊が持つ表に書かない | expression E writes its own data to table T, which block P owns (the contract is in block B) | move the write to the owner block, or put the table under the contract's block |

`R1`-`R4` が全体の図の 4 つの規則 (組織図・関係図・相関図・依存関係図) で、下線の後は個々の条件です。`R2_write_link`・`R2_read_link` は持ち主の規則の link の半分で、変異の試験が使います (文は持ち主の物)。この行は、既定では英語で、`[fix: ...]` の直し方がつきます。`BLED_LANG=ja` で日本語になります。

## 操作を足す時: どの図の何を足すか

<!-- ref:fig_add -->
| 足す物 | 組織図 | 関係図 | 相関図 | 依存関係図 |
|---|---|---|---|---|
| 新しい操作 | `op` の要素 (method・path・block)。R1_op_listed が要求する | - | - | - |
| 他の塊の表への書き | - | 表が新しければ `table`。自分の塊 -> 持ち主の `link` に `write_allowed: true` | - | - |
| 他の塊の表の読み | - | `read_allowed: true` の `link` | - | - |
| 外の相手への呼び出し | - | - | 契約の `egress[].dest` と同じ id の `party` | - |
| 仕事を積む | `job` の要素 (省略可) | - | - | 仕事の id の `task`。`calls` に積む仕事。`limits.max_chain_len` を守る |
| 新しい塊 (葉) | `parent` つきの `block` | 持つ表の `table` | - | - |

## 通しの例: 8 個目の操作

目標: `GET /notes/search?q=...` が、title に `q` を含む、tenant の notes を返す。一覧の操作 (`op_0000000a01`) に、query の欄を 1 つ足した物です。`examples/notes` の写し (ここでは `notes8`) の中で作業します。下の手順は、書いたとおりに流しました。

1. 一番近い操作を写す: `op_0000000a01.contract.json` -> `op_0000000a07.contract.json`・`op_0000000a01.flow.json` -> `op_0000000a07.flow.json`。契約の `id` を `op_0000000a07`・`title` を `GET /notes/search`・`trigger.path` を `/notes/search`・`origin.ledger_id` を `op:GET /notes/search` にする。流れの `contract` を `op_0000000a07` にする。

2. 契約: `input.fields` を、これに置き換える

<!-- example:op8_input -->
```json
[
 {
  "in": "query",
  "name": "q",
  "type": "str",
  "required": true,
  "nullable": false,
  "min_len": 1,
  "max_len": 100
 }
]
```

3. 契約: `exprs` を、この式 1 つに置き換える (key を変え、2 つ目の引数が `query.q` を取り、文が絞り込む):

<!-- example:op8_expr -->
```json
[
 {
  "key": "search_notes",
  "slot": 1,
  "tx": 1,
  "rw": "r",
  "scope": "tenant",
  "guards": [
   "row"
  ],
  "enforces": [],
  "reads": [
   "app.notes"
  ],
  "writes": [],
  "args": [
   {
    "name": "tenant",
    "use": "key",
    "src": {
     "ticket": "tenant"
    }
   },
   {
    "name": "q",
    "use": "value",
    "src": {
     "input": "query.q"
    }
   }
  ],
  "cols": [
   "id",
   "title"
  ],
  "col_types": [
   "text",
   "text"
  ],
  "after": [
   {
    "expr": "c.ctx",
    "rows": true
   }
  ],
  "after_any": [],
  "max_calls": 1,
  "max_rows": 100,
  "audit_need": [],
  "audit_emit": [],
  "sql": [
   "select n.id::text as id, n.title from app.notes n where n.tenant_id = bled.tenant() and n.title like '%' || $1->>1 || '%' order by n.id"
  ]
 }
]
```

4. 契約: `branches` を、この 3 つに置き換える (新しい `input_query` の枝は、`q` が無い・範囲外の時に `check` が終わる所。`ok` は `search_notes` を必ず呼ぶ):

<!-- example:op8_branches -->
```json
[
 {
  "key": "gate_g1",
  "by": "gate",
  "gate": "g1",
  "audit": "c.unauth",
  "must": [
   "c.ctx"
  ],
  "may": [
   "c.audit_auth"
  ],
  "built": true
 },
 {
  "key": "input_query",
  "by": "input",
  "in": [
   "query"
  ],
  "status": 422,
  "code": "E_VALIDATION",
  "text": "c.t_validation",
  "audit": null,
  "must": [
   "c.ctx"
  ],
  "may": [],
  "built": true
 },
 {
  "key": "ok",
  "by": "ok",
  "status": 200,
  "code": null,
  "text": null,
  "audit": null,
  "out": "ok",
  "must": [
   "c.ctx",
   "search_notes"
  ],
  "may": [],
  "built": true
 }
]
```

5. 流れ: `main.steps` を、これに置き換える:

<!-- example:op8_steps -->
```json
[
 {
  "op": "set",
  "to": "user",
  "v": [
   "ctx"
  ]
 },
 {
  "op": "in",
  "field": "query.q",
  "to": "q"
 },
 {
  "op": "check",
  "branches": [
   "input_query"
  ]
 },
 {
  "op": "set",
  "to": "rows",
  "v": [
   "rows",
   "search_notes",
   [
    [
     "ga",
     [
      "l",
      "user"
     ],
     "tenant_id"
    ],
    [
     "l",
     "q"
    ]
   ],
   [
    "text",
    "text"
   ]
  ]
 },
 {
  "op": "end",
  "branch": "ok",
  "v": [
   "dict",
   [
    [
     [
      "c",
      "items"
     ],
     [
      "l",
      "rows"
     ]
    ]
   ]
  ]
 }
]
```

6. 全体の図: `figures/org.json` の `elements` に、この要素を足す (ほかの 3 枚は何も要らない: 操作が使うのは、自分の塊の表 `notes` だけ):

<!-- example:op8_org -->
```json
{
 "type": "op",
 "id": "GET /notes/search",
 "keys": {
  "method": "GET",
  "path": "/notes/search"
 },
 "fields": {
  "block": {
   "src": "declared",
   "v": "notes",
   "rule": "sample"
  }
 }
}
```

7. 検査・出し手・突き合わせ・束・封を流す:

<!-- run:op8 -->
```
python -m bled contract check op_0000000a07.contract.json
python -m bled flow check op_0000000a07.contract.json op_0000000a07.flow.json
python -m bled emit op_0000000a07.contract.json op_0000000a07.flow.json --out w
python -m bled conform op_0000000a07.contract.json op_0000000a07.flow.json w/op_0000000a07.mouth.blex --names w/lib.names.json --exprno w/op_0000000a07.exprno.json
python -m bled figures check --figures figures op_0000000a01.contract.json op_0000000a02.contract.json op_0000000a03.contract.json op_0000000a04.contract.json op_0000000a05.contract.json op_0000000a06.contract.json op_0000000a07.contract.json
python -m bled emit op_0000000a01.contract.json op_0000000a01.flow.json --out w
python -m bled emit op_0000000a02.contract.json op_0000000a02.flow.json --out w
python -m bled emit op_0000000a03.contract.json op_0000000a03.flow.json --out w
python -m bled emit op_0000000a04.contract.json op_0000000a04.flow.json --out w
python -m bled emit op_0000000a05.contract.json op_0000000a05.flow.json --out w
python -m bled emit op_0000000a06.contract.json op_0000000a06.flow.json --out w
cp op_0000000a0?.contract.json op_0000000a0?.flow.json w/
python -m bled lib build --out lib.blex
python -m bled chain build w --out store --figures figures --lib lib.blex
python -m bled seal keygen --out keys
python -m bled seal sign store --key keys/seal.priv
python -m bled seal verify store --pub keys/seal.pub
```

最後の行の期待: `OK op_0000000a07`・`admitted 7, rejected 0, whole figures ok`・`OK sealed`・`ok (0)`。落ちた時は、文が規則を名指すので、`reference_errors` で引きます。よくある誤り: 流れが、契約に無い式の key を呼ぶ (F20)・読む入力の欄を宣言していない (F41)・契約に `input_query` の枝が無い (F30)・流れが使う部品を `parts` に書いていない (F36)。

## 契約と図は 2 個 1

service の文章の側は、操作ごとの契約と、世界の契約 1 枚です。4 つの図は、同じ事を、絵で言います。束が作られ、封が押されるのは、両方が同じ事を言っている時だけです: `figures check`・`chain build` の全体の図の段・封を押す道具が、契約から、4 つの図の「比べる部分」を出し直し、置かれた図と丁度同じである事を求めます。どちらかが、もう片方の親では在りません: 違った時、道具は両方を名指し、どちらが正しいかは、人が決めます。

**世界の契約**は、service の全体について言えて、1 つの操作の物ではない事を持ちます。図の dir の `world.json` です (仮の置き場)。form は `bled-world/1`。これが無ければ、図の検査は通らないので、封は押されません。

| 節 | 行の欄 | 図のどこに写るか |
|---|---|---|
| `blocks` | `name`・`parent`・`owner`・`purpose` | 組織図: block |
| `tables` | `name`・`owner_block`・`pii` (相関図に在る表だけ) | 関係図: table・相関図: table |
| `parties` | `name`・`allowed_data` | 相関図: party |
| `limits` | `name`・`max_chain_len`・`no_cycle` | 依存関係図: limits |
| `tasks` | `name`・`calls` | 依存関係図: task |
| `timers` | `name`・`calls`・`order`・`spec` | 依存関係図: timer |
| `jobs` | `name`・`block` | 組織図: job |
| `screens`・`op_deps`・`same_groups` | その要素の keys と欄 | 相関図: screen・依存関係図: op_dep・same_group |

行は、この欄を丁度持ちます: 欠けた欄・知らない欄・知らない節は断ります。1 つの節に、同じ名前の行は 1 つです。1 つの値は 1 か所: 世界の契約が持つ値を、操作の契約にもう 1 度書きません。

**操作の契約から出る物**: 操作とその塊 (`trigger.method`・`trigger.path`・`block`)・使う表と、塊の間の link と読む / 書くの印 (`exprs[].reads`・`exprs[].writes` と、`tables.owner_block`)・外の相手に送る data (`egress[].data`)。`parties.allowed_data` は、その相手に送る操作の `egress[].data` の和と、丁度同じでなければなりません。`data` の無い `egress` は、「何も送らない」と読みます。

**比べる物**: 要素の型・id・keys と、欄の値 `v` (空の欄は null)。**比べない物** (読む人の為の欄): 欄の中の `rule`・`note`、出どころの札 `src`・`why`、欄 `link_name`。要素の並びは問いません: 図は、正規形の並び (型と id の順) で比べ、その並びで store に写します。要素の並びだけが違う 2 つの図は、同じ図です。

**一緒に入った形の決まり**: 要素の id は keys から決まります (名前そのまま・link は `from->to`・操作は `METHOD path`: E22)。keys の値は、空でない文字列 (E23)。組織図の、親の無い塊は、丁度 1 つ (E24)。

食い違いは、要素と欄ごとに 1 行で出ます。文章の側の値と置き場・図の側の値を言います:

```text
NG correlation:table notes D1_pair pii: the contracts say false (world contract: tables.pii); the figure says true
```

プロジェクト直下の全 `*.contract.json` と `figures/world.json` を編集したら、`bled figures emit PROJECT` で4つの図を作成・更新できます。契約から消えた要素は図からも除かれます。値が同じ欄の注記と出どころは保持されます。値が変わった欄は契約に由来する宣言として書き直し、欄の `note` を引き継ぎます。全体の図の検査に通ってから書き込みます。

## 図の検査の限り

`figures check` は、service の全部の契約を渡して流します。そうすると集合の検査 (`R1_op_listed` ... `R4_no_cycle_off`) も走り、契約ごとの行の後に `NG <対象> <規則> <文>` が出ます。8 個目の操作を足した見本で試した結果: 古い `org.json` と 7 つの契約全部で、`figures check` は `NG op_0000000a07 R1_op_listed ...` を出して終了 code 1 でした。`chain build` は規則に落ちると `whole figures ng` だけなので、行は `figures check` で見ます。
