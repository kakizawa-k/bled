# コマンド一覧

[English](reference_cli.md) · [最初の実行](quickstart.ja.md) · [導入](install.ja.md) · [終了コードと規則](reference_errors.ja.md)

## 木の外から動かす

取得したディレクトリでは `python -m bled`、[インストール後](install.ja.md) は任意の場所で
`bled` を使えます。`python -m bled <command> --help` に実行例があります。
通常、成功は 0、検査の不一致は 1、引数や入力の誤りは 2 で終了します。
`run` は HTTP の拒否応答も実行できれば 0 です。表示されるステータスを確認してください。

## プロジェクトと要求

```sh
python -m bled new ../shop --run
python -m bled run ../shop --calls
python -m bled build ../shop --out ../shop-store
```

- `new` は新しい場所か空のディレクトリを使います。`build` の出力先は新しい場所を指定します。未署名の store を作り、[確認してから別に署名します](tutorial.ja.md)。
- `run PROJECT` は既定で中の `request.json` と `dev.db.json` を使います。正本から検査、組み立て、メモリ上の鍵で署名、検証を経て、束の経路表で操作を選びます。
- `run STORE --pub KEY --input REQUEST --db REPLIES` は承認済みの store を使います。信頼する公開鍵は store とは別に用意します。要求と模擬データは署名対象外です。`--db` 省略時は参照実行系の既定値を使います。
- `run FILE.mouth.blex --input REQUEST` は単体の口を調べる低水準の操作です。バイナリの形式を検査しますが、プロジェクト全体の承認は確認しません。`--lib` はこのときだけ指定できます。
- 要求はファイルか `{"method":"GET","path":"/items"}` のような JSON です。ファイルを使えばシェルの引用符の違いを避けられます。`--calls` は式の番号と引数の個数を表示し、`--fuel` は実行ステップを制限します。

## 見本

`python -m bled demo --example tickets --no-db --clean` はオフラインで動きます。
`--example` は `notes` (既定) と `tickets` から選びます。`--no-db` を外すと、
道具がある環境では一時的な PostgreSQL を手元で起動します。
`--pg-bin DIR` か `--pg-port N` を指定すると DB を使う検査が必須になります。
`--full` は notes の DB 検査を全件実行します。`--work DIR` は新しいディレクトリを作り、
`--clean` はその実行で作ったディレクトリを終了時に削除します。

## 環境変数

<!-- ref:env_var -->
| 変数 | 用途 |
|---|---|
| `BLED_LANG` | `ja` で日本語の説明と診断を表示。一部の道具は英語で出力します。 |
| `BLED_EXAMPLES` | `notes/` と `tickets/` のある信頼できる場所。同梱の見本より先に使います。 |
| `BLED_HOME` | 差分ビルドのキャッシュ用の鍵の保存先。通常は `~/.bled` です。`new --run` には不要です。 |
| `BLED_RUN_ROOT` | 実行系の置き場。`--out` を優先します。 |
| `BLED_TEMPLATES` | `measure init` のひな型を切り替えます。 |
| `BLED_WORK_FLAG` | 測定用のメモリ逼迫を示すファイル。 |
| `BLED_PSQL` | DB 側の検査に使う `psql` のパス。demo は自身で選択します。 |

<a id="ports"></a>

## port

`run` と `demo --no-db` はポートを開きません。`dev up` はループバックの別々のポートを使います。
既定は HTTP が 8720 (`--port` か `BLED_PORT`)、模擬 DB が 8723 (`--db-port` か `BLED_DB_PORT`) です。
`runtime start` は `--port` か `BLED_PORT` が必要です。許可範囲は既定で 8720〜8724 です。
`BLED_PORTS=8745-8749` のように指定すると範囲を変更できます (両端を含み 1024〜65535 のうち最大 100 個)。
使うポートもその範囲から選びます。`selftest` は先頭と 2 番目と 4 番目を使い、
`BLED_SELFTEST_PORT_BASE` で先頭を変更できます。PostgreSQL の見本は別のループバックを使います。
通常は DB に 5479〜5499、HTTP に 8730〜8739 を使います。

## 全部の命令

各行の前に `python -m bled` を付けます。`demo`、`guard`、`wasm`、`decompile`、`measure`
には専用の引数やサブコマンドがあります。それぞれの `--help` を参照してください。

<!-- ref:cli_cmd -->
| 命令 | 役割 |
|---|---|
| `selftest` | 同梱の見本と試験の値で、全部の検査を流す |
| `doctor` | この機械を確かめる: Python・OS・署名の library・実行系・PostgreSQL の client・port |
| `new` | 新しい project の雛形 (契約 1・流れ 1・全体の図 4・README) を、新しい dir に書く |
| `build` | プロジェクトを検査して未署名の store を組む |
| `contract check` | 契約 file の形と意味を調べる |
| `flow check` | 流れ file を、契約に当てて調べる |
| `conform` | 口の binary を、契約と流れに当てる |
| `emit` | 契約と流れから、口の binary を作る (最小の出し手) |
| `run` | プロジェクト、封をした store、または単体の口を手元で実行 |
| `dev up` | 契約と流れの dir を、検査・判・組み・起動まで (port は 8720〜8724 だけ) |
| `dev down` | `dev up` が起こした物を止める (pid の file と command line で。名前では止めない) |
| `figures emit` | プロジェクトの契約から図を更新する |
| `figures check` | 契約の集まりから全体の図を調べる |
| `chain build` | &lt;dir&gt; の口 (pair.contract.json など) を検査して store に書く |
| `seal keygen` | 判を押す鍵の組を作る (秘密は repository に置かない) |
| `seal sign` | store の検査を流し直して、全部通れば判を押す |
| `seal verify` | 判を、公開鍵で確かめる |
| `runtime build` | 判を確かめる実行 file を組む (判か束が違えば 31・33・34・35 で組まない) |
| `runtime start` | 組んだ実行系を起こす (ポートの既定範囲は 8720〜8724) |
| `runtime stop` | 起こした物を止める (pid の file と command line で。名前では止めない) |
| `lib build` | lib の binary と名前の表を組む |
| `measure` | 測りの道具: init / freeze / holdout / mutants / memwatch / selftest |
| `guard` | DB の側の守り (install / check / attack / gen-checks) |
| `demo` | 模擬データ (--no-db) か使い捨ての PostgreSQL で見本を試す |
| `ingest export` | 対応する観測範囲で他形式のコードを書き出す |
| `ingest read` | read source into a structured layer-one unit |
| `ingest verify` | compare a saved layer-one unit with its source |
| `ingest observe` | run one layer-two observation on JSON input |
| `wasm` | WebAssembly の入口: selftest / translate / verify / to-python / to-javascript |
| `decompile` | 流れ ⇄ 読める Python: to-python / to-flow / run |
| `scan` | 出してはいけない語の走査 |

### 引数

<!-- ref:cli_arg -->
| 命令 | 引数 | 必須 | 既定 | 説明 |
|---|---|---|---|---|
| `new` | `dir` | 必須 | – | – |
| `new` | `--run` | – | False | 最初の要求を手元で検査・署名し、実行する |
| `build` | `dir` | 必須 | – | – |
| `build` | `--out` | 必須 | – | store 用の新しいディレクトリ |
| `contract check` | `file` | 必須 | – | – |
| `flow check` | `contract` | 必須 | – | – |
| `flow check` | `file` | 必須 | – | – |
| `conform` | `contract` | 必須 | – | – |
| `conform` | `flow` | 必須 | – | – |
| `conform` | `mouth` | 必須 | – | – |
| `conform` | `--names` | 必須 | – | 共有の部品の名前の表 (JSON) |
| `conform` | `--exprno` | 必須 | – | 式の番号の表 (JSON) |
| `conform` | `--verbose` | – | False | 断りの、生の道も出す |
| `emit` | `contract` | – | – | – |
| `emit` | `flow` | – | – | – |
| `emit` | `--all` | – | – | DIR の &lt;id&gt;.contract.json のうち、隣に &lt;id&gt;.flow.json が在る物を全部出す |
| `emit` | `--out` | – | mouth_out | – |
| `run` | `target` | 必須 | – | プロジェクト、--pub 付きの store、または .mouth.blex |
| `run` | `--pub` | – | – | 封を確認するための信頼する公開鍵 |
| `run` | `--input` | – | – | 要求の JSON かファイル (プロジェクトの既定は request.json) |
| `run` | `--db` | – | – | 式の偽の返り (JSON の file): {式: {status, cols}} |
| `run` | `--lib` | – | – | 共有の部品の binary (既定: source から組む) |
| `run` | `--calls` | – | False | 呼ばれた式も出す |
| `run` | `--fuel` | – | 30000000 | – |
| `dev up` | `dir` | 必須 | – | &lt;id&gt;.contract.json と &lt;id&gt;.flow.json と figures/・dev.db.json の入った dir |
| `dev up` | `--out` | 必須 | – | 置き場の root |
| `dev up` | `--port` | – | 8720 | 実行系の port (127.0.0.1。既定 8720。環境変数 BLED_PORT) |
| `dev up` | `--db-port` | – | 8723 | 偽の DB の port (127.0.0.1。既定 8723。環境変数 BLED_DB_PORT) |
| `dev up` | `--db` | – | – | 式の偽の返り (JSON・key は契約の式の key)。既定: &lt;dir&gt;/dev.db.json |
| `dev up` | `--workers` | – | 1 | – |
| `dev down` | `--out` | 必須 | – | – |
| `figures emit` | `project` | 必須 | – | *.contract.json と figures/world.json のあるディレクトリ |
| `figures check` | `contracts` | 必須 | – | プロジェクトのディレクトリ、または --figures と契約ファイル |
| `figures check` | `--figures` | – | – | org.json・relation.json・correlation.json・dependency.json の入った dir |
| `chain build` | `dir` | 必須 | – | – |
| `chain build` | `--out` | – | store | – |
| `chain build` | `--figures` | – | – | 全体の図 4 つの入った dir (無ければ、結果に「図が無い」と出る) |
| `chain build` | `--lib` | – | – | 共有の部品の binary |
| `chain build` | `--since` | – | – | 前の束 (store の dir): 契約・流れ・口の binary・式の番号が変わった口だけを当て直す |
| `chain build` | `--timing` | – | False | 段ごと (契約・流れ・conform・...・全体の図) と口 1 つあたりの時間を出す |
| `chain build` | `--verbose` | – | False | 断りの、生の道も出す |
| `seal keygen` | `--out` | 必須 | – | – |
| `seal sign` | `store` | 必須 | – | – |
| `seal sign` | `--key` | 必須 | – | 秘密の種 (32 byte の file) |
| `seal sign` | `--version` | – | 1 | – |
| `seal sign` | `--floor` | – | 1 | – |
| `seal sign` | `--timing` | – | False | 流し直した検査・束・署名の時間を出す |
| `seal verify` | `store` | 必須 | – | – |
| `seal verify` | `--pub` | 必須 | – | 公開鍵 (32 byte の file) |
| `runtime build` | `store` | 必須 | – | 束の dir |
| `runtime build` | `--out` | 必須 | – | 置き場の root (bin と run が出来る) |
| `runtime build` | `--pub` | 必須 | – | 公開鍵の file |
| `runtime build` | `--floor` | – | 1 | 載せてよい一番古い版 |
| `runtime build` | `--tag` | – | run | – |
| `runtime build` | `--header-ticket` | – | – | 券を運ぶ要求の header の名前 (既定 x-bled-ticket) |
| `runtime build` | `--header-idem` | – | – | 冪等の鍵を運ぶ要求の header の名前 (既定 x-bled-idem。例: idempotency-key) |
| `runtime start` | `--out` | 必須 | – | – |
| `runtime start` | `--port` | – | – | port (127.0.0.1。環境変数 BLED_PORT が無ければ必須) |
| `runtime start` | `--workers` | – | 2 | – |
| `runtime start` | `--tag` | – | run | – |
| `runtime stop` | `--out` | 必須 | – | – |
| `runtime stop` | `--tag` | – | run | – |
| `lib build` | `--out` | 必須 | – | 出力の file (名前の表は &lt;file&gt;.names.json) |
| `ingest export` | `unit` | 必須 | – | – |
| `ingest export` | `--to` | 必須 | – | – |
| `ingest export` | `-o, --output` | 必須 | – | – |
| `ingest read` | `language` | 必須 | – | – |
| `ingest read` | `source` | 必須 | – | – |
| `ingest read` | `-o, --output` | 必須 | – | – |
| `ingest verify` | `language` | 必須 | – | – |
| `ingest verify` | `source` | 必須 | – | – |
| `ingest verify` | `unit` | 必須 | – | – |
| `ingest observe` | `language` | 必須 | – | – |
| `ingest observe` | `source` | 必須 | – | – |
| `ingest observe` | `input` | 必須 | – | 1回分の観測入力を書いたJSONファイル |
| `scan` | `dir` | 必須 | – | – |
| `scan` | `--words` | – | – | 語の表 (JSON)。words と regex の 2 つの list を持つ |
