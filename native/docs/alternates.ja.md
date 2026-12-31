# 追加例で確認できる変換方向

[基本の試験](directions.ja.md)は各言語につき1種類の例を調べます。別の処理を書いたときに増える変換先や、同じ変換方向で確認できた処理を調べるときは、展開したキットのルートで次を実行します。Windows では `bin/bledc.exe` を使います。

```sh
bin/bledc measure variants tests --out pairs.json
bin/bledc measure directions tests --all --out directions.json
bin/bledc measure directions tests --all --from javascript --to sql
bin/bledc measure directions tests --all --from rpg
bin/bledc measure directions tests --all --compare directions.json
```

`pairs.json` の `fixtures` は入力側の既存観測がある68組、`pending` は入力側の観測がない3組です。各組はオペランドを7と8に変えた2本です。これとは別に科学計算、組み込み、文書など6系列12組も読みます。入力のバイト列、構文木、観測用の入力値、返り値、生成した2本の出力を公開記録と照合します。出力側は言語、処理、試験入力、出力2本の指紋が一致する記録だけを使います。外部の実行環境は起動しません。

## 表の読み方

両側の実行記録が一致した方向は基本例で3,457、6系列を含めて3,460、追加の68組でさらに2,469増えて5,929です。最後の3組は未確認として扱います。母数は同じ言語への出力を含む82×82です。

| 記号 | 方向数 | その方向で確認できたこと |
| --- | ---: | --- |
| ✓ | 5,929 | 少なくとも1組で両側の記録が一致 |
| S | 280 | 入力側の実行記録が不足 |
| T | 220 | 出力側の実行記録が不足 |
| B | 13 | 両側の記録が不足 |
| – | 282 | 該当する出力組がない |

`confirmed_kinds` で記録が一致した処理を確認できます。例えば `javascript` から `sql` には `query-values` が含まれます。`non_predicate` は条件判定以外の処理も確認したかを示します。1,304方向が該当します。同じ組合せの別の処理や任意のプログラムまで保証する数ではありません。`source_status` に残る未確認の理由も確認してください。`--from`、`--to` は全表を検査したあとで表示を絞ります。付加的な `layer3-net-runtime` がある場合は、同梱記録の範囲を超えるため停止します。

## 構文の再現

```sh
bin/bledc ingest syntax tests verilog example.v --out tree.json
bin/bledc ingest syntax tests --batch inputs.json --out checked.json
```

`example.v` は `pairs.json` の最初の `sources[0]` をUTF-8で保存した例です。一括入力は `[{"language":"verilog","source":"…"}]` の形式で、`source` には実際の文字列を入れます。1件は256 KiB以下、合計1 MiB以下で1件から2,048件までです。

`tests/template-syntax.json` は54言語99書式に対する節の種類と葉の位置の規則です。葉はその場で入力から切り出します。過去の読み取り器が付けた `backend` 名は互換表示です。実行に Python、Tree-sitter や Lark は要りません。通常の `ingest read` は簡潔な Bled の木を返します。任意の構文を受け付けるパーサーの代替には使えません。出典と生成方法は [NOTICE](../NOTICE) にあります。
