# 長い行を分けても処理が同じか確かめる

[English](wrap.md) · [契約と処理の編集](parts.ja.md) · [目次](../README.ja.md)

`source wrap` は長い行をカンマの直後で分けます。入力と整形結果をメモリー内で読み、生成するコードや構造が一致してから保存します。入力のプログラムは実行しません。元のファイルをそのまま残せます。

## 配布キットで試す

Windows では `bledc` を `.\bin\bledc.exe`、Linux では `./bin/bledc` に置き換えます。`--out` には新しいファイル名を指定します。既存ファイルとバイト単位で照合するには `--compare` を使います。

~~~text
bledc new fee.bled --tool
bledc source wrap tool fee.bled --columns 50 --out narrow.bled
bledc source wrap tool narrow.bled --columns 50 --compare narrow.bled
bledc operation extract examples/notes.bled op_0000000a01 --out list.bled
bledc source wrap unit list.bled --columns 48 --out readable.bled
bledc source wrap service examples/notes.bled --columns 80 --out notes-new.bled
bledc source split list.bled --out parts
bledc source wrap flow parts/flow.bled --columns 40 --out short-flow.bled
bledc operation prepare parts/contract.bled short-flow.bled --exprno parts/numbers.bled --compare list.bled
~~~

| 入力の指定 | 照合する内容 |
| --- | --- |
| `tool` | `fn main(args)` を持ち、単独で構築できるツールの BTO1 全体 |
| `unit` | 操作の入力データと BLEX 3 全体 |
| `service` | サービスの入力データと一括出力全体 |
| `contract`、`flow`、`numbers` | 同じ種類のデータに戻せるか。単独ではコンパイルできないため `compiled` は偽。3点を揃えて `operation prepare` で照合可能 |

結果には追加した改行数 `added_breaks`、幅を超えたままの行数 `remaining_long_lines`、入力と出力の SHA-256、再度整形して変わらないか `stable` を含みます。元と同じなら `unchanged` が真です。検査の合格は承認や動作保証を意味しません。

## 幅と改行

幅の目安は既定で88文字、指定範囲は32から320です。Unicodeスカラー値を数えるため、画面上の桁数と異なることがあります。UTF-8の入出力は各8 MiBまでです。文字列と行コメントの中には改行を入れません。深く字下げした行、長い文字列などは幅を超えて残ります。元の改行（LF、CRLF、CR）を使い、最終行に改行がないときもそのままにします。折り返す際、カンマ直後の空白を改行と字下げに置き換えます。

`view export` の読み物用のテキストでは、100文字を超える行の括弧内に限って折り返します。`view import` は対応する構文だけを読みます。例として `while` を4行目に加えると、行番号と `While` を示して拒否します。Pythonの実行環境は使いません。
