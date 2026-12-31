# 特定の入力をどの言語へ変換できるか調べる

[English](translation-matrix.md) · [他言語へ変換](translation.ja.md) · [82種の入力試験](reproduction.ja.md) · [目次](../README.ja.md)

配布フォルダーで実行します。`bledc` の位置は Windows では `.\bin\bledc.exe`、Linux では `./bin/bledc` です。例の `matrix.json` には未使用の名前を選びます。

~~~text
bledc measure translations tests --out matrix.json
bledc measure support matrix.json --from javascript --to sql
bledc measure support matrix.json --case 1
bledc measure support matrix.json --to sql --out sql.json
bledc measure translations tests --compare matrix.json
~~~

最初の命令で577件の断片をBledのパーサーが読み、82種の出力先すべてに対して変換を試みます。既存の試験用データと比較し、生成先、引数、出力の本文、非対応という結果をまとめて記録します。入力した断片や出力コードは実行しません。

| 1からの番号 | 入力 | 生成あり | 未対応 |
|---|---|---:|---:|
| 1–164 | 82種に対する2つの公開例 | 7,446 | 6,002 |
| 165–488 | 追加の計算例 | 12,663 | 13,905 |
| 489–577 | 値、演算子、項目名などを変更した例 | 2,370 | 4,928 |
| 合計 | 577例 × 82種 | 22,479 | 24,835 |

例えばJavaScript入力24例のうち、SQLへ出力するのは21例で、3例には対応していません。`details` にある `case` は上の番号、`emitted_to` は出力がある言語、`unsupported` は対応しない言語です。`--from` と `--to` には `bledc translate list` の識別子を使います。`--case` で番号を指定すると1つの例について、対応する言語と対応しない言語を一覧できます。出力1件の有無から、その言語全体の対応可否や外部処理系での動作は判断できません。

## 再現と保存形式

`measure translations` が照合する基準は [translation-reference.json](../tests/translation-reference.json) にあります。旧版の出力関数へ事前に決めた計算内容を渡した結果で、JSONキーを整列し、末尾にLFを1つ付けて指紋を求めました。入力の指紋も別に確認します。追加の変更89件は開発版の `tools/translation-variants.bled` で作り直せます。検査用の期待値はコンパイラーに組み込みません。

`bled.translation-matrix/1` の `rows` は入力の順、`targets` は識別子の昇順です。両方の添字を0から始め、`入力番号 × 82 + 出力先番号` の順に、出力のある組の連続した区間を `runs` に保存します。各整数の下位16ビットが開始位置、上位16ビットが区間の長さから1を引いた値です。Bloodの [区間の6関数](../src/translation_runs.bled) をBledの制限に合わせて使っています。Roaringとの交換形式は提供しません。

`measure support` は区間の順序、範囲、重複、件数、指紋を確認して検索します。報告書の指紋は書き間違いを見つけるためのものです。作成者や発行元の保証はありません。計算をやり直す場合は `measure translations` と `--compare` を使います。基準と一致すれば終了コード0、各群の実測が基準と違えば1、壊れた入力、保存済みの比較先との相違、出力先の重複は2です。

## 別の環境で実行された7種の公開記録

~~~text
bledc measure recordings tests --out records.json
~~~

公開版の通常の結果は75種の外部参照、5種の環境不足、2種の参照なしです。別の記録にある7種について、対象と順序、変更前後のソースの指紋、計算内容、Bledが実際に得た66個の値と記録を比較します。別環境の報告はDAXとCUDAの2種で一致、ApexとSASが環境不足、RPGとPL/Iは参照なし、VBAは2入力とも実行拒否です。今回の外部実行は0件です。古い報告と現在のBledを照合した自己試験です。出典は [NOTICE](../NOTICE) にあります。
