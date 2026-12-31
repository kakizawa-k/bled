# Bledのソースで文字の位置を調べる

[English](text-locations.md) · [入力ファイルの扱い](input-units.ja.md) · [目次](../README.ja.md)

`text locate` で、コンパイラーが示すバイト位置、行と列、エディターで使われるUTF-16の位置を比較できます。`text review` は目で判別しにくい文字の位置を一覧にします。どちらも入力を変更しません。実行ファイルはWindowsなら `.\bin\bledc.exe`、Linuxなら `./bin/bledc` です。

## 位置の数え方

例えばBOMなしのUTF-8ファイル `sample.bled` の先頭が `a猫😀z` の場合、次の3通りで同じ絵文字を指します。この例は文字位置を調べるためのデータなので、実行できるプログラムである必要はありません。

~~~text
bledc text locate sample.bled --byte 4
bledc text locate sample.bled --line 1 --column 3
bledc text locate sample.bled --row 0 --utf16 2
bledc text review sample.bled --out markers.json
bledc text review sample.bled --strict --compare markers.json
~~~

| 文字 | `--byte` | `--line` | `--column` | `--row` | `--utf16` |
|---|---:|---:|---:|---:|---:|
| a | 0 | 1 | 1 | 0 | 0 |
| 猫 | 1 | 1 | 2 | 0 | 1 |
| 😀 | 4 | 1 | 3 | 0 | 2 |
| z | 8 | 1 | 4 | 0 | 4 |

- `byte` はファイル先頭からの0始まりのバイト位置です。先頭にUTF-8のBOMがあるときは、その後の位置3が最初の行の先頭です。BOMに位置を指定することはできません。
- `line` と `column` は1始まりです。タブ、結合文字を含めUnicodeのスカラー値を1つずつ数えます。見える文字の幅とは異なります。
- `row` と `utf16` は0始まりで、行内はUTF-16の符号単位を数えます。補助文字は2単位です。上の例で `--row 0 --utf16 3` は絵文字の途中なのでエラーになります。
- LF、CRLF、CRが改行です。改行の先頭はその行の末尾を表し、CRLFの2バイト目は指定できません。ファイルの終端も指定できます。末尾に改行があれば次の行の先頭です。
- UTF-8が不正な場合はどの位置を指定しても拒否します。上限は1ファイル1 MiBです。範囲外、途中のバイト、不正な指定、比較の不一致は終了値2です。

## 見えにくい文字

行末やタブ、通常の空白、先頭のBOMを除き、Bloodから移した4つの判定で制御文字、方向を指定する文字、特殊な空白などを拾います。[判定コード](../src/text_classes.bled)の範囲に限ります。絵文字の結合に使う文字など、正しい用途を持つものも報告します。

`findings` は該当件数の合計、`examples` は先頭から最大256件。`--strict` は1件でも見つかると終了値3を返します。通常のモードでは検査が正常に終わると0です。どちらも `--out` で新規のJSONを保存でき、`--compare` で過去の結果と照合できます。内容を自動的に取り除いたり、プログラムの承認をしたりする機能はありません。

ツール言語の `//` コメントも、上記の3種の改行で終了します。文字列リテラルに直接改行を入れるとエラーになる動作は従来どおりです。

参照資料　[RFC 3629](https://www.rfc-editor.org/rfc/rfc3629.html#section-3) · [Unicode FAQ](https://www.unicode.org/faq/utf_bom.html) · [Language Server Protocol 3.17, Position](https://github.com/microsoft/language-server-protocol/blob/gh-pages/_specifications/lsp/3.17/types/position.md)
