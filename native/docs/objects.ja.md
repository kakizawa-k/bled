# Bled で x64 の計算プログラムを作る

[English](objects.md) · [入力言語](library.ja.md) · [コマンド一覧](../README.ja.md)

## 1. 実行ファイルを直接作る

Windows x64 の配布フォルダーで実行します。`program` は [invoice.blib](../tests/invoice.blib) 内の関数から実行ファイルを作ります。生成にも実行にも Python、C/C++ コンパイラー、外部アセンブラー、リンカーは不要です。Bled コンパイラー本体をソースから初めて構築する場合は CMake と C++20 が必要です。

```powershell
.\bin\bledc.exe program win64 tests\invoice.blib invoice --out bill
.\bin\bledc.exe program win64 tests\invoice.blib invoice --compare bill
.\bill\program.exe 120 3 10
```

```json
{"values":[360,36,396],"stop":0,"fuel_used":40}
```

引数は単価、数量、パーセント単位の税率。小計・整数除算した税・合計を返します。各演算結果は下位32ビットだけ残り、桁あふれが起こります。金額を扱う実務にこの例を使わないでください。

自分のファイルは UTF-8 で `square.blib` のように保存します。

```text
library 23
export square 1 1
fn square(n) -> 1
    return n * n;
end
```

```powershell
.\bin\bledc.exe program win64 square.blib square --out square
.\square\program.exe 12
.\bin\bledc.exe lib run square.blib square 12
```

生成物を別の場所に持ち出す場合はライセンスと変更表示も一緒に扱ってください。実行時に指定できる引数は関数の入力数と同じ個数の十進整数です。各数は0から4,294,967,295まで。空白やタブで区切ります。符号、小数点、指数、Unicode数字は受け付けません。

| 終了コード | 意味 |
|---|---|
| 0 | 正常。`values` に0〜8個の結果 |
| 2 | 引数の数か表記が不正。`error` を表示 |
| 3 | 計算が停止。命令数の上限なら `stop` が101、除数0なら106。結果は空 |
| 4 | 標準出力への書込みに失敗 |

`--fuel N` は生成時の命令数の上限です。0から30,000,000までで、既定値は1,000,000です。呼出しと戻りのためのBLEX命令も消費量に含み、`lib run` と対応します。

## 2. 既存のアプリから呼ぶ

`object` は計算部分を、Windows x64 用の再配置可能な COFF オブジェクトとして出力します。C の呼出し例を別にビルドする場合だけ、CMake と C の開発環境が必要です。以下は Visual Studio の例です。

```powershell
.\bin\bledc.exe object win64 tests\invoice.blib invoice --out calc
.\bin\bledc.exe object win64 tests\invoice.blib invoice --compare calc
cmake -S tests\object-demo -B link -A x64 "-DINVOICE=$((Resolve-Path .\calc).Path)"
cmake --build link --config Release
.\link\Release\invoice.exe 120 3 10
```

`bled.h` には関数と必要な領域の長さを定義します。`module.obj` は1個の外部定義と実行用の読取専用セクションを持ち、外部参照はありません。[呼出し側の例](../tests/object-demo/main.c)で使い方を確認できます。

```c
uint32_t frame[bled_words_xinvoice] = {1000, 0, 120, 3, 10};
uint32_t stop = bled_u32_xinvoice(frame, bled_words_xinvoice);
```

| 位置（32ビット語） | 内容 |
|---|---|
| 0、1 | 上限と実際に消費した命令数 |
| 2〜9 | 入力。必要な数だけ先頭から設定 |
| 10〜17 | 成功時のみ有効な出力 |
| 18以降 | 関数が使う作業領域。再利用時に以前の値に依存しない |

第2引数には32ビット語の個数を渡します。呼出し側で実際にその分の読み書き可能な連続領域を確保し、他の呼出しと共有しないでください。算術関数の戻り値は0、101、106のいずれかです。ヌルポインター、申告された長さが不足する場合、上限が範囲外の場合は120を返します。有効なポインターか、申告どおりの領域があるかまでは判定できません。

## Linux x86-64 向けに出力する

Windows で起動した Bled から Linux 用の実行形式を作れます。

```powershell
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --out bill-linux
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --compare bill-linux
.\bin\bledc.exe object linux64 tests\invoice.blib invoice --out obj-linux
```

`bill-linux` の中身を Linux x86-64 のフォルダーに置きます。実行権限が付いていない場合は次のように設定します。

```sh
chmod +x bill-linux/program
./bill-linux/program 120 3 10
```

`program` は ELF64 の静的な計算用実行ファイルです。結果は Windows 版と同じ JSON 形式です。Linux の引数は個別の10進数字列で、引用符自体は渡せません。通常の実行に Python、Bled の VM、C ライブラリは不要です。標準出力と終了処理だけを使います。コードは読取り・実行、計算用領域とスタックは読取り・書込みに分けています。固定アドレスで動作する研究用の未署名版です。

`module.o` は System V AMD64 の呼出し規約に合うオブジェクトです。付属の `bled.h` で宣言した関数を使えます。Windows の `module.obj` とは呼出し規約とファイル形式が異なります。`program` の計算部分と `module.o` のコードの一致は出力時に検査します。資料は [ELF ヘッダー](https://gabi.xinuos.com/elf/02-eheader.html) と [セクション表](https://gabi.xinuos.com/elf/03-sheader.html) を参照してください。

## 実装と制限

- [BLEX の検査](../src/blex.bled)後に、[処理単位の必要領域](../src/x64_plan.bled)を計算します。対象は32ビット整数、局所値、スタック、分岐とループ、循環のない手続き呼出しの26命令です。入口から到達する処理にメモリ操作、HTTP、DB、外部呼出しがあれば拒否します。ソースの定数データ・DB文宣言も対象外です。
- 1関数の入出力は各8個、呼び出しの深さは64、展開後は32,768命令、計算コードは4 MiBまでです。命令数の上限は実行時間やメモリ使用量の保証ではありません。
- [機械語の出力](../src/x64_emit.bled)はBledの旧実装の `runtime/x64.py`、`runtime/x64x.py` の命令形式を部分移植しました。[COFFの確認](../src/x64_coff.bled)はBloodのヘッダー検査を参考にしています。[Windows形式の生成](../src/x64_pe.bled)は既存のBledの配置を変更し、[コンソール入力](../src/x64_console.bled)と計算部分を接続します。Windowsの呼出しは `GetCommandLineW`、`GetStdHandle`、`WriteFile`、`ExitProcess` の4個です。
- `layout.json` は機械語の開始位置からの相対位置、リンク後のBLEX命令番号、BLEXの命令列中のバイト位置を記録します。`program` は追加で実行ファイル（Windows は `program.exe`、Linux は `program`）と `program.json` を作成します。`code_at` はファイル先頭から数えた計算部分の位置です。
- `--out` には新しいフォルダーを指定します。`--compare` は同じ入力から作り直し、名前の集合と全ファイルのバイト列を調べます。計算部分は実行ファイルとオブジェクトで同一です。出力は未署名の研究用です。自分で管理するソースから生成して照合済みのものだけを実行してください。
