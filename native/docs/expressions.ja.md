# 一覧取得に計算を追加して試す

[English](expressions.md) · [操作を3ファイルに分ける](parts.ja.md) · [公開例の自己試験](selftest.ja.md)

配布フォルダーのルートで実行します。以下の `bledc` はWindowsでは `.\bin\bledc.exe`、Linuxでは `./bin/bledc` です。出力先には未使用の名前を使います。元の `examples/notes.bled` は変更しません。

~~~text
bledc operation example examples/notes.bled helpers --out helpers.bled
bledc operation inspect helpers.bled --strict
bledc source split helpers.bled --out parts
bledc source join parts --compare helpers.bled
bledc operation replace examples/notes.bled helpers.bled --out my-notes.bled
bledc replay my-notes.bled --cases tests/notes.cases.json
~~~

`parts/flow.bled` には補助手続き `pick_tag` があります。`main` の呼び出しにある `c(5)` を `c(0)` に変えると選択する計算が変わります。次のコマンドで新しい操作を作り、変更前との不一致を確認できます。例では計算した値を一覧の出力には含めないため、HTTPの本文は変わりません。

~~~text
bledc source join parts --out edited.bled
bledc operation check edited.bled
bledc operation example examples/notes.bled helpers --compare edited.bled
~~~

最後の比較は変更後に終了値2となります。`--compare` は既存ファイルを書き換えません。

## 用意した例

| 名前 | 実行する計算 | 正常な一覧要求の結果 |
|---|---|---|
| `helpers` | 補助手続き、論理式、条件式、組の展開、繰り返しからの離脱と継続 | 200 |
| `methods` | 前後の空白除去、小文字化、文字列の一部、小数定数 `1.0`、埋め込み、辞書とリスト | 200 |
| `integer` | `methods` の数値を整数で `2 + (-1)` と計算 | 200 |
| `float-add` | 公開回帰試験の式 `1.5 + (-0.5)` を保存した互換性の確認用 | **599** |

`operation example` は公開版 notes の未変更の一覧操作を使います。すべての例は処理の照合を通ります。`float-add` は実行結果に既知の問題があるため、配布するサービスには使わないでください。BLEX 3 の既存共有部品 `v_add` が小数の加算を受けると例外9になり、`out_exc` は状態599と本文 `true` を返します。ここでは結果の計算と書き換えを自動では行いません。

~~~text
bledc operation example examples/notes.bled float-add --out limitation.bled
bledc operation inspect limitation.bled --strict
bledc selftest expressions --root . --out reports.json
~~~

`operation inspect` は入力を検査し、直接書いた数値定数の加算のうち小数を含むものを報告します。定数の符号反転を含みます。例のパス `["main","steps",4,"v"]` は主処理の5番目の文の式です。補助手続きの本体も調べます。変数の型や実行される分岐を推定しません。警告ありの `--strict` は終了値3、通常は0、入力や比較のエラーは2です。

`selftest expressions` では3つの動作例について4要求ずつを模擬実行し、元の状態、本文、呼び出しと照合します。`known_float_add_failure` は比較器が元の要求との不一致を見つけたことを確認する別の試験です。全体の `matched` が真でもその例の `response_match` は偽です。さらに宣言外の欄、必須欄の欠落、終端の欠落、表と監査の不一致を検査します。署名、実DB、外部通信は使いません。

## 補助手続きがある場合の経路数

`conform` では同じ操作を2通りで検査します。`paths` は旧版同様、本体と到達可能な補助手続きを別々に調べて足した値です。呼び出し箇所と引数を照合し、1つの名前が複数の実装を指したり、別の名前が同じ実装を指したりしないことも調べます。`expanded_paths` は呼び出し先に入って戻るところまで展開して検査した数です。`--verbose` は `local_paths.procedures` に内訳を出します。

~~~text
bledc emit parts/contract.bled parts/flow.bled --out emitted
bledc conform parts/contract.bled parts/flow.bled emitted/op_0000000a01.mouth.blex --names emitted/lib.names.json --exprno parts/numbers.bled --verbose
~~~

冒頭の `helpers` から分割した直後に試すと、本体4経路と `pick_tag` の5経路で計9経路、展開すると20経路です。入力に対する実測の件数とは区別します。ループは0回と1回を調べ、上限に達した場合は停止します。経路と再生成したバイナリの両方を照合します。
