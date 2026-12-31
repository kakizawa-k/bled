# 大域変数を参照しないWasm関数を取り出す

[English](wasm-extract.md) · [送料の明細](shipping.ja.md) · [目次](../README.ja.md)

`wasm extract` はローカルのWebAssemblyファイルを読み、対応する整数関数をBledのBLX4単位にまとめます。関数名と関数番号を保持します。読み捨てる大域変数、メモリーの公開名、入力と結果のSHA-256を表示します。まず出力先を指定せずに一覧を確認できます。この操作は入力を実行しません。

たとえば、元版Bled 08be9c29の `examples/shipping/shipping.rs` からビルドした `shipping.wasm` があれば、次のように確認できます。Windowsでは `bin/bledc.exe` を使います。最後の `eval` は生成したBledの実行です。

~~~sh
bin/bledc wasm extract shipping.wasm
bin/bledc wasm extract shipping.wasm --out shipping.blx4
bin/bledc wasm extract shipping.wasm --compare shipping.blx4
bin/bledc wasm verify shipping.blx4
bin/bledc wasm run shipping.blx4 shipping_fee 4999
bin/bledc wasm run shipping.blx4 discounted_shipping_fee 5100 101
bin/bledc wasm compile shipping.blx4 discounted_shipping_fee --out shipping.bled
bin/bledc eval shipping.bled -- 5100 101
~~~

`shipping_fee` は小計をひとつ、`discounted_shipping_fee` は小計と割引を受け取ります。この2例での送料はどちらも600円です。出力先は未使用の名前にしてください。`--compare` は抽出したBLX4のバイト列を照合します。除外した宣言だけが違う入力から同じ単位が得られる場合があるので、元の資料を区別するときは `source_sha256` も確認してください。

## 扱える範囲

- WebAssemblyバイナリ1 MiB以下。`wasm profile` で表示される既存の整数処理だけを全関数に対して検査します。ひとつでも非対応の関数があれば拒否します。
- 追加で読み取れる宣言は128個以下のi32の大域変数。初期化式は `i32.const` と `end` のみです。可変かどうかと初期値を記録します。大域変数のエクスポートには有効な添字、公開名には英字または下線で始まる英数字と下線の96バイト以内の識別子が必要です。関数名も含め重複を許しません。
- 大域変数の参照や更新、メモリーを使う命令、開始関数、外部取り込みは対象外です。宣言の値、メモリーの公開名、独自セクションはBLX4単位には移しません。メモリーのページ数の情報は保ちます。元のモジュール全体を復元する用途には使えません。
- 従来の `wasm translate` は第6セクションを引き続き拒否します。`wasm extract` は明示的に関数を取り出すときだけ使ってください。抽出に成功しても、元のファイルの信頼性やモジュール全体の動作は保証しません。
