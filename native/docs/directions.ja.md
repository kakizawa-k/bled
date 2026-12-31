# 基本例を変換し、過去の実行記録と照合する

[English](directions.md) · [個別のコード生成](translation-matrix.ja.md) · [82形式の入力](reproduction.ja.md) · [目次](../README.ja.md)

この検査で扱うのは、各形式の最初の例と値を1つ変えた例です。82種類の入力に対し、出力先を82種類すべて試します。生成先の実行環境を起動せず、公開された実行記録と新しく生成したコードを照合します。特定の例での一致は、同じ言語の他のプログラムにも使えるという意味ではありません。

## 配布フォルダーで試す

Windows では `bledc` を `.\bin\bledc.exe`、Linux では `./bin/bledc` に置き換えます。

~~~text
bledc measure directions tests --from javascript --to sql
bledc measure directions tests --from plsql --to sas
bledc measure directions tests --from rpg
bledc measure directions tests --to python
bledc measure directions tests --out directions.json
bledc measure directions tests --compare directions.json
~~~

先頭の例は JavaScript の整数しきい値の判定を SQL に変換し、入力と出力の実行記録との一致を調べます。2番目の例では PL/SQL の減算を SAS に変換し、Bled で再入力します。SAS で計算したという記録はありません。`--out` には未使用のファイル名を指定し、再度の検査で内容が完全に同じかを `--compare` で調べます。

## 基本例での内訳

| 記号 | 過去の実行記録と今回の照合 | 方向数 |
| --- | --- | ---: |
| ✓ | 入力と出力の記録が両方あり、今回の計算値とも一致 | 3,457 |
| S | 入力側の実行を確認できず、出力側の記録と一致 | 172 |
| T | 入力側の記録と一致し、出力側の実行は未確認 | 85 |
| B | コードを生成したが入力・出力の実行記録がともに不足 | 9 |
| – | この基本例の出力に未対応 | 3,001 |
| 合計 | 82 × 82 | 6,724 |

生成できた3,723方向は変更前と変更後を各1本、合計7,446本です。記号Tには、RPG・PL/I・SASの減算を再読できた9方向が含まれます。`reimport_only` が真の場合はこの再読に該当します。再読ではオペランド7と8、観測値、生成されたコードの指紋を照合します。

## 表を再計算する手順

- `reproduction.json`、`observations.inputs.json`、`observations.expected.json` の組から、164件の入力を構文解析して768個の値を計算します。2通りの入力で値が変わらない場合はここで停止します。
- `layer3-evidence.json` で順番、入力の指紋、観測値、記録の出所を検査します。実行に必要な環境がなかった場合と比較対象がなかった場合には診断を確認します。
- `layer3-domain-evidence.json` の68件、`layer3-pattern-evidence.json` と `layer3-workstation-pattern-evidence.json` の計356件を出力に突き合わせます。6方向は2つの試験区分に登場します。両方とも調べ、集計は1方向とします。未使用・重複・欠落や観測値の相違は拒否します。
- `base` には従来の基本例と用途別68件を入れ、`cells` にはパターンと再読結果も加えます。`routes` は比較根拠、`program_pairs_sha256` は入力元と出力先の組に2本の指紋を付けた列の指紋です。`--from` と `--to` は照合後に表示を絞り込みます。

この表は各形式の基本例だけを扱います。別のプログラムでも試した旧版の最終集計とは範囲が異なります。公開記録は読み取り専用の比較資料です。これらの出所を暗号学的に証明したり、第三者の検証や本番承認を行ったりする手順は含みません。

## 公開された実行結果を別の手順で照合する

キット直下で `bled-dev run dev records --out 照合.json` を実行します。`--compare 照合.json` で再計算します。`--self` は内蔵の対照だけを検査します。公開記録や入力の出所を認証する機能はありません。

`--input FILE.json` で個別の入力を使えます。`kind` は `cell` または `rung`、`source` は最大65,536バイトの文字列、`inputs` は2,048件以下のリストです。表はXSLT 1.0のルートのテンプレートが持つ固定の table、tr、colspan を持つ td と限られた文字装飾だけを読みます。入力は行と列を0から数えた組です。範囲を超えたセルには null を返します。動的な命令は拒否します。

接点は公開例と同じ書式で Start または Enable を返すCの式に限ります。各入力はブール値の Start と Enable からなるリストです。`stream` を付けると観測した0か1の行と計算結果を照合します。空のバッチと順序を保ち、余分な行、足りない行、違う値を拒否します。どちらも外部処理系を起動しません。

`posting-round` と `currency-total` は公開例のCOBOL式の符号付き丸め、ABAP式の通貨別合計を扱います。式は `tests/layer3-banking-examples.json` の2形式です。整数の率は1～100、金額は最小通貨単位で絶対値1,000万以下、各明細は大文字3字の通貨コードと金額の組です。入力は128件まで、集計は各128行までです。`stream` には1件1行の符号付き整数を指定できます。両処理系の検査用コードをメモリー内で組み立て、SHA-256を返します。これは形式と入出力の照合で、外部処理系のコンパイルや再実行は含みません。

## ビルド設定の過去の記録

`dev records` はGNU Make向け4形式の出力を生成し直し、公開済みの実行記録と照合します。現在の環境変数もMakefileも読みません。`--input FILE.json` の `kind` に `make-variable` を指定すると、`source` が1行の固定文字列の宣言（例 `WORKERS := 7`）か空の入力で、`inputs` に変数名の配列を渡せます。空文字列と未定義を区別します。`captures` には名前ごとにBLED_BEFORE、BLED_AFTER、BLED_VALUEを1回ずつ含む記録を渡せます。

`make-predicate`、`make-fee`、`make-echo-if` は `source` の代わりに `settings` で演算子 `op`（> または >=）、しきい値 `n`、料金の場合は `yes` と `no` を指定します。入力は0～2,147,483,647の整数か10桁以内の数字列、最大128個です。`captures` は各値に対応する `RESULT=[...]` を渡します。実際のGNU Make実行とその起動環境の試験は含みません。

## 組込み向けの出力

`register-field`、`ring-next`、`decode-u16` は `tests/layer3-embedded-examples.json` のC、C++、Rustの式を使います。5ビットの取出し位置は0～27、環状のマスクは1、3、7、15、31、63、127、255です。2バイトのデコードはビッグエンディアンとリトルエンディアンの両方に対応します。`stream` は1件1行の符号なし10進整数です。

x86、Arm、RISC-Vに出力した8命令以下の決まった形式を読み、結果を照合します。2バイトの入力はページ内の位置1と4094を想定し、それ以外の位置や範囲外の読み出しを拒否します。これはBledでの計算です。機械コードの実行、外部のコンパイラーやエミュレーターによる検査は含みません。

## 分位点と二階差分

`dev records --input FILE.json` で `sample-quantile` と `grid-curvature` を選べます。`source` は `tests/layer3-science-examples.json` にあるRとJuliaの式に対応します。分位点は0、25、50、75、100パーセント、間隔は1、2、4、8です。`inputs` には最大2,048行、各行は±100万以内で0.25単位の標本を128個まで渡せます。分位点に限り欠測値 `null` を除去し、すべて欠測か空なら `null` を返します。

`stream` には1行ごとにRの数値か `NA`、またはJuliaの配列を渡せます。`awk` には入力行に対応する出力文字列の配列を渡します。二階差分は1件ずつ改行で区切ります。標本が3個未満なら空文字列です。4分の1単位の整数による計算と浮動小数点計算を照合し、公開記録ではSQL・AWKの生成結果も照合します。R、Julia、SQLite、GNU awkの起動は行いません。

## 表やグラフの観測記録

`bled-dev run dev rows` は7種類の比較で生成結果と保存済みの値を照合します。`--self` は公開ファイルが不要な境界試験です。`--input FILE.json` で独自の条件を渡せます。

```json
{"kind":"graph-nodes","target":"ruby","settings":{"op":">=","n":7},"inputs":[[{"id":"B","amount":9},{"id":"A","amount":7}]],"stream":"[[\"A\",\"B\"]]"}
```

`kind` は `filter-rows`、`graph-nodes`、`bindings`、`select`、`awk`、`echo-if`、`outdated`。前の6種類はしきい値 `n` と比較 `op` を使います。`select` は `table`、`field`、`projection`、`awk` は1から数えた `fieldno` と `printno` も必要です。`outdated` の条件は `prerequisite` だけです。入力は128組まで、1組の行・三つ組・行文字列は256件までです。

対象には `ruby`、`php`、`perl`、`hcl`、`nix`、`python`、`javascript` を指定できます。`sql` は先頭3種類、`powershell` は `filter-rows` に対応します。任意の `stream` は保存した出力を文字列で指定します。通常は結果配列のJSONです。Terraformではさらに文字列としてJSONに格納し、SQLは各入力組に対する行の配列で1行は文字列1列とします。Bledが出力の型、順序、重複、値、生成コードの指紋を確認します。他言語やDBは起動しません。

### Luaの記録

`target` に `lua` を指定した場合、出力の `inputs` と任意の `stream` には従来の型付き形式を使います。`n`、`t`、`f` は欠測・真・偽、`i7:` は整数、`d0x1p+0:` は小数、`s3:山` は3バイトの文字列です。`a2:tf` は2要素の配列、`o1:s1:xi7:` は1項目の表です。配列は順序も照合します。表はキーの重複を拒否します。入力は深さ32、131,072バイトまでです。保存された値の型と符号を照合し、文字列に含まれるコードは実行しません。

## 桁数、丸め、処理範囲

`bled-dev run dev amounts` は公開記録24例を照合します。`--self` は境界値と誤りの検出だけを確認します。`--input FILE.json` では、次の例のように比較条件と出力を渡せます。`stream` は任意です。

```json
{"kind":"decimal-fit","target":"ruby","settings":{"digits":3,"scale":3},"inputs":["0","-0.999","1"],"stream":"[true,true,false]"}
```

`decimal-fit` は整数部の桁数が0になる場合も含めて精度18までを扱い、`rounded` は丸めで桁が増える場合も検査します。金額の入力は文字列で、負の値は `decimal-fit` に限ります。`fee` はしきい値と料金、`block-store` と `grid-store` は書込み範囲、`quantum` は公開例にある添字の上限を調べます。`target` は `javascript`、丸めと添字以外は `python`、`decimal-fit` には `ruby` と `php` も選べます。対象言語は生成コードの照合にだけ使い、外部処理系は起動しません。

### 数値を一つずつ比べる

`bled-dev run dev scalar --out scalar.json` は8種類の演算について、33言語にわたる206通りの生成コードのハッシュと観測値を、変更前後の公開記録412件と照合します。`--self` は境界と誤った結果だけを試験します。`--input request.json` は次のような入力を受け付けます。

```json
{"kind":"derivative","target":"rust","settings":{"n":3},"inputs":[0.1,2],"stream":"0.30000000000000004\n6.0\n"}
```

`stream` は省略できます。通常は入力ごとに1行の観測値を検査します。BashとCMakeでは `BLED_INTEGER=` または `BLED_BOOLEAN=` が必要で、CMakeの行頭にはさらに `-- ` が付きます。両者とT-SQL・Power Query・Modelicaの整数と真偽値は最大128件、Swift・TypeScript・HDLは256件、Modelicaの電圧は32件、その他は4,096件です。実数は有限な範囲に限り、整数と等しい実数の出力を整数に正規化します。真偽値と整数は区別します。生成先のプログラムは動かさないため、実際の呼出し規約やコンパイラーの動作は検証しません。

レジスタの記録は符号なし32ビットのJSON配列、HDLは `BLED_SCALAR=` 付きの出力、XSLTは `<result type="integer">2</result>` のような正規形に限ります。SQLの真偽値は0または1、XPathの数値は `2.0` のように実数で記録します。Power Queryは `Status` と `Output` のある1件の配列です。Modelicaの電流は16分の1単位で±1,024までの電圧に対して、`voltage[1]`、`positive[1]`、`negative[1]` から順に各端子を記したCSVで照合します。総量は131,072バイトまでです。

### XML、設定、表、ベクトル

`bled-dev run dev markup --out records.json` で、10種類の演算と出力先を組み合わせた26通りを変更前後で照合します。外部の言語処理系やGPUは起動しません。`--input input.json` では、例えば次を検査できます。

```json
{"kind":"nodes","target":"php","settings":{"root":"doc","child":"row","field":"qty","n":7,"op":">="},"inputs":["<doc><row qty=' 007 '> <text>東京</text> </row></doc>"],"stream":"[[\" 東京 \"]]"}
```

XMLは直下の要素、属性の符号付き10進整数、空要素と空白を含む子孫の本文を調べます。DTDを拒否します。異なる名前空間の同名要素は選択しません。`variable` は文字列、`attribute` は整数、未定義の項目はどちらも `null` です。`position` と `pixel` はベクトル要素を四つずつ比較し、`javascript` では整数の数値表現も受け付けます。`stream` は省略できます。設定の検索は128件、32,768バイトまで、その他の入力は4,096件、131,072バイトまでです。展開は65,536ベクトル、結果は1 MiBまでです。

### しきい値の比較

`bled-dev run dev predicates` で 31 出力先・32 通りの判定に対し、保存した入力、厳密な真偽値、順序、生成ソースのハッシュを 2 条件で照合します。`--self` は既知の誤りも含む内部検査だけを実行します。`--input case.json` は次のように入力します。

```json
{"kind":"predicate","target":"plpgsql","settings":{"n":9,"op":">"},"inputs":[9,10],"stream":"boolean|f\nboolean|t\n"}
```

`stream` を省くと Bled の計算だけを返します。JSON 配列の観測値は文字列内の JSON として渡します。CSS は一致値と不透明度の文字列の組、GLSL・HLSL は整数4成分、SPARQL は `type` が `ASK` の `askAnswer`、Cypher は `matched` 列です。GPU は追加の 1 作業グループを含む出力全語を指定します。`inputs` は非負の32ビット符号付き整数で、CSS の `bounded-predicate` は −16～15 です。入力上限は HDL が512件、機械語・GPU・描画・SQL・XPath・AWK が4,096件、その他は128件です。生成物や他処理系は実行しません。外部処理系での再現性はこの結果から判断できません。

### 公開記録の不一致検出

`bled-dev limit 120 4096 dev evidence --out evidence.json` は、82言語の一次記録と追加の入力を再計算し、試験中に記録の1項目ずつを変更します。判定式の `>` と `>=`、使えない変換先、出力を生成しても実行記録のない Apex、結果の逆順、入力や構文のハッシュ、処理系名の欠落などを確かめます。実際の比較に使う関数で、意図した理由で拒否された場合にだけ記録します。`--compare evidence.json` は再実行して比較します。公開ファイルは書き換えません。外部ツールは起動せず、Python 向けの式の動作も Bled の観測器で比較します。

### Apex・RPG・PL/I 向け試験の準備

`bled-dev run dev vendor all --out probes` は公開試験の2種類の入力から `original` と `changed` の組を3言語分生成します。`all` の代わりに `apex`、`rpg`、`pli` を指定するとその1組を作ります。既定の改行は LF です。従来の Windows 版の改行を使う場合は `--crlf` を加えます。`--compare probes` は再生成して全ファイルと内容を比較します。`--self` はファイルを作らず、演算、桁の制約、変更検出を試します。処理系への送信や実行は行いません。

### 命令・回路・描画などの観測

`bled-dev run dev devices` は公開例22種類・変更前後44入力の計136値を再計算します。`--input case.json` を使う場合は、例えば次の内容を渡します。

```json
{"language":"arm","source":"add w0, w1, #7","inputs":[{"w1":4294967295}],"encoding":[32,28,0,17],"stream":"[6]"}
```

`encoding` は公開例に使う1命令のリトルエンディアンのバイト列です。x86・Arm・RISC-V にだけ使えます。`stream` を省くと計算結果だけを返します。標準の記録はJSON配列を文字列にしたものです。TLA+ は真偽値の組、Alloy は `SAT=` の行、ラダーと ST は0か1の行、Verilog-AMS は電圧と電源側電流の組、Modelica は先頭の導関数を含む CSV 文字列の配列です。Bled内での限られたモデルと記録の照合です。実機や各処理系を使用しません。

### 82種類の公開入力をまとめて比較

`bled-dev run dev reference --out refs.json` は公開の82種類・164入力から768個の値を再計算し、全入力に誤った観測を1つずつ加えて比較器の拒否も確認します。`--compare refs.json` は結果を再生成して比較します。`historical` は元の記録の集計です。環境不足・実行拒否・参照実装なしはそのまま残ります。

```json
{"language":"javascript","source":"function free(amount) { return amount >= 7; }","inputs":[6,7,8],"stream":"0\n1\n1"}
```

この例を `probe.json` に保存して `bled-dev run dev reference --input probe.json` を実行します。`stream` は省略できます。真偽は原則0/1行、整数は10進の行、ABAP は `hit` と `end`、Apex と Power Query は状態を含む JSON、Make は終了値の配列を使います。外部の処理系を起動せず、旧試験に含まれる範囲の入力だけを扱います。
