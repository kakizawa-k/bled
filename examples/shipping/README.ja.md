# Rustの送料計算をPythonに移す

注文が5,000円未満なら送料600円、5,000円以上なら無料です。この計算を定義した [shipping.rs](shipping.rs) を2通りにコンパイルします。一方はネイティブのRustとして実行します。もう一方はWebAssemblyからBledのバイナリに変換し、検証した命令列をフローの手続きに変換して、既存のPython書き出しに渡します。生成した関数は通常のCPythonで実行できます。

## 手元で比較する

Rust 1.94.1とPython 3.12を用意し、リポジトリのルートで実行します。

```sh
rustup target add wasm32-unknown-unknown
python -X utf8 -B repro/rust_shipping.py
```

| 注文額 | 元のRust | BledのVM | 生成したPython |
|---:|---:|---:|---:|
| 4,999円 | 600円 | 600円 | 600円 |
| 5,000円 | 0円 | 0円 | 0円 |
| 5,001円 | 0円 | 0円 | 0円 |

0円、境界の前後、`u32` の最大値、再現できる乱数64件など、計74件で3つの実装と送料の期待値を照合します。生成したファイルを手元に残して読むには次を実行します。

```sh
rustc --edition=2021 --crate-type=cdylib --target wasm32-unknown-unknown -C opt-level=s -C panic=abort examples/shipping/shipping.rs -o shipping.wasm
python -m bled wasm translate shipping.wasm -o shipping.unit
python -m bled wasm to-python shipping.unit --entry shipping_fee -o shipping.py
python -c "from shipping import shipping_fee; print(shipping_fee(4999))"
```

## 割引後の送料をRustとCで比較する

Rustの [shipping.rs](shipping.rs) とCの [shipping.c](shipping.c) に同じ仕様の `discounted_shipping_fee` があります。注文額から割引額を引き、残額が5,000円以上なら無料です。割引が注文額を超えた場合は残額を0円とし、送料は600円です。

| 注文額 | 割引 | 残額 | 送料 |
|---:|---:|---:|---:|
| 5,100円 | 99円 | 5,001円 | 0円 |
| 5,100円 | 100円 | 5,000円 | 0円 |
| 5,100円 | 101円 | 4,999円 | 600円 |
| 5,100円 | 5,101円 | 0円 | 600円 |

Node.js（CIは22系）、ネイティブとwasm32に対応するClang、WebAssembly用リンカーを追加で用意し、次を実行します。

```sh
python -X utf8 -B repro/discount_shipping.py --clang clang
```

各入力言語から作った検証済みBledユニットを共通のフローに変換し、そのフローをPythonとJavaScriptに書き出します。4つの生成物をCPythonとNode.jsの独立したプロセスで実行し、それぞれを入力言語のネイティブ実行、Bled VM、期待する送料と照合します。結果は経路ごとに表示されます。[5段階の到達表](../../docs/translate.ja.md)に検証範囲を記録しています。

生成ファイルを残すには、リポジトリのルートから次を実行します。最初のコマンドはRust版です。C版を試すときは2行目のClangコマンドを代わりに実行します。以降のコマンドは共通です。

```sh
rustc --edition=2021 --crate-type=cdylib --target wasm32-unknown-unknown -C opt-level=s -C panic=abort examples/shipping/shipping.rs -o shipping.wasm
# clang --target=wasm32-unknown-unknown -std=c11 -Os -ffreestanding -nostdlib -Wl,--no-entry -Wl,--export=discounted_shipping_fee examples/shipping/shipping.c -o shipping.wasm
python -m bled wasm translate shipping.wasm -o shipping.unit
python -m bled wasm to-python shipping.unit --entry discounted_shipping_fee -o fee.py
python -m bled wasm to-javascript shipping.unit --entry discounted_shipping_fee -o fee.mjs
python -c "from fee import discounted_shipping_fee; print(discounted_shipping_fee(5100, 101))"
node --input-type=module -e "import {discounted_shipping_fee} from './fee.mjs'; console.log(discounted_shipping_fee(5100, 101))"
```

## 自動変換の範囲

変換器は、指定された関数の定数・引数・比較・分岐先を検証済みの命令から読み取ります。既存のPython書き出しは、出力を読み戻すと元と同じフローになることを検査します。Rust 1.94.1では比較が `4999 < arg0` に最適化されるため、生成したPythonでもこの形になります。

関数名を指定し、引数には符号なし32ビット整数（0〜4,294,967,295）を渡します。対象は整数引数が1つか2つの関数です。引数の読み書き、定数、32ビットの引き算、符号なしの比較と等値比較、2つの値から選ぶ分岐の命令列に対応します。引き算には32ビットの剰余を適用するため、過剰な割引でも元の命令と同じ中間値になります。ループ、関数呼び出し、メモリアクセスなど別の命令列は拒否します。元の変数名とコメントは復元できません。

[English](README.md)
