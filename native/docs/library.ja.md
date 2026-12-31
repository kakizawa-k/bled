# Bled の共有手続きを組む

[English](library.md) · [使い方](../README.ja.md) · [編集する定義](../library/shared.blib)

```powershell
.\bin\bledc.exe lib check library\shared.blib
.\bin\bledc.exe lib plan library\shared.blib
.\bin\bledc.exe lib build library\shared.blib --out shared.blex
```

`plan` は宣言順を基にした呼び出し順、到達する手続き、除かれた手続き、呼び出し先と出力の指紋を表示します。`build` は指定した新しいファイルと、その後ろに `.names.json` を付けた名前表を作ります。`lib --out shared.blex` なら内蔵定義を使います。`--roots roots.json` で `["begin","route"]` のような空でない重複のない配列を渡すと、到達範囲を選び直せます。`lib assemble FILE.blexasm --out NEW.blex` は移行時の低水準形式を読む診断用です。

変更した定義をアプリ全体で使うには、配布物のコピーの `library/shared.blib` を編集して [`--data-dir .` で再構築](../README.ja.md) します。単体実行版はソースツリーの `native/library/shared.blib` を編集し、CMake で作り直します。単独の `lib build` は既存の実行ファイルやプロジェクトの組込み定義を更新しません。標準定義の仕様、名前、命令が変わると固定値検査が止まります。変更の根拠を確認してください。実行承認や署名の機能はありません。

## 小さな例

```text
library 1
export twice 1 1

proc twice(x) -> 1
    return @plus(x, x)
end

proc plus(a, b) -> 1
    return add(a, b)
end
```

- UTF-8 で1行に1文です。`//` から始まる行はコメントです。先に `library ID`、必要なら `stmt 番号 引数数`、`data 名前 16進バイト列`、`export 名前 入力数 出力数` を書きます。定数は4バイトに整列します。
- 引数、局所値、戻り値は BLEX の32ビット符号なし整数です。列挙した仮引数の順に局所番号を割り当て、続けて `vars i total` のように宣言します。代入例は `total = add(total, i)` です。
- `@name(a, b)` は他の手続きの呼出し、`ld32.8(p)` は固定オフセット付き命令、`&k0` は定数の番地、`vs.12` は共有データ末尾から12バイト先を表します。`label next` と `goto next`、`when next 条件`、`unless next 条件` は同じ手続き内の制御です。`return` に結果を個数分、カンマ区切りで続けます。
- 結果の受渡しに `keep`、`dup`、`swap`、`drop` と、既にスタックにある値を指す `^` を使えます。`^` は文内で新たな値を積む前に限ります。未使用の値、異なる深さの合流、到達不能な命令は拒否します。

## リンクの規則

旧 Bled の5つの登録元から一度変換した169個の定義を保管しています。毎回全定義を解析し、循環を拒否し、呼出し元を先に並べます。候補が同時に増えた場合は宣言順です。指定がなければ72個の入口からたどって143個を選びます。元の形式では同一位置の最初のラベルが公開名になるため、直前の手続きの末尾ラベルが残る場合もあります。標準の名前表で0始まりの88番は `ap_jval_X2` になり、呼び先の定義名 `fail` は変わりません。

ソース1 MiB、定義400個、選択後160個、1手続きの局所値32個、入力と出力は各8個、命令列64 KiB、定数16 KiBが上限です。図と契約から操作を作る入口では常に内蔵定義を使います。

## 構造化した手続き

標準の `shared.blib` は121件を `fn`、48件を `proc` で定義します。どちらも同じ手続き表を使い、相互に呼び出せます。`fn` は BLEX の32ビット値を使う関数です。ファイルを読み書きするツール用の `fn main(args)` とは実行環境が異なります。

```text
library 18
export invoice 3 3

fn invoice(price, quantity, rate) -> 3
    vars subtotal tax
    subtotal = price * quantity;
    tax = (subtotal * rate) / 100;
    return subtotal, tax, subtotal + tax;
end
```

```powershell
.\bin\bledc.exe lib run tests\invoice.blib invoice 120 3 10
.\bin\bledc.exe lib run tests\invoice.blib invoice --cases tests\invoice.cases.json
.\bin\bledc.exe lib run tests\invoice.blib triangular 10
.\bin\bledc.exe lib abi
.\bin\bledc.exe lib listing --out shared.json
```

最初の結果の `values` は `[360,36,396]` です。桁あふれは32ビットに丸め、除算は整数で切り捨てます。この例は計算の動作を示すもので、実際の税の計算規則を定めません。次に、期待値付きの3件、1から10までの和を試します。`lib abi` は定数・共有領域の位置・式のひな型を返します。`lib listing` はすべての定義を解析してリンク前の命令、局所値の番号、呼び出す名前、定数、順序を JSON に出力します。ジャンプ先は手続きの先頭から数えた命令位置です。

- `fn` 行と `end` 行の間で、必要な局所値を最初に `vars a b` と宣言します。局所値の初期値は0です。処理には `if 条件 { … } else { … }`、`while 条件 { … }`、`break;`、`continue;`、複数代入、戻り値を使います。式の `if` には両方の値が必要です。評価するのは選んだ方だけです。`&&`、`||` も短絡評価し、選んだ値を返します。`and_then(a,b,c)` と `or_else(a,b,c)` は3項以上にも対応します。
- 通常の算術、比較、ビット演算は符号なしです。符号付き比較には `lts`、`les`、`gts`、`ges` を使います。`V(EXC)`、`setV(EXC, value)` は共有領域の読み書きです。`S("k0")` と `SL("k0")` は `data k0` の開始番地と整列前の長さを表します。`lib abi` に出る式のひな型は引数の式を展開するため、複数回評価する場合があります。結果を再利用する場合は局所値に一度保存します。
- `lib run` は指定した定義から到達する部分だけをリンクし、検査済みの呼び出し命令列を作ります。要求、応答、DB、外部呼び出しを含む手続きは対象外です。各回に新しい128 KiBの領域を使い、定数部分の書換えはできません。実行できる命令数の既定は100万、最大3,000万です。`--cases` では最大4,096件、合計3,000万命令です。各要素の `args` は入力の配列、`want` は任意の期待出力、`stop` は期待する停止番号（既定0）です。命令数には受渡しの命令も含みます。単独実行時、VMの異常停止は終了値3です。停止番号101は命令数上限、102は範囲外、106はゼロ除算、111は読取専用領域への書き込みです。

[命令への変換](../src/runtime_values.bled) · [制御構造](../src/runtime_functions.bled) · [実行の入口](../src/runtime_run.bled) · [例](../tests/invoice.blib)
