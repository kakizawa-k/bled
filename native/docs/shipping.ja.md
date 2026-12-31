# 送料と割引の明細をBledで作る

[English](shipping.md) · [プロジェクトのテストとビルド](tool-project.ja.md) · [目次](../README.ja.md)

注文の小計と割引を円単位で指定します。割引後の金額は最小0円、5,000円以上なら送料0円、それ未満なら600円です。`--shipping` を付けると、旧Bledの公開例 `examples/shipping` の料金を使います。これまでの入門例では7,000円と500円の設定を使います。

## 作って試す

展開したキットで、WindowsかLinuxのどちらかの手順を実行します。出力は新しいフォルダーに作ります。Linuxの場合はアーカイブ内の実行権を保つ展開方法を使ってください。

~~~powershell
.\bin\bledc.exe new orders --tool-project --shipping
.\bin\bledc.exe test orders --tool
.\bin\bledc.exe build orders --tool --out dist
.\bin\bledc.exe build orders --tool --compare dist
Expand-Archive -LiteralPath .\dist\win64.zip -DestinationPath .\receipt
.\receipt\Bled-executable\bled-app.exe 5100 101
~~~

~~~sh
bin/bledc new orders --tool-project --shipping
bin/bledc test orders --tool
bin/bledc build orders --tool --out dist
bin/bledc build orders --tool --compare dist
unzip dist/linux64.zip -d receipt
receipt/Bled-executable-linux/bled-app 5100 101
~~~

最後の実行結果は `fee_yen=600 total_yen=5599` です。5,100円から101円引いた4,999円に送料の600円が加わります。

| 小計と割引の引数 | 出力 |
|---|---|
| `5100 99` | `fee_yen=0 total_yen=5001` |
| `5100 100` | `fee_yen=0 total_yen=5000` |
| `5100 101` | `fee_yen=600 total_yen=5599` |
| `5100 5101` | `fee_yen=600 total_yen=600` |
| `4294967295 0` | `fee_yen=0 total_yen=4294967295` |

両方とも0～4,294,967,295の十進整数で指定します。先頭に付けられる `+` を含め、1個の入力は11バイトまで。全角数字、小数、空白、マイナス記号はエラーです。`native 5100 100` という旧例の指定も使えます。`--amounts 4999 5000` で割引なしの送料だけを各行に出します。`--orders 5100 101 5100 100` で小計と割引の組を順に渡せます。上限は金額128個か注文64組。どこか1件でも入力が誤っていると明細は出しません。

## 変更する場所

- `src/fee.bled` に金額の検査、割引と送料、`src/receipt.bled` に明細の作成、`src/main.bled` に引数の読み取りがあります。`bled.json` に読み込むファイルを列挙します。
- `tests/prices.bled` の5試験で公開例の金額74件と割引142組を別の式で計算し、値の範囲、引数、17円の送料を渡した明細などを確認します。入力値を収録し、期待する結果は毎回計算します。テスト用の関数は実行ファイルから外れます。
- `return 600;` を `return 17;` に変えると試験は失敗します。旧料金が適用される入力を維持し、意図した新しい金額と合計を試験側でも確認してから、別の出力先で作り直せます。5,100円から101円を引いた例は `fee_yen=17 total_yen=5016` になります。

この例ではBledが計算と明細を1本のプログラムにします。旧版の外部Pythonワーカー呼び出しは含みません。元のRustやCのビルド、外部モジュールの読み込み、注文の保存、決済は行いません。

## 公開例の回帰試験

`bled-dev run dev shipping --self` で、旧公開例の小計74件と割引142組から、送料と明細を毎回計算します。入力は既存のBledの試験と共有します。旧検証時の結果のSHA-256と比較し、公開例のRustから作った484バイトのWasm入力をBledで解析します。Wasmをそのまま実行する処理はありません。2つの計算関数を取り出し、Bled化した関数とプロジェクトの5試験、仮想環境での18回の実行、金額の計算を壊したときの検出を試します。旧ツール、Rust、Pythonは起動しません。

両OSのキットで `bled-dev shipping Orders` を実行すると、実際のコマンドと注文計算ツールも調べます。作業場所は他の人が書き換えられない場所にし、未使用の名前を指定します。Wasmの取り出し、Bledの関数、プロジェクト生成、試験、ビルド、再比較、不正な入力の拒否を記録します。2つのOS向けの生成物をそれぞれ作り、アーカイブと別に生成したバイト列に一致した場合に限り、実行中のOS用に作り直した固定の例だけを起動します。30操作のうち、注文計算ツールの起動は18回です。

- 保存記録だけを確認するには `bled-dev run dev shipping win64 --verify Orders` を使います。Linuxでは `linux64` に替えます。
- 両方の記録が読める場所で `bled-dev run dev shipping compare Windows側のOrders Linux側のOrders` を実行すると、両方の検査を繰り返し、入力、取り出した単位、Bledの関数、ビルド記録、ZIP 2本と実行結果を照合します。保存したプログラムは実行しません。

`dev shipping --self` は公開例の2か所だけを600円から599円に変え、元の5試験でプロジェクトが止まることも調べます。変更前後を別名で同時に呼ぶと明細の合計は5,599円と5,598円になります。同名の関数を再度入れた場合の拒否、元入力の保存、`calc_sub_floor(5100,101)` の結果4,999も検査します。
## 明細の計算

標準の例では割引後の金額を注文ごとに1回だけ計算し、`shipping_fee` と `receipt_from_net` に渡します。`receipt(subtotal,discount,fee)` には従来どおり指定の送料を渡せます。`--rates` では外部の料金規則が割引前の金額と割引額の両方を参照できるようにし、その結果を送料に使います。
