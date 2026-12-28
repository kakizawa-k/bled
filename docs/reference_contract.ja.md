# 参照: 契約の file

契約 (`<id>.contract.json`・形 `bled-contract/2`) は、操作 1 つの約束を書いた file です: 誰が呼べるか・何を読み書きするか・どの SQL の文 (式) を走らせてよいか・終わり方は何通りか。口 (binary) と流れは、この契約に当てて調べます。この頁は schema (`bled/contract/schema.json`) の欄を、脚本で全部拾って並べ、検査が何を見るかを添えた物です。

## 近い操作の写しから始める

ゼロから書かず、`examples/notes` の一番近い操作の契約を写して、違う所だけ変えます (読む = `op_0000000a01`・監査つきの書き = `op_0000000a02`・path 変数と role の門 = `op_0000000a03`)。`python -m bled new <dir>` で、操作 1 つの雛形も出来ます。id は `op_` か `job_` に 十六進の 10 桁で、file の名前の頭にもなります (`op_0000000a07.contract.json`・`op_0000000a07.flow.json`)。8 個目の操作を足す通しの例は `reference_figures` に在ります。

`c.ctx` の列は `bled/contract/common.json` にあります。模擬データでは先頭の印の後に
`user_id`、`tenant_id`、JSON の配列文字列にした `roles` を並べます。
[新しい形式の例](install.ja.md) を参照してください。式を含む操作は、組む前に整数の
`expr_base` を決めます。式の番号は `expr_base + slot - 1` です。

## 全体の形

最上位の欄は全部必須で、余分な key は許されません。要らない配列は空 (`[]`・`{}`) で書きます。

## 全部の欄

列: 場所 (`top` = 最上位・`x.y` = x の中の y・`x[種類]` = kind / type / mode がその値の時の形・`#n` = n 番目に許される形)・欄・必須・型・許す値と範囲・意味・見本の契約から拾った例 (無ければ最初に許される値)・検査が見る所 (code の意味は `reference_errors`)。

### `top`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| top | `form` | yes | const | "bled-contract/2" | 形の印。bled-contract/2 でなければならない。 | "bled-contract/2" | J |
| top | `id` | yes | ref | contract_id | 契約の id: op_ か job_ に 十六進の 10 桁。file の名前の頭にもなる。 | "op_0000000a01" | J, F03 |
| top | `rev` | yes | integer | minimum=1 | 契約の版 (整数)。受け入れの記録はこれより新しくてはいけない。 | 1 | S27 |
| top | `kind` | yes | enum | "read" / "write" / "stream" / "job" | 契約の種類: read・write・stream・job。 | "read" | S01, S02, S04 |
| top | `title` | yes | string | minLength=1 | 人が読む名前 (例 POST /notes)。 | "GET /notes" | J |
| top | `block` | yes | string | - | この操作を持つ塊 (組織図の葉) の名前。 | "notes" | R1_exists, R1_leaf, R1_consistent |
| top | `expr_base` | yes | integer\|null | minimum=10000; maximum=65505 | 最初の式の番号。slot k の番号 = base + k - 1 (null は下書きの値)。 | 10000 | F02 |
| top | `trigger` | yes | ref | trigger | 操作を起こす物: http (method・path)・clock (schedule)・queue (再試行の規則)。 | {"type": "http", "method": "GET", "path": "/notes"} | S01, R1_consistent |
| top | `origin` | yes | ref | origin | 契約の出どころ (relation の copy か split・台帳・handler・file)。 | {"relation": "copy", "ledger_id": "op:GET /notes", "ledge... | J |
| top | `input` | yes | ref | input | 入力の説明: dialect・body・fields。(出どころでは query.title のような参照。) | {"dialect": "strict", "body": {"media": "none", "required... | S10, S25, F41 |
| top | `gates` | yes | array | minItems=1; items: gate | 門 (誰が呼べるか)。身元の門がちょうど 1 つ要る。 | [{"key": "g1", "kind": "login", "from": ["session"], "cha... | S04, S05, S12, F31-F33 |
| top | `texts` | yes | object | values: text | 操作の文言の表 (key -> s・n)。 | {"t_not_found": {"s": "note not found", "n": 0}} | S29 |
| top | `audits` | yes | object | values: audit | 監査の種類の表 (名前 -> category・action・origin)。 | {"note_created": {"category": "notes", "action": "create"... | S18, S20, J |
| top | `exprs` | yes | array | items: expr | 操作が走らせてよい SQL の文 (式)。口は SQL を書かず、番号で呼ぶ。 | [{"key": "list_notes", "slot": 1, "tx": 1, "rw": "r", "sc... | S06-S18, S30, S32, F20-F26 |
| top | `branches` | yes | array | minItems=1; items: branch | 操作の終わりの全部 (門の断り・入力の誤り・成功など)。 | [{"key": "gate_g1", "by": "gate", "gate": "g1", "audit": ... | S20, S29, S31, F11, F30, F31 |
| top | `outputs` | yes | object | values: output | 応答の形の表 (名前 -> media・open・fields)。 | {"ok": {"media": "json", "open": false, "fields": [{"name... | S21, J |
| top | `egress` | yes | array | items: egress | 外の相手への呼び出しの一覧。 | [{"key": "mail", "dest": "d.mail_gateway", "class": "mail... | S22, R3_dest_listed, F37 |
| top | `enqueues` | yes | array | items: enqueue | この操作が積む仕事の一覧。 | [{"job": "job_00000000b1", "expr": "enqueue_send", "max":... | S23, R4_* |
| top | `idempotency` | yes | ref | idempotency | 同じ要求の繰り返しの扱い: na (読む型)・none・natural・key。 | {"mode": "na"} | S24 |
| top | `limits` | yes | ref | limits | 1 要求の資源の上限 (時間・memory・byte・DB 呼び出し)。 | {"time_ms": 4000, "mem_kb": 256, "req_bytes": 8192, "resp... | J |
| top | `parts` | yes | array | items: string | 流れが使う共有の部品 (例 lib.bi.len)。流れが使う部品は全部ここに書く。 | items: string | F36 (used but undeclared), I36 (declared but unused) |
| top | `filled` | yes | ref | filled | 契約の各部を誰が埋めたか: machine・transpiler・run_record・ai・default。 | {"input": "machine", "gates": "machine", "exprs": "machin... | J |
| top | `unknown` | yes | array | items: string | まだ分かっていない所の JSON pointer の一覧。空でなければ F01。 | items: string | S26, F01 |
| top | `accept` | yes | array | items: accept | 受け入れの記録: どの版の契約に、どの binary の、どの流しを受け入れたか。 | items: accept | J; S27 (rev not newer than the contract) |

### `trigger[http]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| trigger[http] | `type` | yes | const | "http" | 引き金の種類。見出しの形で固定 (http・clock・queue)。 | "http" | J, N04 |
| trigger[http] | `method` | yes | enum | "GET" / "POST" / "PUT" / "PATCH" / "DELETE" | HTTP の method。 | "GET" | R1_consistent |
| trigger[http] | `path` | yes | string | - | 経路の path。{名} が path の変数。 | "/notes" | R1_consistent, F41 |

### `trigger[clock]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| trigger[clock] | `type` | yes | const | "clock" | 引き金の種類。見出しの形で固定 (http・clock・queue)。 | "clock" | J, N04 |
| trigger[clock] | `schedule` | yes | oneOf | - | clock の引き金: every_s か、daily_at と tz。 | - | J |
| trigger[clock] | `fanout` | yes | oneOf | - | clock の引き金: 対象ごとに 1 回走らせる契約の id。 | - | J |

### `trigger[clock].schedule#0`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| trigger[clock].schedule#0 | `every_s` | yes | integer | minimum=1 | clock の引き金: N 秒ごと。 | minimum=1 | J |

### `trigger[clock].schedule#1`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| trigger[clock].schedule#1 | `daily_at` | yes | string | - | clock の引き金: 毎日の時刻 (HH:MM)。 | - | J |
| trigger[clock].schedule#1 | `tz` | yes | enum | "UTC" / "Asia/Tokyo" | clock の引き金: time zone (UTC か Asia/Tokyo)。 | "UTC" | J |

### `trigger[queue]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| trigger[queue] | `type` | yes | const | "queue" | 引き金の種類。見出しの形で固定 (http・clock・queue)。 | "queue" | J, N04 |
| trigger[queue] | `max_attempts` | yes | integer | minimum=1 | queue の引き金: 何回試して駄目なら終わりにするか。 | minimum=1 | J |
| trigger[queue] | `backoff_base_s` | yes | integer | minimum=0 | queue の引き金: 最初の再試行までの秒。 | minimum=0 | J |
| trigger[queue] | `backoff_max_s` | yes | integer | minimum=0 | queue の引き金: 再試行の待ちの上限の秒。 | minimum=0 | J |
| trigger[queue] | `resumable` | yes | boolean | - | queue の引き金: 止まった後に続きから出来るなら true。 | - | J |

### `origin`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| origin | `relation` | yes | enum | "copy" / "split" | 出自: 元の handler の copy か split。 | "copy" | J |
| origin | `ledger_id` | yes | string | - | 出自: 契約の元の台帳の項の id。 | "op:GET /notes" | J |
| origin | `ledger_digest` | yes | string | - | 出自: 台帳の項の指紋。 | "0000000000000000" | J |
| origin | `handler` | yes | string\|null | - | 出自: 元の handler の名前 (無ければ null)。 | - | J |
| origin | `file` | yes | string\|null | - | 出自: 元の handler の source の file (無ければ null)。 | - | J |
| origin | `line` | yes | integer\|null | minimum=1 | 出自: 元の file の行 (無ければ null)。 | minimum=1 | J |
| origin | `lines` | yes | integer\|null | minimum=1 | 出自: 元の handler の行数。 | minimum=1 | J |
| origin | `run_records` | yes | array | items: string | 出自: 契約を作る元にした実行の記録の id。 | items: string | J |

### `field`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| field | `in` | yes | enum | "path" / "query" / "header" / "body" / "job" | 入力の欄の場所 (path・query・header・body・job)。枝では、受け持つ場所の一覧。 | "query" | S03, S10, F41 |
| field | `name` | yes | string | - | 欄・引数・事象・出力の欄の名前。 | "title" | S03, F41 |
| field | `type` | yes | enum | "str" / "int" / "float" / "bool" / "date" / "datetime" / "list" / "object" / "file" / "any" | 入力の欄の値の型: str・int・float・bool・date・datetime・list・object・file・any。 | "str" | J, N04 |
| field | `items` | no | enum | "str" / "int" / "float" / "bool" / "date" / "datetime" / "object" / "file" / "any" | list 型の入力の欄: 要素の型。 | "str" | J |
| field | `required` | yes | boolean | - | 必ず要るなら true。 | false | S25, J |
| field | `nullable` | yes | boolean | - | null を許すなら true。 | false | J, N09b |
| field | `default` | no | any | - | 入力が無い時の既定値。 | - | J |
| field | `min` | no | number | - | 入力の数: 許す最小。 | 1 | J, N04 |
| field | `max` | no | number | - | 入力の数: 許す最大。 | 3 | J, N04 |
| field | `min_len` | no | integer | minimum=0 | 入力の文字列: 許す最短。 | 1 | J, N04 |
| field | `max_len` | no | integer | minimum=0 | 入力の文字列: 許す最長。 | 100 | J, N04 |
| field | `enum` | no | array | minItems=1 | 入力の欄の許す値の一覧。 | minItems=1 | J, N04 |
| field | `pattern` | no | string | - | 入力の文字列: 合わなければならない正規表現。 | - | J, N04p |

### `out_field`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| out_field | `name` | yes | string | - | 欄・引数・事象・出力の欄の名前。 | "items" | S03, F41 |
| out_field | `type` | yes | enum | "str" / "int" / "float" / "bool" / "date" / "datetime" / "list" / "object" / "any" | 出力の欄の値の型: str・int・float・bool・date・datetime・list・object・any。 | "list" | J, N04 |
| out_field | `nullable` | yes | boolean | - | null を許すなら true。 | false | J, N09b |

### `input`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| input | `dialect` | yes | enum | "pydantic_v2_lax" / "strict" | 入力の型の変換の流儀: strict か pydantic_v2_lax。 | "strict" | J |
| input | `body` | yes | object | - | 入力: 要求の本体の説明 (media・required・extra・max_bytes)。 | {"media": "none", "required": false, "extra": "ignore", "... | S25, J |
| input | `fields` | yes | array | items: field | 欄の一覧 (入力・出力・事象の欄)。 | [{"in": "query", "name": "title", "type": "str", "require... | S03, S10, F41, N04 |

### `input.body`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| input.body | `media` | yes | enum | "none" / "json" / "multipart" / "bytes" | 本体・出力の種類 (入力: none・json・multipart・bytes。出力: json・sse・bytes・empty・details)。 | "none" | S21, S25 |
| input.body | `required` | yes | boolean | - | 必ず要るなら true。 | false | S25, J |
| input.body | `extra` | yes | enum | "ignore" / "forbid" | 本体: 知らない key を無視 (ignore) か拒む (forbid) か。 | "ignore" | J |
| input.body | `max_bytes` | yes | integer | minimum=0 | 本体の大きさの上限 (byte)。media が none なら 0。 | 0 | S25 |

### `gate`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate | `key` | yes | ref | local_key | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | "g1" | J, S03, F50 |

### `gate[login]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[login] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | "g1" | J, S03, F50 |
| gate[login] | `kind` | yes | const | "login" | 門の種類。見出しの形で固定。 | "login" | S01, S02, S04 |
| gate[login] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | ["session"] | J |
| gate[login] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[panel|role]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[panel\|role] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[panel\|role] | `kind` | yes | enum | "panel" / "role" | 門の種類。見出しの形で固定。 | "panel" | S01, S02, S04 |
| gate[panel\|role] | `roles` | yes | array | minItems=1; items: string | role の門: 通す役 (一覧)。 | minItems=1 | J |
| gate[panel\|role] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[panel\|role] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[admin_tier]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[admin_tier] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[admin_tier] | `kind` | yes | const | "admin_tier" | 門の種類。見出しの形で固定。 | "admin_tier" | S01, S02, S04 |
| gate[admin_tier] | `min` | yes | integer | minimum=1 | 入力の数: 許す最小。 | minimum=1 | J, N04 |
| gate[admin_tier] | `exec_read` | yes | boolean | - | admin_tier の門: 読む操作にも門を掛けるなら true。 | - | J |
| gate[admin_tier] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[admin_tier] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[lv]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[lv] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[lv] | `kind` | yes | const | "lv" | 門の種類。見出しの形で固定。 | "lv" | S01, S02, S04 |
| gate[lv] | `min` | yes | integer | minimum=1 | 入力の数: 許す最小。 | minimum=1 | J, N04 |
| gate[lv] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[lv] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[entitlement|entitlement_view]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[entitlement\|entitlement_view] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[entitlement\|entitlement_view] | `kind` | yes | enum | "entitlement" / "entitlement_view" | 門の種類。見出しの形で固定。 | "entitlement" | S01, S02, S04 |
| gate[entitlement\|entitlement_view] | `subject` | yes | string | - | entitlement の門: 権利を持たなければならない対象。 | - | J |
| gate[entitlement\|entitlement_view] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[entitlement\|entitlement_view] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[claim]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[claim] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[claim] | `kind` | yes | const | "claim" | 門の種類。見出しの形で固定。 | "claim" | S01, S02, S04 |
| gate[claim] | `claim` | yes | string | - | claim の門: 呼び手が持っていなければならない claim の名前。 | - | J |
| gate[claim] | `or_admin_tier` | yes | integer\|null | minimum=1 | claim の門: claim が無くても通す管理の階 (無ければ null)。 | minimum=1 | J |
| gate[claim] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[claim] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[operator]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[operator] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[operator] | `kind` | yes | const | "operator" | 門の種類。見出しの形で固定。 | "operator" | S01, S02, S04 |
| gate[operator] | `steps` | yes | array | - | operator の門: 段の一覧 (panel・scope・roles と mode)。 | - | S05 |
| gate[operator] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[operator] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[operator].steps[]#0`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[operator].steps[]#0 | `panel` | yes | array | minItems=1; items: string | operator の門の段: panel の一覧。 | minItems=1 | S05 |

### `gate[operator].steps[]#1`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[operator].steps[]#1 | `scope` | yes | ref | input_ref | 文の範囲: none・tenant・tenant_user・shared・target_tenant・credential・fleet_ids。 | input_ref | S12, S13, S33, N08a |

### `gate[operator].steps[]#2`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[operator].steps[]#2 | `roles` | yes | array | minItems=1; items: string | role の門: 通す役 (一覧)。 | minItems=1 | J |
| gate[operator].steps[]#2 | `mode` | yes | enum | "expand" / "raw" | 冪等の様式。operator の門の steps では expand か raw。 | "expand" | S24 |

### `gate[public]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[public] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[public] | `kind` | yes | const | "public" | 門の種類。見出しの形で固定。 | "public" | S01, S02, S04 |
| gate[public] | `rate_per_min` | yes | integer | minimum=1 | public の門: 1 分あたりの要求の上限。 | minimum=1 | J |
| gate[public] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[public] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[credential]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[credential] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[credential] | `kind` | yes | const | "credential" | 門の種類。見出しの形で固定。 | "credential" | S01, S02, S04 |
| gate[credential] | `scheme` | yes | enum | "api_key" / "scim" / "device" / "bridge" / "audit_export" / "oauth_client" / "signed_link" / "webhook_signature" | credential の門: 方式 (api_key・scim・device・bridge など)。 | "api_key" | J |
| gate[credential] | `scopes` | yes | array | items: string | credential の門: scope の一覧。 | items: string | J |
| gate[credential] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[credential] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[job_ticket]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[job_ticket] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[job_ticket] | `kind` | yes | const | "job_ticket" | 門の種類。見出しの形で固定。 | "job_ticket" | S01, S02, S04 |
| gate[job_ticket] | `scope` | yes | enum | "tenant_user" / "tenant" / "fleet" | 文の範囲: none・tenant・tenant_user・shared・target_tenant・credential・fleet_ids。 | "tenant_user" | S12, S13, S33, N08a |
| gate[job_ticket] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[job_ticket] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `gate[other]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| gate[other] | `key` | yes | any | - | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | - | J, S03, F50 |
| gate[other] | `kind` | yes | const | "other" | 門の種類。見出しの形で固定。 | "other" | S01, S02, S04 |
| gate[other] | `name` | yes | string | minLength=1 | 欄・引数・事象・出力の欄の名前。 | minLength=1 | S03, F41 |
| gate[other] | `from` | yes | array | items: string | 元のどこから読んだか (文字列の一覧。例 session)。 | items: string | J |
| gate[other] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | 元の振る舞いに比べた門の強さ: same・stricter・looser・unknown。 | "same" | J |

### `text`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| text | `s` | yes | string | - | 文言: 文字列。 | "note not found" | S29, F40 |
| text | `n` | yes | integer | minimum=0; maximum=9 | 文言: 文の番号。 | 0 | J |

### `audit`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| audit | `category` | yes | string | - | 監査の行に書く分類の語 (文に固定で書く)。 | "notes" | S18 |
| audit | `action` | yes | string | - | 監査の行に書く操作の語 (文に固定で書く)。 | "create" | S18 |
| audit | `origin` | yes | enum | "orig" / "added" | 契約の出どころ (relation の copy か split・台帳・handler・file)。 | "added" | J |

### `arg_src[#0]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg_src[#0] | `input` | yes | ref | input_ref | 入力の説明: dialect・body・fields。(出どころでは query.title のような参照。) | "query.title" | S10, S25, F41 |

### `arg_src[#1]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg_src[#1] | `expr` | yes | ref | expr_ref | この契約の式の名前 (c.<名> = 共通の式)。 | "c.ctx" | S06 |
| arg_src[#1] | `arg` | yes | ref | local_key | (出どころの 1 つ) 別の式の引数の名前。その値を使い回す。 | local_key | S06 |

### `arg_src[#2]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg_src[#2] | `expr` | yes | ref | expr_ref | この契約の式の名前 (c.<名> = 共通の式)。 | "c.ctx" | S06 |
| arg_src[#2] | `col` | yes | ref | local_key | 式の結果の列の名前 (1 つ)。 | local_key | S07 |

### `arg_src[#3]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg_src[#3] | `ticket` | yes | enum | "user" / "tenant" | (出どころの 1 つ) 呼び手の券から取る値: user か tenant。 | "tenant" | S06 |

### `arg_src[#4]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg_src[#4] | `const` | yes | string | - | (出どころの 1 つ) 固定の文字列。 | - | J |

### `arg_src[#5]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg_src[#5] | `mouth` | yes | const | true | (出どころの 1 つ) true = 口が作る値 (要求の id・ip・status など)。 | true | S11, N12x |

### `arg_src[#6]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg_src[#6] | `null` | yes | const | true | (出どころの 1 つ) true = null を渡す。{"null": true} と書く。 | true | S34 |

### `arg`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| arg | `name` | yes | ref | local_key | 欄・引数・事象・出力の欄の名前。 | "tenant" | S03, F41 |
| arg | `use` | yes | enum | "key" / "value" | 引数の用途: key (行を指す) か value。 | "key" | S11 |
| arg | `src` | yes | ref | arg_src | 引数の値の出どころ: input・expr+arg・expr+col・ticket・const・mouth・null。 | {"ticket": "tenant"} | S06, S07, S10, S11, F22 |

### `after_item[#0]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| after_item[#0] | `expr` | yes | ref | expr_ref | この契約の式の名前 (c.<名> = 共通の式)。 | "c.ctx" | S06 |
| after_item[#0] | `rows` | yes | boolean | - | after の項: true = 前の式が行を返した (書いた) 事が要る。 | true | F24 |

### `after_item[#1]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| after_item[#1] | `expr` | yes | ref | expr_ref | この契約の式の名前 (c.<名> = 共通の式)。 | "c.ctx" | S06 |
| after_item[#1] | `col` | yes | ref | local_key | 式の結果の列の名前 (1 つ)。 | local_key | S07 |
| after_item[#1] | `eq` | yes | string | - | after の項: 前の式の行の列がこの値でなければならない。 | - | S07 |

### `expr`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| expr | `key` | yes | ref | local_key | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | "list_notes" | J, S03, F50 |
| expr | `slot` | yes | integer | minimum=1; maximum=29 | 契約の中の式の順 (1, 2, ...)。expr_base と合わせて番号になる。 | 1 | F02 |
| expr | `tx` | yes | integer | minimum=0; maximum=99 | transaction の番号。いつも 1 (1 要求 = 1 transaction)。 | 1 | S30 |
| expr | `rw` | yes | enum | "r" / "w" / "a" | r = 読む・w = 書く・a = 監査を書く。 | "r" | S14, S18 |
| expr | `scope` | yes | enum | "none" / "tenant" / "tenant_user" / "shared" / "target_tenant" / "credential" / "fleet_ids" | 文の範囲: none・tenant・tenant_user・shared・target_tenant・credential・fleet_ids。 | "tenant" | S12, S13, S33, N08a |
| expr | `guards` | yes | array | items: string | 文を守る層 (row = 行の方針)。 | ["row"] | J |
| expr | `reads` | yes | array | items: table | 文が読む表 (schema.表)。 | ["app.notes"] | S16, R2_read_owner |
| expr | `writes` | yes | array | items: table | 文が書く表。表の持ち主の塊が書いてよいと言わなければならない。 | ["app.notes"] | S14, S16, R2_write_owner |
| expr | `args` | yes | array | items: arg | 式の引数。文が読む順 ($1 は引数全部の JSON の配列で、0 から数える)。 | [{"name": "tenant", "use": "key", "src": {"ticket": "tena... | S06, S07, S10, S11, F21, F22 |
| expr | `cols` | yes | array | minItems=1; items: local_key | 式が返す列の名前。 | ["id", "title"] | S07, F23 |
| expr | `after` | yes | array | items: after_item | この式の前に、必ず呼んでおく式 (全部)。rows が true なら、前の式が行を返した (書いた) 事も要る。 | [{"expr": "c.ctx", "rows": true}] | S06, S08, S09, F24 |
| expr | `after_any` | yes | array | items: after_item | after と同じだが、並べた式のどれか 1 つでよい。 | items: after_item | S06, S08 |
| expr | `max_calls` | yes | integer | minimum=1 | 1 要求での、この式の呼び出しの上限。 | 1 | F25 |
| expr | `max_rows` | yes | integer | minimum=1 | 式が返す・書く行数の上限。 | 100 | J |
| expr | `audit_need` | yes | array | items: audit_ref | この書きが成功したら、同じ transaction で書かなければならない監査の種類。 | ["note_created"] | S20, F35, N05 |
| expr | `audit_emit` | yes | array | items: audit_ref | この式が書く監査の種類 (監査の式 = rw が a だけ)。 | ["note_created"] | S18, S20 |
| expr | `audit_col` | no | ref | local_key | 監査の式が、対象の行の id を運ぶ列。 | local_key | S07 |
| expr | `sql` | yes | array | items: string | 文 (文字列の一覧)。$1 = 引数の JSON の配列 (0 から)。tenant の範囲には bled.tenant() の条件が要る。 | ["select n.id::text as id, n.title from app.notes n where... | S13-S18, N08a |
| expr | `note` | no | string | - | 人の為の自由な文。検査しない。 | - | - |
| expr | `col_types` | yes | array | minItems=1; items: text / int / float / num / bool / ts / date / json | 列ごとの型。cols と同じ順 (text・int・float・num・bool・ts・date・json)。 | ["text", "text"] | F23 |
| expr | `enforces` | yes | array | items: local_key | 文の中で自分で守っている門の key。 | ["g2"] | S32, N13 |

### `branch`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| branch | `key` | yes | ref | local_key | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | "gate_g1" | J, S03, F50 |
| branch | `by` | yes | enum | "ok" / "gate" / "input" / "state" / "unbuilt" | 枝の種類: ok・gate・input・state・unbuilt。 | "gate" | J, S20, F31 |
| branch | `gate` | no | ref | local_key | 枝: この枝が断りになる門の key。 | "g1" | F30, F31, F32 |
| branch | `in` | no | array | minItems=1; items: path / query / header / body / job | 入力の欄の場所 (path・query・header・body・job)。枝では、受け持つ場所の一覧。 | ["query"] | S03, S10, F41 |
| branch | `phase` | no | enum | "head" / "stream" | stream の枝: head か stream。 | "head" | J |
| branch | `status` | no | integer | minimum=200; maximum=599 | 枝の HTTP の状態 (成功は 1 つ)。 | 200 | S31, F48 |
| branch | `code` | no | string\|null | - | 枝の誤りの code の文字列 (成功は null)。 | "E_VALIDATION" | J, F40 |
| branch | `text` | no | oneOf | - | 枝: 文言の参照 (c.<共通> か texts の key)。 | "c.t_validation" | S29, F40 |
| branch | `result` | no | enum | "done" / "retry" / "dead" / "more" | job の枝の結果: done・retry・dead・more。 | "done" | J |
| branch | `audit` | yes | oneOf | - | 枝が残す監査の種類の名前 (無ければ null)。 | "note_created" | S20, F35, N05 |
| branch | `out` | no | oneOf | - | 枝が返す出力 (outputs) の key。 | "ok" | J |
| branch | `must` | yes | array | items: expr_ref | 枝: この枝の道が必ず呼ぶ式。 | ["c.ctx"] | F34, F35 |
| branch | `may` | yes | array | items: expr_ref | 枝: この枝の道が呼んでもよい式。 | ["c.audit_auth"] | F34, F35 |
| branch | `built` | yes | boolean | - | 流れがこの枝を作ってあれば true。まだなら false (契約は述べておく)。 | true | F05, J |
| branch | `note` | no | string | - | 人の為の自由な文。検査しない。 | - | - |
| branch | `effect` | no | const | "none" | 枝: none だけ = 何も書かない成功 (書く式も監査も要らない)。 | "none" | S20, F35, N05 |

### `output`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| output | `media` | yes | enum | "json" / "sse" / "bytes" / "empty" / "details" | 本体・出力の種類 (入力: none・json・multipart・bytes。出力: json・sse・bytes・empty・details)。 | "json" | S21, S25 |
| output | `open` | yes | boolean | - | 出力: 余分な key が出てよいなら true。 | false | J |
| output | `fields` | yes | array | items: out_field | 欄の一覧 (入力・出力・事象の欄)。 | [{"name": "items", "type": "list", "nullable": false}] | S03, S10, F41, N04 |
| output | `headers` | no | object | - | 出力: 応答の header (名前 -> 値)。 | - | J |
| output | `events` | no | array | minItems=1; items: object | sse の出力: 事象の名前と欄 (media が sse の時だけ、必ず要る)。 | minItems=1 | S21 |

### `output.events[]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| output.events[] | `name` | yes | string | - | 欄・引数・事象・出力の欄の名前。 | "items" | S03, F41 |
| output.events[] | `repeat` | yes | enum | "one" / "opt" / "many" | 事象: 出る回数 (one・opt・many)。 | "one" | J |
| output.events[] | `fields` | yes | array | items: out_field | 欄の一覧 (入力・出力・事象の欄)。 | [{"name": "items", "type": "list", "nullable": false}] | S03, S10, F41, N04 |

### `egress`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| egress | `key` | yes | ref | local_key | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | "mail" | J, S03, F50 |
| egress | `dest` | yes | string | - | 外へ出す宛先: 相関図の外の相手の id。 | "d.mail_gateway" | R3_dest_listed, F37 |
| egress | `data` | no | array | uniqueItems; items: string | 外への送り: この操作が、その相手に送る data の種類。世界の契約の `parties.allowed_data` は、その相手に送る操作の和と、丁度同じでなければならない。省くと「何も送らない」と読む。 | ["title"] | D1_pair |
| egress | `class` | yes | enum | "llm" / "mail" / "file_store" / "ws_push" / "http_out" / "ext_saas" / "aws_other" / "speech" / "push" | 外の相手の種類 (mail・llm・file_store など)。 | "mail" | J |
| egress | `via` | yes | enum | "outbox" / "net" | 外への送り: outbox (同じ transaction で積む) か net (直に)。 | "outbox" | F37 |
| egress | `expr` | yes | oneOf | - | 送りを積む式の名前 (outbox)。 | "queue_mail" | S06 |
| egress | `after_tx` | yes | integer\|null | minimum=0; maximum=99 | 外への送りを、どの transaction の後にするか (null = 指定なし)。 | minimum=0 | J |
| egress | `timeout_ms` | yes | integer | minimum=1 | 外への送り: 時間の上限 (ミリ秒)。 | 5000 | J |
| egress | `max_req_bytes` | yes | integer | minimum=0 | 外への送り: 要求の大きさの上限。 | 4096 | J |
| egress | `max_resp_bytes` | yes | integer | minimum=0 | 外への送り: 応答の大きさの上限。 | 0 | J |
| egress | `note` | no | string | - | 人の為の自由な文。検査しない。 | - | - |
| egress | `send` | yes | enum | "none" / "json" / "form" / "bytes" | 外への送り: 送る形 (none・json・form・bytes)。 | "json" | J |
| egress | `recv` | yes | enum | "none" / "whole" / "stream" | 外への送り: 返事の読み方 (none・whole・stream)。 | "none" | J |

### `enqueue`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| enqueue | `job` | yes | string | - | 積む仕事の id (依存関係図の task の id)。 | "job_00000000b1" | S23, R4_job_listed |
| enqueue | `expr` | yes | ref | expr_ref | 仕事を入れる式の名前。 | "enqueue_send" | S06 |
| enqueue | `max` | yes | integer | minimum=1 | 入力の数: 許す最大。 | 1 | J, N04 |

### `idempotency[na|none]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| idempotency[na\|none] | `mode` | yes | enum | "na" / "none" | 冪等の様式。operator の門の steps では expand か raw。 | "na" | S24 |

### `idempotency[natural]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| idempotency[natural] | `mode` | yes | const | "natural" | 冪等の様式。operator の門の steps では expand か raw。 | "natural" | S24 |
| idempotency[natural] | `repeat_branch` | yes | ref | local_key | 冪等: 同じ要求が繰り返された時の枝。 | "ok" | J |

### `idempotency[key]`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| idempotency[key] | `mode` | yes | const | "key" | 冪等の様式。operator の門の steps では expand か raw。 | "key" | S24 |
| idempotency[key] | `key` | yes | ref | input_ref | 契約の中の参照に使う名前。冪等では、鍵を運ぶ入力の参照。 | "header.idempotency-key" | J, S03, F50 |
| idempotency[key] | `ttl_s` | yes | integer | minimum=1 | 冪等の鍵: 鍵を覚えている秒。 | 86400 | J |
| idempotency[key] | `repeat_branch` | yes | ref | local_key | 冪等: 同じ要求が繰り返された時の枝。 | "ok" | J |
| idempotency[key] | `conflict_branch` | no | ref | local_key | 冪等 (key): 同じ鍵で違う要求が来た時の枝。 | "conflict" | J |

### `limits`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| limits | `time_ms` | yes | integer | minimum=1 | 1 要求の時間の上限 (ミリ秒)。 | 4000 | J |
| limits | `mem_kb` | yes | integer | minimum=1 | 口の memory の上限 (KiB)。 | 256 | J |
| limits | `req_bytes` | yes | integer | minimum=0 | 要求の大きさの上限 (byte)。 | 8192 | J |
| limits | `resp_bytes` | yes | integer | minimum=0 | 応答の大きさの上限 (byte)。 | 262144 | J |
| limits | `db_calls` | yes | integer | minimum=0 | 1 要求の DB 呼び出しの上限。 | 16 | F25, J |
| limits | `stream_ms` | no | integer | minimum=1 | stream の上限 (ミリ秒・省略できる)。 | minimum=1 | J |

### `filled`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| filled | `input` | yes | ref | filler | 入力の説明: dialect・body・fields。(出どころでは query.title のような参照。) | "machine" | S10, S25, F41 |
| filled | `gates` | yes | ref | filler | 門 (誰が呼べるか)。身元の門がちょうど 1 つ要る。 | "machine" | S04, S05, S12, F31-F33 |
| filled | `exprs` | yes | ref | filler | 操作が走らせてよい SQL の文 (式)。口は SQL を書かず、番号で呼ぶ。 | "machine" | S06-S18, S30, S32, F20-F26 |
| filled | `branches` | yes | ref | filler | 操作の終わりの全部 (門の断り・入力の誤り・成功など)。 | "machine" | S20, S29, S31, F11, F30, F31 |
| filled | `outputs` | yes | ref | filler | 応答の形の表 (名前 -> media・open・fields)。 | "machine" | S21, J |
| filled | `effects` | yes | ref | filler | (filled) 効果の部分 (式・外への送り・積む仕事) を埋めた者。 | "machine" | J |
| filled | `limits` | yes | ref | filler | 1 要求の資源の上限 (時間・memory・byte・DB 呼び出し)。 | "default" | J |

### `accept`

<!-- ref:contract_field -->
| 場所 | 欄 | 必須 | 型 | 値・範囲 | 意味 | 例 | 検査 |
|---|---|---|---|---|---|---|---|
| accept | `run` | yes | string | minLength=1 | 受け入れの記録: 受け入れた流しの id。 | minLength=1 | J |
| accept | `rev` | yes | integer | minimum=1 | 契約の版 (整数)。受け入れの記録はこれより新しくてはいけない。 | minimum=1 | S27 |
| accept | `body_sha256` | yes | string | - | 受け入れの記録: 受け入れた契約の本体の SHA-256。 | - | J |
| accept | `mouth_sha256` | yes | string | - | 受け入れの記録: 受け入れた binary の SHA-256。 | - | J |
| accept | `verdict` | yes | enum | "pass" / "fail" | 受け入れの記録: pass か fail。 | "pass" | J |
| accept | `built` | yes | integer | minimum=0 | 流れがこの枝を作ってあれば true。まだなら false (契約は述べておく)。 | minimum=0 | F05, J |
| accept | `known` | yes | integer | minimum=0 | 受け入れの記録: その時に分かっていた枝の数。 | minimum=0 | J |

## 共通の式と文言 (`c.<名>`)

契約は、共通の表 `bled/contract/common.json` を、`c.` を付けて指します (例 `c.ctx`・`c.audit_auth`・`c.t_validation`)。表は中立の既定で、自分の土台に合わせて書き換える物です。

<!-- ref:common_expr -->
| 式 | rw | 範囲 | 番号 |
|---|---|---|---|
| `c.ctx` | r | tenant_user | 10 |
| `c.audit_auth` | a | none | 11 |
| `c.audit_perm` | a | tenant_user | 12 |

<!-- ref:common_text -->
| 文言 | 意味 |
|---|---|
| `c.t_unauth` | 身元が無い |
| `c.t_role` | 役が足りない |
| `c.t_validation` | 入力が不正 |
| `c.t_internal` | 内部の誤り |
| `c.t_not_implemented` | 未実装 |

<!-- ref:common_audit -->
| 監査の種類 | 意味 |
|---|---|
| `c.unauth` | 身元が無い呼び手の時に書く |
| `c.permission_denied` | 門が断った時に書く |

## 式の番号

式には番号が付きます: `expr_base + slot - 1` (`slot` は `exprs` の順に 1 から)。`expr_base` が 10000 なら、slot 1 は 10000、slot 2 は 10001。口は式を番号でだけ呼びます。番号の表は `emit` が書く `<id>.exprno.json` で、`{"insert_note": 10000, "audit_note_create": 10001}` の形です。共通の式の番号は 100 より小さい番号です。`conform`・`chain build`・`dev up` がこの file を読むので、手で直しません。`expr_base` が `null` なら、`emit` が既定の付け方にします。

## 文 (sql) の書き方

`sql` は文字列の配列です。引数は 1 本の JSON の配列 `$1` として文に届きます (0 から・`args` の順): `$1->>1` は 2 番目の引数。tenant の範囲の式の文には `bled.tenant()` が要ります (S13・N08a)。呼び手の id は `bled.ticket_user()`。`reads` / `writes` の表は、文の表とちょうど同じでなければなりません (S16)。監査の式 (`rw: a`) は監査の表に書き、`category` と `action` を文に固定で書き、最初の 2 引数で受けます。

## 流れの検査が突き合わせる欄

`flow check` が流れと突き合わせるのは `exprs` (key・r/w/a・引数の数と出どころ・`cols` / `col_types`・`after`・`max_calls`・`audit_need`)・`gates`・`branches` (`must` / `may`)・`texts`・`input.fields`・`parts` です。流れの中の条件 (例: 削除の 404 の条件) は契約に在りません。反転しても `flow check` には見えず (既知の限界・`docs/quickstart.md`)、古い binary との `conform` でだけ見えます。

## schema には見えない配線

schema が見るのは形だけです。欄と欄の間の次の決まりで、初めて書く人が詰まりました。各行に、落ちる規則と、最初に出る所を書きます。(役の門: 番号は `reference_errors`・見本は `examples/tickets` で、読める生成の脚本 `examples/tickets/gen.py` から作られています。)

<!-- ref:wiring -->
| 話題 | 書く事 | 落ちる規則 | 最初に出る所 |
|---|---|---|---|
| 書く式の役 | `rw` が w の式は、どれも `roles` を持ちます: その式を呼んでよい役。役の門の `roles` の中から書きます (役の門が無い操作は、その application の役の全部)。省くと断ります (既定は在りません)。この一覧は、その式が従う役の門の `roles` と丁度同じでなければ断ります (`S36`)。役の門が無い操作では、操作の契約の全部が名指す役と丁度同じ (`D2_roles`・操作を跨いで確かめる)。式の文が名指す役 (`bled.has_role(array[...])`) も、契約の役の門の `roles` と丁度同じ (`S37`)。どれも、契約の検査・store を作る時・判を押す前の流し直しで確かめるので、1 か所だけ変えて他を据え置いた組には、判が押せません。出し手が、この一覧から、式を呼ぶ手前に確かめを出します (券にその役が無ければ 403。券の `roles` が list でなければ、どの役も無い)。流れが何を書いても同じです。読む式・監査の式は、`roles` を省けます。 | S35・S36・S37・D2_roles | contract check・whole-figure check |
| 業務の上限 (題の長さ・金額の上限) | 入力の欄の範囲に書きます: `min`・`max`・`min_len`・`max_len`・`enum`。断り (422) は、契約から口に入ります。流れは上限を調べません。入力を読んだ後、`check` の段の前に式を呼ぶ流れは、出せません。契約に、数だけを並べる欄は在りません。 | - | emit |
| 契約の中の文字列 | 文字列と鍵は、制御の字 (改行・tab・NUL) を含まず、前後に空白を持ちません。pattern は、文字列の全体に合う事。今の決まりです (SQL の行は、字下げできません)。 | J | contract check |
| 本文の欄の型 | `int` は整数だけ・`float` は整数か小数・`bool` は true と false。JSON の `true` は、数ではありません。 | 口が 422 を返す | 口を動かした時 |
| 役の門 | gate `{"key": "g2", "kind": "role", "roles": [..]}`・式 `authz_facts` (`rw` は r・列は `g2` 1 つ・文は `select bled.has_role(array['agent','admin'])::text as g2`)・門が守る式の全部で `after` = `[{"expr": "authz_facts", "rows": true}]`・`enforces` = `["g2"]`・文の最後に `and bled.gate_ok('g2')`・枝 `gate_g2` は `audit` が `c.permission_denied`・`must` が `["c.ctx", "authz_facts", "c.audit_perm"]`。流れの側は `reference_flow` (段 `authz` と `gate`)。 | S32, S17, F31, F32, F33, F34, F45 | contract check・flow check |
| 別の式の列から取る引数 | `{"expr": "get_loan", "col": "book_id"}`: 式 `get_loan` を、この式の `after` (か `after_any`) にも書く。 | S08 | contract check |
| 値の無い任意の入力 | `required: false` の入力が送られて来なければ、式には、JSON の null でなく、決まった文字列 (U+0001 に `N` が続く印 `\u0001N`) で渡ります (`bled run --calls` で見える)。文は、この文字列を「無い」と読むように書きます。自分で null を渡す時は `{"null": true}` (S34)。そういう文を、本物の DB に当てた確かめは、まだしていません。 | S34 | bled run --calls |
| 書く式の全部の行数 | 書く式が複数在る操作では、流れの監査の呼びが、最後だけでなく、書く式の全部の行数を (監査の dict の項として) 運びます: 規則 N02x。`flow check` と `conform` は通り、`chain build` で初めて出ます。 | N02x, N02a, N02b | chain build |
| 403 を返す枝 | 状態が 403 の時は、枠が `c.audit_perm` を書くので、403 で終わる枝は、`c.audit_perm` を `must` (か `may`) に挙げます。行に依る断り (例: 行の持ち主) は、流れの段にできず、条件を文の中に書きます (規則 N06c)。 | F34, N06c, N06a | flow check, chain build |
| 本文の欄の長さ | 本文の欄の `min_len` / `max_len`: 流れが、それを調べなければなりません (`check` の後に、境ごとに `if` を 1 つ・`reference_flow`)。`parts` に `lib.bi.len` を書きます。本文の欄の `min`・`max`・`enum`・`pattern` は、まだ作っていません: `emit` が `cannot emit` で止まります (終了 2)。 | N04・N04p | chain build |

## 式の名前を変える時: 一緒に直す所

式の key は、数か所で使われます。全部を一度に直してから、`contract check`・`flow check`・`emit` を流し直します。近い操作を写した時は、たいていこれが要ります。

<!-- ref:rename_table -->
| 所 | file | 直し忘れると落ちる規則 | 注 |
|---|---|---|---|
| `exprs[].key` | contract | S06, S29 | 新しい key |
| `exprs[].after[].expr`, `after_any[].expr`, `args[].src.expr` | contract | S06, S08 | 監査の式の `after` も (書く式を名指している) |
| `branches[].must`, `branches[].may` | contract | F34, F24 | 呼ぶ枝ごと |
| `egress[].expr`, `enqueues[].expr` | contract | S22, S23 | 式が外への呼びや仕事を積む時 |
| the expression key in `rows`, `write`, `audit`, `authz.expr`, `gate.via` | flow | F20, F26 | 同じ key |
| `<id>.exprno.json` | made by `emit` | - | 手で直さない。`emit` を流し直す |

## 数の確かめ方


