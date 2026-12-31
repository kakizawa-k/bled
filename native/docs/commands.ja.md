# 旧コマンドからの移行

[English](commands.md) · [移行診断と図の照合](migration-review.ja.md) · [模擬実行と編集](compatibility.ja.md)

Bled の元版 `08be9c29` の `docs/reference_cli.ja.md` にある命令31項目と引数の表77行を照合した結果です。表に載っていない専用サブコマンドや環境変数は引数の数に含めていません。`-o, --output` は1行です。旧版の `python -m bled` を専用版の `bledc-one`、`bledc-direct` または `bledc` に置き換えて読みます。

「同じ指定」は引数の形が使えることを表します。メッセージ、終了値、全入力の互換性までは保証しません。「条件あり」は追加指定や動作範囲の変更があります。「関連のみ」は元の命令名では実行できず、目的に近い別の検査がある場合です。データの承認や署名を行う命令はありません。

| 移行状況 | 命令 | 引数 |
|---|---:|---:|
| 同じ指定 | 8 | 33 |
| 条件あり | 15 | 14 |
| 関連のみ | 6 | 0 |
| 未移植 | 2 | 30 |

## 命令別の対応

| 元の命令 | 移行状況 | 専用版の使い方と制約 | 実装の参照先 |
|---|---|---|---|
| `selftest` | 条件あり | 組込みの契約、BLEX、ライブラリ、HTTP模擬処理を確認します。旧版の起動試験は含みません。 | [driver.bled](../src/driver.bled) |
| `doctor` | 条件あり | 組込み資源と模擬実行を確認。標準版では `--root` で配布用ソースと中間コードを照合できます。PostgreSQL、鍵、ポートの検査は含みません。 | [doctor.bled](../src/doctor.bled) |
| `new` | 条件あり | 新規または空の場所に作成。`--run` は未署名の模擬実行です。単体ファイルには `.bled` を使用。 | [new.bled](../src/new.bled) |
| `build` | 条件あり | 11ファイルの未署名の比較資料を出力します。承認のための `STORE.json` は作りません。 | [store.bled](../src/store.bled) |
| `contract check` | 同じ指定 | 形式と意味を検査します。`--against` で有効な旧契約と比較できます。 | [operations.bled](../src/operations.bled) |
| `flow check` | 同じ指定 | 契約と流れを一緒に検査します。 | [operations.bled](../src/operations.bled) |
| `conform` | 条件あり | 経路と再生成の全バイトを検査。`--verbose` は通った場合に経路の集計と命令情報を追加します。 | [operations.bled](../src/operations.bled) |
| `emit` | 条件あり | 1組またはディレクトリ全体から生成。対の欠落は拒否します。出力先は新規で、既定は `mouth_out`。 | [operations.bled](../src/operations.bled) |
| `run` | 条件あり | プロジェクトは模擬実行。口の比較には `--project` も必要です。`--lib` は共有バイナリの照合専用。燃料は1から30,000,000、停止時は3。署名済みストアの実行は未移植。 | [run_checked.bled](../src/run_checked.bled) |
| `dev up` | 関連のみ | `dev trial` と `http replay` でオフラインの応答を検査。待受けとDB接続は行いません。 | [dev_trial.bled](../src/dev_trial.bled) |
| `dev down` | 未移植 | 停止するプロセスは起動しません。 | — |
| `figures emit` | 条件あり | 既存の図を保存するため、`--out 新規フォルダー` を追加します。 | [figures.bled](../src/figures.bled) |
| `figures check` | 同じ指定 | ディレクトリ、または `--figures` と契約ファイルの一覧を指定。`world.json` と図4点を照合。 | [figures.bled](../src/figures.bled) |
| `chain build` | 条件あり | `--emitted` で別の出力先を指定できます。図は全点必須。`--since` で変更を集計し、全件を再検査します。`--verbose` は通った操作の経路数と指紋を追加。 | [operations.bled](../src/operations.bled) |
| `seal keygen` | 未移植 | 秘密鍵の生成は未移植です。 | — |
| `seal sign` | 関連のみ | `seal payload` は署名前に比較するデータを出します。署名は行いません。 | [public_payload.bled](../src/public_payload.bled) |
| `seal verify` | 関連のみ | `seal review` は外部の公開鍵・記録・指定されたソースを照合します。ストアの承認処理は含みません。 | [public_review.bled](../src/public_review.bled) |
| `runtime build` | 関連のみ | `runtime check` は命令表と再構築したデータを照合します。サーバー用の実行ファイルは生成しません。 | [runtime_isa.bled](../src/runtime_isa.bled) |
| `runtime start` | 関連のみ | `runtime plan` で起動時の設定を検査。プロセスは起動しません。 | [supervisor_plan.bled](../src/supervisor_plan.bled) |
| `runtime stop` | 関連のみ | `runtime events` と `runtime log` は終了記録を確認するためのものです。実際の停止は行いません。 | [supervisor_plan.bled](../src/supervisor_plan.bled) |
| `lib build` | 同じ指定 | `--out FILE` と `FILE.names.json` の対を新規に出力します。 | [library.bled](../src/library.bled) |
| `measure` | 条件あり | `init`、`freeze`、`mutants`、`selftest` などはBled用のデータに対応します。`split` と `memory` は振り分けと単一の観測に限定されます。 | [measure.bled](../src/measure.bled) |
| `guard` | 条件あり | `gen-checks`、計画と比較はオフラインです。実DBへの設定、運用や攻撃用の処理は含みません。 | [guard.bled](../src/guard.bled) |
| `demo` | 条件あり | `--no-db` と `--example notes` または `--example tickets` を使用します。 | [doctor.bled](../src/doctor.bled) |
| `ingest export` | 同じ指定 | 保存した単位の構文と型を再検査した後、対応する出力だけを新規保存します。 | [ingest_unit.bled](../src/ingest_unit.bled) |
| `ingest read` | 同じ指定 | `-o` と `--output` を選べます。省略時は標準出力に書きます。 | [fragments.bled](../src/fragments.bled) |
| `ingest verify` | 同じ指定 | 元のソースを解析して保存単位と照合。一致は0、相違は1。 | [fragments.bled](../src/fragments.bled) |
| `ingest observe` | 同じ指定 | 指定された1入力の結果を JSON で表示。対象は定義された観測範囲です。 | [ingest_unit.bled](../src/ingest_unit.bled) |
| `wasm` | 条件あり | `translate`、`verify`、`to-python`、`to-javascript`、`selftest` 等は整数演算など対応範囲に限ります。 | [wasm.bled](../src/wasm.bled) |
| `decompile` | 条件あり | `to-python`、`to-flow`、`run` は編集用のテキストをデータとして解析。`run` は検査したBLEXを実行します。 | [decompile.bled](../src/decompile.bled) |
| `scan` | 条件あり | 既定語と指定語を検索。正規表現はBledで対応する範囲に限ります。 | [scan.bled](../src/scan.bled) |

## 引数別の対応

| 元の命令 | 同じ指定 | 条件あり | 未移植 |
|---|---|---|---|
| `new` | `dir` | `--run` | — |
| `build` | `dir` | `--out` | — |
| `contract check` | `file` | — | — |
| `flow check` | `contract` · `file` | — | — |
| `conform` | `contract` · `flow` · `mouth` · `--names` · `--exprno` | `--verbose` | — |
| `emit` | `contract` · `flow` | `--all` · `--out` | — |
| `run` | `--input` · `--db` · `--calls` | `target` · `--lib` · `--fuel` | `--pub` |
| `dev up` | — | — | `dir` · `--out` · `--port` · `--db-port` · `--db` · `--workers` |
| `dev down` | — | — | `--out` |
| `figures emit` | — | `project` | — |
| `figures check` | `contracts` · `--figures` | — | — |
| `chain build` | `dir` · `--lib` | `--out` · `--figures` · `--since` · `--verbose` | `--timing` |
| `seal keygen` | — | — | `--out` |
| `seal sign` | — | — | `store` · `--key` · `--version` · `--floor` · `--timing` |
| `seal verify` | — | — | `store` · `--pub` |
| `runtime build` | — | — | `store` · `--out` · `--pub` · `--floor` · `--tag` · `--header-ticket` · `--header-idem` |
| `runtime start` | — | — | `--out` · `--port` · `--workers` · `--tag` |
| `runtime stop` | — | — | `--out` · `--tag` |
| `lib build` | `--out` | — | — |
| `ingest export` | `unit` · `--to` · `-o, --output` | — | — |
| `ingest read` | `language` · `source` · `-o, --output` | — | — |
| `ingest verify` | `language` · `source` · `unit` | — | — |
| `ingest observe` | `language` · `source` · `input` | — | — |
| `scan` | `dir` | `--words` | — |

`chain build --timing` は未移植です。`--since` の比較では以前の判定を採用せず、全件を検査するため、再検査の省略数は常に0です。署名済みストアを扱う既存環境では従来の検証手順を維持してください。

## 実行前に旧版の指定を調べる

~~~text
bledc help previous --lang ja
bledc help previous contract check --lang ja
bledc help previous --lang ja --json
~~~

旧版の説明、引数の例、終了値と専用版でできることを表示します。例は旧版の参考資料です。旧コマンドやサービスは実行しません。`contract check --help` のように旧版の2語の命令に `--help` を付けても参照できます。未移植は `native_help` が `null` です。関連する処理がある場合のリンクは、専用版の上位命令の案内を開きます。署名や起動などを代行する機能はありません。
