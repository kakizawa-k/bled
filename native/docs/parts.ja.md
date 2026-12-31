# 契約と処理を別々のBledファイルで編集する

[English](parts.md) · [操作の追加](editing.ja.md) · [検査と実行](operations.ja.md) · [目次](../README.ja.md)

サービス全体は `service 1;`、操作を1つ取り出すと `unit 1;` で始まります。処理だけを読みたい場合は `flow 1 {` で始まる短いファイルに分けられます。サービスと同じBledの構文を使い、処理に必要な情報をファイルに残します。Pythonは不要です。

## 配布キットの公開例で試す

`bledc` に実行ファイルへのパスを指定してください。Windowsでは `.\bin\bledc.exe`、Linuxでは `./bin/bledc` です。作成先はすべて未使用の名前を選びます。

~~~text
bledc operation extract examples/notes.bled op_0000000a01 --out list.bled
bledc source split list.bled --out parts
bledc source join parts --compare list.bled
bledc contract check parts/contract.bled
bledc flow check parts/contract.bled parts/flow.bled
bledc decompile run parts/flow.bled --contract parts/contract.bled
~~~

| ファイル | 中身 | 確認する場所 |
|---|---|---|
| `contract.bled` | HTTPの入口、入力、式、分岐、監査、出力 | `contract 1` の表でルートや返す項目を確認 |
| `flow.bled` | 主な処理と手続き、契約の識別子と版 | `flow 1` の `main` を編集 |
| `numbers.bled` | 契約の式の名前と番号 | `numbers 1` のすべての番号が契約からの再計算と一致すること |

`source split` と `source join` は処理を実際に再コンパイルします。通常の契約・フロー・継承検査、経路の比較とバイナリの読み直しを行います。`source split` は書いたファイルを再読込して、元の操作との型とBLEXの一致も調べます。`--compare` は新しい出力を作らずに照合する指定です。分割物の照合はコメントや空白を含めたバイト比較です。結合時は再生成した単体と出力先を比較します。

## 戻す件数を2件から1件に変える

次の内容で `two.json` を作り、`parts` の外に置きます。これは模擬DB用の入力データです。

~~~json
{"list_notes":{"status":0,"cols":["","[{\"id\":\"1\",\"title\":\"a\"},{\"id\":\"2\",\"title\":\"b\"}]"]}}
~~~

~~~text
bledc decompile run parts/flow.bled --contract parts/contract.bled --db two.json
~~~

`parts/flow.bled` の末尾近くで `end "ok", dict([[c("items"), $rows]]);` の1行を次のように書き換えます。

~~~text
end "ok", dict([[c("items"), sl($rows, c(0), c(1))]]);
~~~

~~~text
bledc decompile run parts/flow.bled --contract parts/contract.bled --db two.json
bledc source join parts --out shorter.bled
bledc operation replace examples/notes.bled shorter.bled --out updated.bled
bledc check updated.bled
~~~

変更前は項目が2件、変更後は1件になります。元の `list.bled` との比較は変更後に失敗するのが正しい動作です。`operation replace` はプロジェクト全体も再検査します。模擬実行は実DBに接続せず、署名も付与しません。

処理だけを取り出すときは `view extract examples/notes.bled op_0000000a01 --out list-flow.bled`、戻すときは `view apply examples/notes.bled op_0000000a01 list-flow.bled --out revised.bled` も使えます。`view run` と `view replay` は同じBled形式の処理を読みます。

## 従来のファイルから移す

~~~text
bledc source contract old.contract.json --out contract.bled
bledc source numbers old.exprno.json --out numbers.bled
bledc decompile to-bled old.flow.json --out flow.bled
bledc source flow flow.bled --out recovered.flow.json
bledc operation prepare contract.bled flow.bled --exprno numbers.bled --out rebuilt.bled
~~~

`source contract`、`source flow`、`source numbers` は入力と出力の拡張子によってJSONとBledを読み書きします。単独の変換は書式・型・読み直しの検査だけです。`decompile to-flow flow.bled --out recovered.json` では元ファイルの指定は不要です。従来の編集用テキストの読込には引き続き `--like` を使います。

- `source join` では3つのファイルだけが入ったフォルダーを使います。サイズは各16 MiB以下、合計32 MiB以下です。出力中の入出力エラーで作成途中のフォルダーが残る場合があります。
- `decompile run` は標準名の `contract.bled` の隣に `numbers.bled` があれば照合します。別の名前を付けた場合は `--exprno` で指定します。併用時に番号が異なると拒否します。
- `emit` と `conform` は契約と処理のBledファイルを受け取ります。`conform` の `--exprno` にもBledファイルを使えます。共有手続きの名前表は引き続きJSONです。
- `bledc measure parts examples/notes.bled examples/tickets.bled --out result.json` で公開例20操作、60ファイル分の読込と再生成を調べます。`typed_equal` は値と型、`paths_equal` は経路の比較結果、`binary_equal` はBLEX、`view_equal` は従来の編集用表記を経た一致を示します。独立した第三者による確認や運用許可は含みません。
