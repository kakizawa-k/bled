# 控除額の追加記録があった場合の試算

[変換方向の集計](alternates.ja.md) ・ [English](receipts.md)

`measure directions tests --all` では、RPG、PL/I、SASの控除処理に足りない実行記録があります。`measure receipts` は、手元にある記録の内容を検査し、それを採用した場合に変わる方向だけを別の表に示します。**記録の出所や実行の事実は証明しません。** このコマンドで外部の処理系を起動したり、公開結果を更新したりすることはありません。

~~~sh
bin/bledc selftest receipts --root .
bin/bledc measure receipts tests receipts.json --out projection.json
bin/bledc measure receipts tests receipts.json --compare projection.json
~~~

展開したキットのルートで実行します。Windowsは `bin/bledc.exe` です。最初のコマンドはメモリ上で作った試験用データを使い、各言語の記録の有無を変えた8通りを調べます。`synthetic` が真です。残りは別途用意した記録がある場合の例です。空のJSON配列 `[]` でも試せます。この場合は変更が0件です。

## 入力

UTF-8のJSON配列で合計1 MiB以下、1言語につき1件までです。元の言語名・版、実行したファイル、実行結果の記録を用意し、取得できなかった記録は含めないでください。実行名の欄に認証情報などを書かないでください。

| 欄 | 内容 |
| --- | --- |
| `id`、`kind`、`method` | `rpg`、`pli`、`sas` のいずれか。処理は `subtract`、実行方法は `separate-run` |
| `source_runtime`、`output_runtime` | 入力と出力を実行したそれぞれの処理系名とバージョン。対応する表記は `IBM i ILE RPG`、`IBM Enterprise PL/I`、`SAS` から開始 |
| `source`、`output` | 控除額7と8の順で、各プログラムの元のUTF-8バイト列から求めたSHA-256を小文字16進文字列で格納した配列 |
| `inputs_sha256` | `[-1,0,6,7,8]` を空白・改行なしで符号化したバイト列のSHA-256 |
| `source_values`、`output_values` | 控除額7と8の順で、それぞれの5入力の結果を入れた二重配列。整数を真偽値や小数で代用できません |
| `control` | 9を引く別の実行記録。下記の6欄が必要 |

`control` には `deduction`、`inputs`、`source_sha256`、`output_sha256`、`source_values`、`output_values` が必要です。控除額は9、入力は `[-1073741824,-1,0,8,9,10,1073741824]` の順です。各実行結果はこの7入力に対する一次元配列です。対照のプログラムを含め、元の入力とPL/SQLからの生成結果を組み立てて読み直します。指紋、金額、入力、結果、処理系表記、必須欄と余分な欄を検査します。

## 結果

`original_counts` と `original_sha256` は元の表です。`changes` は変化した組合せと変更前後の記号、`if_accepted` は記録を仮に使った場合の表です。`paired` はこの控除処理で両側の記録がそろう方向です。SASの行選択など、別の処理が確認できたことにはなりません。

`conditional` は真、`approved`、`verified_origin`、`publication_updated` は偽です。照合対象や元の記録が不足していれば出力前に停止します。使用したファイルや処理系の管理、第三者の再試験は別に必要です。

## SASの公開バッチ記録に対する試験

`bledc measure receipts --sas-log LOG SCHEMA VALUES` はそれぞれ1 MiBまでのUTF-8ファイルを読みます。版、正常終了の行、数値型のNET列、整数値が各1件必要です。SASのエラー行がある場合は失敗します。版、観測値、手元での判定状態を表示します。出力先を指定する機能はなく、製品の実行系を起動したり証明用の記録を発行したりしません。`bled-dev test --only data` で正常例と拒否を確認します。

`bled-dev test --only data` は8形式・64方向の合成データを使い、記録なし、1形式だけ、2形式の場合を照合します。`bled-dev run selftest receipts` は8通りの追加記録と117件の拒否を検査します。別の `bled-dev run dev receipt-tables` は82形式の表を追加記録の前後で日英各1通ずつメモリー上で作り、4通すべての6,724方向を読み戻します。対象の68方向以外が変わらず、見出しの破損を検出することも確認します。合成した入力と表は公開せず、外部処理系の実行結果として数えません。
