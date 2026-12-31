# Bled から WebAssembly を作る

[English](wasm-output.md) · [入力言語](library.ja.md) · [Windows と Linux への出力](objects.ja.md) · [最初の手順](../README.ja.md)

## ブラウザーで関数を動かす

Windows x64 の配布フォルダーで実行します。既存のファイルを保護するために新しい出力先を指定します。`program wasm32` は Bled で書いた関数をコンパイルし、WebAssembly 本体と、これを埋め込んだ HTML を出力します。

```powershell
.\bin\bledc.exe program wasm32 tests\invoice.blib invoice --example 120,3,10 --labels subtotal,tax,total --out bill-web
.\bin\bledc.exe program wasm32 tests\invoice.blib invoice --example 120,3,10 --labels subtotal,tax,total --compare bill-web
```

`bill-web\index.html` を JavaScript と WebAssembly の複数戻り値に対応したブラウザーで開きます。Web サーバー、外部からの読み込み、Bled のインストールは不要です。`price`、`quantity`、`rate` に単価、数量、税率を入れます。初期値の 120、3、10 では小計360、税36、合計396を表示します。「実行情報と JSON」から次の結果を読めます。

```json
{"values":[360,36,396],"stop":0,"fuel_used":40}
```

この見本は符号なし32ビット整数の演算です。桁あふれ時は下位32ビットが残り、除算で小数部は切り捨てます。実際の請求など金額が関わる処理には使えません。

- `--example` は引数順の整数をコンマで区切って指定します。既定値はすべて0です。0から4,294,967,295までの10進数を、符号と先頭の余分な0を付けずに書きます。
- `--labels` は戻り値に名前を付ける表示用の設定です。重複しない Bled の識別子を戻り値の数だけ指定します。省略時は `out_1` から順に表示します。入力欄の名前は Bled の関数宣言から読み取ります。
- `--fuel` は1回の呼出しで許す最大の BLEX 命令数です。0から30,000,000まで、既定値は1,000,000です。大きな計算では画面の操作を一時的に待たせます。
- `--compare` は元ソースとオプションから全出力を再生成し、既存ディレクトリとファイル単位で照合します。署名や配布承認は行いません。

## モジュールを組み込む

```powershell
.\bin\bledc.exe object wasm32 tests\invoice.blib invoice --out bill-module
.\bin\bledc.exe object wasm32 tests\invoice.blib invoice --compare bill-module
```

`module.wasm` は `program wasm32` のものと同一です。`layout.json` にはエクスポート名、引数、戻り値の数、各関数の本体の位置とサイズ、元の BLEX 命令との対応を記録します。位置表の `body_offset` は各本体先頭のローカル宣言からのバイト位置です。位置とファイルの先頭からの距離を足すと、対応する命令の消費量検査の先頭が分かります。

次のコードを `bill-module` と同じ階層に `example.mjs` として保存して Node.js で動かせます。外部パッケージは要りません。`--compare` を使うときは出力先に追加ファイルを置かず、元の出力だけを比較します。

```js
import { readFileSync } from 'node:fs'
const bytes = readFileSync(new URL('./bill-module/module.wasm', import.meta.url))
const { instance } = await WebAssembly.instantiate(bytes, {})
const result = instance.exports.bled_u32_xinvoice(1000000, 120, 3, 10)
const [stop, fuel_used, ...raw] = result.map(v => v >>> 0)
console.log({ values: stop === 0 ? raw : [], stop, fuel_used })
```

## 呼出し規約と範囲

外部から呼べる関数は1つで、名前は `bled_u32_x` に元の関数名を続けたものです。すべての値は `i32` です。上位ビットが立った値は JavaScript で負の整数として渡されるため、表示前に `>>> 0` で符号なしに読み替えます。直接 API を呼ぶ側で型・範囲・引数の数を確認してください。

| 項目 | 内容 |
|---|---|
| 引数 | 上限、続いて0〜8個の入力 |
| 戻り値 | 停止理由、消費命令数、続いて0〜8個の出力 |
| 停止理由 | 0 は成功、101 は上限到達、106 はゼロ除算、120 は上限の指定範囲外 |
| 停止したとき | 出力スロットを0で埋め、HTML は値を表示しません。上限の指定範囲外では消費は0です |

対象は [x64 の計算用出力](objects.ja.md) と共通の検査を通る `.blib` の関数です。データ、外部要求、データベース、メモリー操作、再帰呼出しを含められません。WebAssembly 側の取込関数、開始関数、線形メモリー、テーブル、変更可能な大域変数は使いません。各手続きの分岐先を基本ブロックに分け、構造化したループと条件分岐で実装します。呼出し時に残り命令数を渡し、停止時に部分結果を渡さないようにします。生成するコード部分の上限は4 MiBです。

`bledc wasm run` などの既存の Wasm 入力機能は、別途制限した部分言語を受け取ります。今回生成する複数戻り値や構造化分岐を含むモジュール全体の再読込みには対応していません。

[実装](../src/wasm_emit.bled) ・ [モジュール構成](../src/wasm_output.bled) ・ [ブラウザー出力](../src/wasm_browser.bled)。バイナリ形式は WebAssembly Core の[整数](https://webassembly.github.io/spec/core/binary/values.html)、[命令](https://webassembly.github.io/spec/core/binary/instructions.html)、[モジュール](https://webassembly.github.io/spec/core/binary/modules.html)を参照しています。
