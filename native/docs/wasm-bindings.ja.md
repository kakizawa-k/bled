# 変換した計算関数を自分のBledから呼び出す

[English](wasm-bindings.md) · [関数を取り出す](wasm-extract.ja.md) · [送料の例](shipping.ja.md) · [目次](../README.ja.md)

`wasm bindings` は、モジュールが外部へ公開する整数関数を、Bledの関数として1ファイルに書き出します。`main` を持たないので自分のツールへ組み込めます。既存の `wasm compile` は、1つの関数を起動できる独立したツールを作るときに使います。

## 2つのソースを合わせる

展開したキットで以下を試せます。Windowsは `bin/bledc.exe` を使います。最初のコマンドで小さなWasmファイルを作ります。次のコード欄にある関数をUTF-8で `order.bled` として保存します。

~~~sh
bin/bledc wasm example --out floor.wasm
bin/bledc wasm bindings floor.wasm --prefix calc --out calc.bled
bin/bledc wasm bindings floor.wasm --prefix calc --compare calc.bled
~~~

`order.bled`

~~~text
fn main(args) {
    let net=calc_sub_floor(5100,101);
    print(text(net));
    return 0;
}
~~~

~~~sh
bin/bledc eval calc.bled order.bled
bin/bledc compile win64 tool calc.bled order.bled --out windows-order
bin/bledc compile linux64 tool calc.bled order.bled --out linux-order
~~~

計算結果は `4999` です。`eval` の報告では `stdout` に含まれます。生成したプログラムには元のWasmファイルや外部処理系は必要ありません。

## 送料を外部の関数から計算する

元版Bledの公開例を使った手順です。あらかじめ `shipping.wasm` を用意します。対応する大域変数宣言が含まれていれば、`extract` で取り除かれる項目を確認してください。

~~~sh
bin/bledc wasm extract shipping.wasm --out prices.blx4
bin/bledc new order --tool-project --shipping --rates prices.blx4
bin/bledc test order --tool
bin/bledc build order --tool --out distribution
~~~

`order/src/rates.bled` が変換した関数の実装です。`fee.bled` は小計と割引を検査して、`rates_shipping_fee` と `rates_discounted_shipping_fee` を呼びます。明細の作成は `receipt.bled` の役割です。関数名と引数の数に加え、料金表の5試験が通ることを確認してからフォルダーを作ります。別の料金設定を使うときは、`wasm bindings` で出力したソースと自分で確認した試験を使えます。

## 制約

- 許可された整数命令を使うWasmか、検査済みBLX4を使います。`--rates` の引数はBLX4です。各関数は0～8個の符号なし32ビット整数を受け、同じ範囲の値を1つ返します。失敗時は結果を返さず、停止理由を伝えます。
- 関数名は `接頭辞_元の公開名` です。既定の接頭辞は `wasm` 。英字から始まる24バイトまでの半角英数字と下線を使います。テスト用の `test_` は予約済みです。結合後の名前は96バイト以内です。別々のファイルを使うときは接頭辞を変えます。`__bled_` から始まる補助関数は自動生成されます。
- `--out` は新しい `.bled` だけに出力し、`--compare` は生成したバイト列を比較します。指定を省くと関数一覧を表示します。生成時に入力のWasmは実行しません。出力のソースにはBLX4のSHA-256とBledの権利表示を同梱します。取り込むモジュール固有の権利表示や再配布条件は別に確認してください。
