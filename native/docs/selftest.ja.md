# 公開例に対する自己試験

[English](selftest.md)

展開した専用版のルートで実行します。Windows では `bin/bledc` の代わりに `.\bin\bledc.exe` を使います。ソースから構築した場合は `--root` に、公開例と参照データのある Bled のルートを指定します。

```sh
bin/bledc selftest
bin/bledc selftest examples --root . --out examples.json
bin/bledc selftest shapes examples/notes.bled --out shapes.json
bin/bledc selftest shapes examples/tickets.bled --operation op_0000000c01
bin/bledc selftest changes examples/notes.bled op_0000000a01 --from 1 --limit 8 --out changes.json
bin/bledc selftest changes examples/notes.bled op_0000000a01 --from 1 --limit 8 --compare changes.json
```

- `selftest` は従来の短い起動試験です。`examples` は notes と tickets を構築し直し、共有する143手続き、20操作と束の一致、150経路、模擬74要求と194呼び出しを確認します。まとめて消す処理の代入の欠落、長さの上限50から51への変化を検出します。メモリー上の共有部品で入力エラーを422から400に変え、notes の18要求のうち該当する4件のみが変化するか確認します。
- `shapes` は契約とフローに現れる各オブジェクトに未知のキー `unknown_x` を一つずつ追加し、形式検査が拒否するか調べます。公開例の対象は319か所と749か所です。`locations_sha256` は辞書のキーを昇順でたどって得た位置の配列に対する値です。対象を絞るには `--operation` を使います。
- `changes` は `conform plan` と同じ順番で候補を適用し、注記を除いた契約、フロー、式番号、共有手続き名から毎回指紋を計算します。元の指紋を出力済みの操作にも照合します。`from` と `through` は両端を含む1始まりです。既定は先頭100候補です。次は `through + 1` から始め、`total` まで続けます。注記と変化しない編集の数を別々に出します。`results_sha256` は実際に変化した候補の [番号, 指紋の小文字16進表記] の配列を空白・末尾改行なしの UTF-8 JSON にした SHA-256 です。

原本を変更せずに結果を標準出力か `--out` に書きます。`--compare` は末尾の改行を含めて以前の結果と照合します。両オプションは同時に使えません。検査合格は終了値0、取りこぼしや有効な変更が0件の範囲は1、実行不能や比較不一致は2です。処理量が制限を超えた場合は対象の操作や範囲を絞ります。試験には実DBや署名鍵を使いません。独立した検証と承認は別途必要です。
