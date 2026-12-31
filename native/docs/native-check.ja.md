# 自分で作ったBled実行ファイルの中身を確認する

[English](native-check.md) · [専用コンパイラーでのビルド](system.ja.md) · [目次](../README.ja.md)

`inspect native` は `compile win64` または `compile linux64` の出力を読み、どのライブラリが必要で、実行用のコードがどこにあるかを表示します。対象のファイルを起動せずに調べられます。両方の形式をどちらのOSでも読めます。コンパイラーは `Bled-native` または `Bled-native-linux` のものを使います。次の手順は片方を選び、新しい名前を使ってください。

~~~powershell
.\bin\bledc.exe inspect native .\bin\bledc.exe
.\bin\bledc.exe new fee.bled --tool
.\bin\bledc.exe compile win64 tool fee.bled --out windows-fee
.\bin\bledc.exe compile linux64 tool fee.bled --out linux-fee
.\bin\bledc.exe inspect native windows-fee\bled-app.exe --out windows.json
.\bin\bledc.exe inspect native linux-fee\bled-app --out linux.json
.\bin\bledc.exe inspect native windows-fee\bled-app.exe --compare windows.json
.\bin\bledc.exe compile win64 tool fee.bled --compare windows-fee
~~~

~~~sh
./bin/bledc inspect native ./bin/bledc
./bin/bledc new fee.bled --tool
./bin/bledc compile win64 tool fee.bled --out windows-fee
./bin/bledc compile linux64 tool fee.bled --out linux-fee
./bin/bledc inspect native windows-fee/bled-app.exe --out windows.json
./bin/bledc inspect native linux-fee/bled-app --out linux.json
./bin/bledc inspect native linux-fee/bled-app --compare linux.json
./bin/bledc compile linux64 tool fee.bled --compare linux-fee
~~~

## 出力の読み方

`--out` で新しいJSONに保存します。`--compare` は読み直した全バイトから求めるSHA-256を含む同じ報告を作り直し、指定ファイルとバイト単位で比べます。出力先を指定しないと標準出力にだけ表示します。形式が違う場合、既存の出力先、読み取りの失敗、不一致は終了値2です。

| 項目 | 意味 |
|---|---|
| `target`、`container`、`entry` | 対象OS、形式、実行開始位置の相対アドレス |
| `sections` | 名前、ファイルの先頭からの位置、相対アドレス、データ量、格納量、書き込み・実行の指定。`file` はファイルだけに含まれるデータ |
| `libraries`、`imports`、`interpreter` | 動的に使うライブラリと関数名、Linuxのローダー |
| `text`、`unwind_records` | 命令部分のバイト数、Windowsの例外処理用の表の件数 |
| `sha256` | 先頭から末尾までを含むファイルの指紋 |

## 対象範囲

- x86-64向けのBled専用版だけを扱います。Windows側はPE32+の4つの領域、標準ツールの1ライブラリ23関数または従来の2ライブラリ25関数、Linux側はELF64の11個の名前付き領域、8つのプログラムヘッダー、1ライブラリと19関数です。内容と順序、サイズ、位置関係、整列、取り込み表とゼロ詰めの領域を調べます。ファイルの上限は32 MiBです。
- 命令や定数を1バイト変更してもヘッダーの形式は保たれる場合があります。手元にある正しい記録との比較には `--compare` を使います。ソースとの対応を調べるには最後の `compile ... --compare` で作り直し、実行ファイルと同梱ファイルの両方を照合してください。
- この検査は実行、ソースからの再生成、発行者の検証、署名や承認を行いません。BLEXファイルの検査は従来通り `inspect FILE.blex` です。

## 出典

[Bloodの3関数](../src/native_fields.bled)を変更して使っています。ワード呼び出しで使うREXバイト、COFFの機械種の判定、整列に使う2のべきの判定です。[変更記録](../NOTICE)・[MIT全文](../licenses/Blood-MIT.txt)。

## オブジェクトと実行ファイルの照合

キットのルートで `bin/bled-dev run dev link-check win64 notes --faults --out notes.json` を実行します。Linux用は `linux64` を指定します。どちらのOSからでも、調べるファイルを実行せずに両方を確認できます。対象は `language`、`decimal`、`files`、`digits`、`notes`、`tickets`、`compiler` です。`--root` にはキットまたはソースのルートを指定します。

`--image FILE` では再生成した内容と指定ファイルを照合し、`--object FILE` では対応するCOFFまたはELFオブジェクトの全バイトも比較します。省略した場合は手元のソースからメモリー上で生成したものを使います。`--compare notes.json` で結果を再照合できます。オブジェクトの公開呼出し、実行ファイルに組み込んだ値の処理、分岐、失敗時の復帰位置、関数範囲、Windowsの例外巻き戻し表を確認します。`--faults` は見本だけに使用し、1回に1か所を変えた入力を検査します。同じ実装の中間命令と生成器を使う自己試験です。配布元や第三者による検証を保証しません。
