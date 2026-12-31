# 保存した構文データから再び書き出す

[English](input-units.md)

標準版を展開したフォルダーで試せます。入力の JavaScript は金額100以上を判定する短い例です。結果を書き込むファイルには新しい名前を使ってください。

~~~powershell
$c = ".\bin\bledc.exe"
& $c ingest read javascript tests\fee.js.txt --output fee.json
& $c ingest check fee.json
& $c ingest verify javascript tests\fee.js.txt fee.json
& $c ingest export fee.json --to sql -o fee.sql.txt
& $c translate javascript tests\fee.js.txt --to sql --out from-source.sql.txt
(Get-FileHash fee.sql.txt).Hash -eq (Get-FileHash from-source.sql.txt).Hash
if (Test-Path -LiteralPath fee-input.json) { throw "fee-input.json は既にあります" }
Set-Content -LiteralPath fee-input.json -Value '100' -Encoding ascii
& $c ingest observe javascript tests\fee.js.txt fee-input.json
~~~

2つの出力の比較結果は `True`、最後の1件の観測結果は `true` です。`-o`、`--output`、`--out` のうち一つを指定します。観測では入力の JavaScript を実行せず、Bled が読める形で金額の条件を評価します。ソースと1件の観測入力の上限はそれぞれ256 KiB です。

| コマンド | 確認する内容 |
|---|---|
| `ingest read` | ソースから `bled.source/1` を作成 |
| `ingest verify` | 実際のソースを読み直し、保存した木とスカラーの型まで比較。違う場合は `NG` と終了値1 |
| `ingest check` | 保存した木から同等の表記を組み立て、Bled が読み直した木と比較。元のファイルとの一致は確認しない |
| `ingest export` | 木を再構成して照合し、対応する意味と出力先を特定してからテキストを生成 |
| `ingest observe` | 1件の入力 JSON から観測結果だけを出力。複数件は `observe` を使用 |

`check` と `export` の入力は最大8 MiB です。この版の `bled-fragment` はトークンと必要な改行、`bled-pattern` は登録したひな形と変数の値、`bled-flow` は編集用の処理手順、`xml` は対象とする XSLT とラダー図の名前空間から表記を組み立てます。復元で空白とコメントの位置は変わります。構文木だけから元ファイルの由来は証明できません。ソースがあれば `verify` を先に実行してください。

他のパーサーの木や復元できない形は拒否する場合があります。この版の `ingest read` でソースを改めて読めます。対応する処理と対象言語の組み合わせには制限があります。全言語間の任意のプログラムの移植はできません。生成したプログラムは実行前に読んでください。

`translate --batch REQUESTS.json --out RESULTS.json` には従来の `language` と `source` の組または `unit` を指定します。`unit` には保存した JSON オブジェクト本体を入れます。`targets` を併記する場合は出力先の名前の配列です。一括入力は最大2 MiB、1～256件です。構文データに埋め込んだ式名や引数を無条件に信用せず再照合します。
