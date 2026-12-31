# 小数を含む定数の加算を別ファイルに書き直す

[操作の式と警告](expressions.ja.md) ・ [English](fold.md)

`operation fold` は、旧版の共有ライブラリで例外9になる加算に対して、定数の和をあらかじめ書いた別の操作を作ります。**実行時のふるまいを変えます。** 通常のビルドがこの変更を自動で行うことはありません。サービスに反映する前に、編集箇所と試験結果を確認してください。

## 例外を起こす例で試す

展開したキットのルートで、使っていない出力名を指定します。Linuxでは `bin/bledc`、Windowsでは `bin/bledc.exe` です。

~~~sh
bin/bledc operation example examples/notes.bled float-add --out original.bled
bin/bledc operation inspect original.bled --strict
bin/bledc operation fold original.bled
bin/bledc operation fold original.bled --out changed.bled
bin/bledc operation fold original.bled --compare changed.bled
bin/bledc operation inspect changed.bled --strict
bin/bledc operation example examples/notes.bled methods --compare changed.bled
bin/bledc operation replace examples/notes.bled changed.bled --out changed-notes.bled
bin/bledc replay changed-notes.bled --cases tests/notes.cases.json
~~~

最初の `inspect --strict` では警告が1件あるため、終了値は3です。`fold` に出力指定がないときは、メモリ上で置き換えを試し、変更点を表示します。`edits` に式の場所、元の式、結果、残差、結果の二進表現を記録します。`little_endian` は8バイトを下位から並べた16進表記です。`input_sha256` と `sha256` は変更前後のBLEX、`unit_sha256` は新しい操作ファイルの指紋です。

この例では `1.5 + (-0.5)` を `1.0` に置き換えます。`methods` は初めから `1.0` を書いた例です。`--compare` は出力が1バイトでも違えば失敗します。新しい操作を取り込むときはファイルを手動で上書きせず、`operation replace` と `replay` を使います。`notes` の公開18要求の入力をそのまま利用できます。

## 適用範囲

- 本体と補助手続きの `bin("+", 左, 右)` が対象です。両辺は数値定数とその符号反転に限り、少なくとも一方を浮動小数点数とします。変数を含む式、整数だけの加算、関数呼び出しは対象外です。
- 値は読み込み後の二進64ビット浮動小数点数です。入力は先にBLEXへ変換します。符号反転前の整数定数の範囲は -2147483648〜4294967295 です。経路照合では符号付きの32ビット整数として読み戻すため、正の整数定数が2147483647を超えると置き換えの前に止まります。たとえば4294967295を読み戻すと -1 です。加算の検査でも整数の絶対値は2の53乗以下、浮動小数点数は絶対値が2の1022乗未満に限ります。Bloodから移した [TwoSum](../src/number_sum.bled) で和と丸めの残差を求めます。`0.1 + 0.2` のように二進数での加算に丸めが発生するケースは拒否します。元の十進数の読み込み時に生じた丸めまでは分かりません。金額には最小単位の整数を使ってください。
- 対象がない場合、1か所でも条件に合わない場合、置き換えで別の対象が現れる入れ子の場合、または再検査に失敗した場合、終了値は2です。出力処理に進みません。変更前の操作は残ります。
- 新しい操作の契約、式番号、BLEXの再生成、経路、書き戻しを検査します。式番号と契約は維持します。ソース全体を再出力するため、空白、コメントと並び順は元のままとは限りません。`fold` 単独では要求を送信せず、操作を実行も承認もしません。

出典と変更点は [NOTICE](../NOTICE)、MITライセンスは [Blood-MIT.txt](../licenses/Blood-MIT.txt) にあります。
