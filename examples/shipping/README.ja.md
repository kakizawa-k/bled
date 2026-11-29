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

## レイヤー4　生成した送料計算をRustの注文アプリから呼ぶ

[Rustの注文CLI](order.rs) に、小計と割引額を1円単位で渡します。ネイティブ版は既存のRustの送料関数を呼びます。Python版は注文ごとに独立したCPythonプロセスを起動し、同じRustソースから生成した送料関数を呼びます。どちらも注文側のRustが、小計から割引額を引き（下限0円）、返ってきた送料を加えて請求額を出します。送料の取得に成功した場合だけ明細を出します。Bledを使うのは生成時です。Pythonの実行時は追加パッケージの読み込みを無効にしています。

| 小計 | 割引額 | 割引後 | 送料（両方式） | 請求額（両方式） |
|---:|---:|---:|---:|---:|
| 5,100円 | 99円 | 5,001円 | 0円 | 5,001円 |
| 5,100円 | 100円 | 5,000円 | 0円 | 5,000円 |
| 5,100円 | 101円 | 4,999円 | 600円 | 5,599円 |
| 5,100円 | 5,101円 | 0円 | 600円 | 600円 |

Windows x64、Rust 1.94.1、CPython 3.13.12で、142組すべてについて両方式の**送料と請求額**が期待値に一致しました。Pythonの実行ファイルが存在しない場合、注文アプリは終了コード1を返し、標準エラーに `shipping_python_start_failed` を出しました。標準出力は空で、請求明細は出ませんでした。生成モジュールの欠落と、不正な送料応答も別々のエラーになりました。101円引きのケースで試験用モジュールに17円を返させると、明細も送料17円・請求額5,016円に変わり、Pythonの戻り値が請求に使われることを確認できました。

Rustの `wasm32-unknown-unknown` ターゲットを用意し、リポジトリ直下で `python -X utf8 -B repro/order_shipping.py` を実行すると、一時ディレクトリに注文CLIと生成Pythonを作って試験を再現します。1件ずつ注文するには、上記のRust用コマンドで `fee.py` を生成してから次を実行します。

```sh
rustc --edition=2021 examples/shipping/order.rs -o order
./order native 5100 101
./order python 5100 101 python fee.py
```

実装コミット `6c46162` の新しいチェックアウトでも、別の検証担当が生成物を作り直し、独自に選んだ82組をWindows x64で確認しました。両方式とも82組すべてで独立に算出した期待値と一致しました。試験用に送料の戻り値を誤らせた場合と、検査側のしきい値を変えた場合には、どちらも不一致を検出しました。

対象はローカルの別プロセスを同期的に呼び、1回につき1件の明細を作る例です。決済・注文保存・障害復旧、連続注文時の処理性能は今回の測定範囲外です。

[English](README.md)
