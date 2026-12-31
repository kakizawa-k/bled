# 82種の公開データを調べる

[English](reproduction.md) · [入力の構文](input-units.ja.md) · [他言語への変換](translation.ja.md) · [別環境の記録と変換結果](translation-matrix.ja.md) · [目次](../README.ja.md)

次は配布フォルダーで実行します。Windows では `bledc` を `.\bin\bledc.exe` に、Linux では `./bin/bledc` に読み替えてください。ファイル名と出力先は空いているものを選びます。

~~~text
bledc measure languages tests --out report.json
bledc measure languages tests --case javascript
bledc measure vectors tests --compare tests
bledc measure vectors tests --out rebuilt
bledc measure languages rebuilt --compare report.json
~~~

`measure languages` は `reproduction.json` の各行から、印 `~` の場所だけを変えた2つのプログラムを読み取ります。`observations.inputs.json` と突き合わせ、両方の構文と `observations.expected.json` の引数・値を調べます。入力プログラムを実行することはありません。

- 13群、82種の入力形式にそれぞれ変更前と変更後があり、164入力、計算の種類は33、調べる値は合計768個です。`--case` を使っても全件の対応関係は先に調べます。
- 同じ入力から再び読み取った構文が一致するか、保存した構文を復元できるかを確認します。2つの構文に差が1か所だけあり、その位置の変更前後の値が指定どおりかを見ます。古い構文と新しい構文を入れ替える試験と、構文を空にする試験も行います。
- 指定の位置に目的の演算対象があって、反対側の値では通らないことを調べます。Pythonの例は処理の手順、ラダー図は接点、線の接続と出力も確認します。計算された値が正しくても構文の位置が違えば不一致です。

出力 `bled.public-profiles/1` の `different` は不一致の識別子、`details` の `difference` は変更箇所です。`matched_sources` と `matched_values` は別の集計です。正常終了は0、検査結果の不一致は1、入力の矛盾、存在する出力先、保存済み報告との相違は2です。

## 試験用データを再生成する

`measure vectors` は `reproduction.json`（旧版では `layer1_cases.json`）と `layer2-results.json` から試験用の3ファイルを作り直します。保存済みのBledの値、外部の参照値がある場合はその値、全件の内訳を照合してから新しいフォルダーを作ります。`--compare` はJSONのキーの順序と整形を除いて型・値・配列の順序を調べます。出力した3ファイルは `measure languages` の入力に使えます。再生成には元の公開記録も必要です。

旧記録で外部処理系との照合結果があるのは75種です。Apex、VBA、SAS、DAX、CUDAは環境不足、RPGとPL/Iは外部参照がありません。ここで外部処理系を起動することはありません。特定の例と変更を扱えることだけを示し、各言語全体の互換性や第三者による検証を表しません。

開発用の `language_checks` 試験では、別のBledプログラム `tools/reproduction-vectors.bled` で33種の計算例を再構成して照合します。この試験用コードと期待値は配布コンパイラーに組み込みません。出典は [NOTICE](../NOTICE) にあります。
