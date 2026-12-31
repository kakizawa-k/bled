# ローカルで試験を組む

[English](measure.md) · [使い方](../README.ja.md)

試験用のコピーを新しいフォルダーに作り、記録はその外に置きます。対象は公開用の既知の入力に限定してください。未公開の試験群や鍵、運用中の保管先に向ける機能はありません。

```powershell
.\bin\bledc.exe measure init trial --lang ja --example
.\bin\bledc.exe measure freeze trial
.\bin\bledc.exe measure freeze trial --check
.\bin\bledc.exe measure run trial --seed 1 --out first.json
.\bin\bledc.exe measure run trial --seed 2 --out second.json
.\bin\bledc.exe measure compare first.json second.json
.\bin\bledc.exe measure mutants trial
.\bin\bledc.exe measure selftest
```

この例は `fixture.txt` の形式と全文、安定整列を調べます。種を二つ使っても実施者が同じなら自己試験です。プログラムは常に `independently_verified` を偽とし、承認を判定しません。旧 Python 版を導入する必要はありません。

## 基準と実行

`init` は新しいディレクトリに `INSTRUCTIONS.md`、`LINES.md`、`notes.md`、`HANDOFF.md`、`checks.json`、`mutations.json`、`fixture.txt` を作ります。`--example` を省くと L1〜L3 は未実装のままで失敗します。試験前に基準・前提を記入し、同じ番号を計画に用いてください。

```json
{
  "version": 1,
  "lines": [
    {"name":"P0","place":"fixture","check":"exists","file":"fixture.txt","require":true},
    {"name":"L1","place":"format","check":"pattern","file":"fixture.txt","value":"^item-[0-9]{3}$"},
    {"name":"L2","place":"content","check":"equal","file":"fixture.txt","value":"item-108\n"},
    {"name":"L3","place":"sort","check":"sort","slow":true}
  ]
}
```

- 条件は最大1,024行。`name` は一意、`place` は失敗時の集計先です。`require` が真の前提は最初に並べ、必ず実行対象にします。失敗後は残りも失敗扱いです。
- `exists` は通常のファイル、`equal` は改行も含む全文の一致、`contains` と `absent` は文字列の有無、`pattern` は該当行の有無、`sha256` はファイルの全バイトの指紋を検査します。`same` は `other` に指定した別のファイルと全バイトを比較します。`sort` は指定の種で96個の値を作り、順序、安定性と個数を検査します。`pending` は必ず失敗します。
- `--seed` は0〜99,999,999の整数で、既定値は1です。種を使う組み込み試験は `sort` です。`--quick` は `slow` の項目を省き、`--only L1,L2` は先頭が指定と一致する番号を選びます。いずれも部分実行です。該当する試験がゼロなら成功しません。
- 入力の相対名は `/` で区切ります。親への移動、リンクと秘密ファイル用の名前は拒否します。ファイルは1件32 MiB、合計64 MiB、試験中の参照は計128 MiBまで。プラン内の文やファイルの内容はプログラムとして実行しません。

## 記録と変更検出

`freeze` は対象ファイルの相対名と SHA-256 をソートし、Bled の旧形式に合わせた全体の指紋を新規の `FROZEN.json` に保存します。日時は読み取らず `frozen_at` は `null` です。保存したときの `total` を別に保管し、`--check --expect 値` を使えば一覧自体が差し替わった場合も照合できます。保管した値を信頼できることが前提です。署名は行いません。

テキストは CRLF を LF にそろえ、バイナリは全バイトを使います。旧版の7種類 `py json sql md txt toml sh` に `bled blib blexasm blg cmake cpp c hpp h bto blex blx4 wasm bin exe` と `NOTICE LICENSE` を加えました。`--legacy` は旧7種類を使用し、照合にも同じ指定が要ります。`.git __pycache__ .pytest_cache node_modules` は省きます。指定外の種類は範囲外です。

`compare` は旧版の既定形式と本版の記録を読み、番号別の判定と欠落を比較します。本文と実際の種は出力しません。判定差・種の重複・部分実行は終了値1、無効な入力や集計の矛盾、同じ番号の重複は2です。両者が同じ失敗を記録したときは一致し得ます。その場合 `no_failures` は偽です。

`mutants` は `mutations.json` の `file` を読み、各 `rules` の `[規則名, 元の文字列, 変更後]` につき一致箇所を一度に1つだけ置換します。最大1 MiB の入力、128規則、計1,024通りです。元の試験が失敗する場合は開始しません。検出できなかった変更を `survivors`、一度も使われなかった規則を `unused` とし、いずれかがあれば終了値1です。元ファイルには書き込みません。`selftest` は検査側から条件を1つ除いたときに見逃しが出ることも確かめます。

## 試験の割り振りと資源の見積もり

```powershell
.\bin\bledc.exe measure split ids.json --seed 42 --out groups.json
.\bin\bledc.exe measure memory --now
.\bin\bledc.exe measure memory sample.json --warn-gb 4
.\bin\bledc.exe measure ports workers.json --out allocation.json
```

`ids.json` には公開用の架空の識別子と任意の分類を与えます。内容やファイルの場所は要りません。

```json
{"items":["a","b","c","d","e","f"],"strata":{"a":"x","b":"x","c":"x","d":"y","e":"y","f":"y"}}
```

`split` は重複する文字列IDを除き、順序をそろえ、各分類の中で並べ替えます。比率は6対2対2、後ろ2群の件数は分類ごとに最も近い整数に丸めます。1から50,000項目、種は0から99,999,999の整数です。旧版の整数種と同じ振り分けになるように MT19937 と整数の選択を Bled で実装し、交換順には Blood の `std/rand.blood` を利用しました。秘密を作る乱数には使えません。出力は新規ファイルに限り、画面には各群の件数のみを含む要約を出します。既存の非公開群を開く処理、封印の使用を記録する処理、再分割の強制はありません。

`sample.json` は利用可能な物理メモリ、コミットの余裕（不明なら `null`）、警告の有無、入力文字列またはバイト数を表します。単位は GiB です。

```json
{"avail_gb":6,"commit_free_gb":11,"pressure_flag":false,"limit_bytes":16,"inputs":["日本語",12]}
```

空きがしきい値未満、またはコミットの余裕がしきい値の2倍未満なら `pressed` が真です。目印か警告がある場合や、UTF-8 の入力が1件でも上限を超えた場合は終了値1です。`--now` は OS の値と作業フォルダーの `PRESSURE` の有無を一度読みます。独自のフラグを使う場合は `--flag パス` で渡します。監視の常駐、目印の書換え、プロセスの起動やメモリ制限の適用は行いません。子の実行制限は別途必要です。

`workers.json` の `owners` は登録済みの割当て、`busy` は観測済みの使用中ポートです。`release` の後に `take` を順に処理します。上の例のコマンドで使うファイルの内容は次のとおりです。

```json
{"low":45000,"high":45010,"busy":[45000],"owners":{"A":45000},"release":[],"take":["B","A","B"]}
```

最初の B は45001、A は45002になり、2回目の B は45001を使います。計画時点の計算に限ります。OS の空きポートの探索、予約、バインド、共有台帳のロックや更新は行いません。

## Bledで試験ひな型を作る

```text
bledc measure init experiment --lang ja --bled --example
bledc bto test experiment/run_checks.bled
bledc measure freeze experiment
bledc measure run experiment --bled --seed 111 --out first.json
bledc measure run experiment --bled --seed 112 --out second.json
bledc measure compare first.json second.json
bledc measure mutants experiment --bled
```

`--example` を外すと5ファイルのひな型を生成します。公開できる試験データを用意し、未実装行を編集してから固定します。生成した `test_structure` が検査するのは形式だけです。測定時はソースを手元で翻訳し、`measure_plan()` が返す `checks` と `mutations` のリテラルだけを読みます。上記と同じ形式です。この関数内の分岐、組み込み処理、ループ、呼び出しは拒否し、`main` やテスト関数は測定中に実行しません。ソースは1 MiB、計画は10万命令までです。結果は固定範囲の外に書き、JSON版の計画と混在させないでください。

`--only` を指定しても F1 の固定確認は必須です。未固定・変更済みは失敗し、F1 の失敗や固定値の相違があれば一致と判定しません。固定記録の差し替えを検出するには最初の指紋を別に保管し、run と mutants に `--expect TOTAL` を渡します。種を別の数値にした自己試験も申告です。秘密の種の選定、外部プローブの実行、第三者検証は行いません。

## 旧測定器で使っていた安定ソートの試験

`bled-dev measure selftest --sort --seed 11 --out Sort11.json` で、Bledのマージソートを独立した組み込みの並べ替えと照合します。別のシードでも実行し、同じシードで記録を再計算する場合は `--out` を `--compare` に替えます。`--quick` は大きい入力のS6を省き、記録に省略を明示します。`--equivalent` は分割位置を切り上げた版でS6を実行します。

S1からS5は順序、個数、等しいキーの順序、入力の変更と参照の共有、端の値の計660例です。元の実装に12種類の変更を1つずつ加えます。分割位置の切り上げについては、キー3種類・長さ0～5の全364例も検査します。S6では長さ0～299の3,000例を実行します。検査器の変更9種類はS1～S5で正しい対象と既知の不具合7種類に照らします。検出できなかった検査器の変更も `survivors` に残します。外部の処理系や既存の非公開群は使用しません。
`bled-dev measure selftest --controls` は内容変更・追加・欠落、100個の合成IDの60/20/20分割、実行を省略した判定と失敗した前提条件、並べ替えの安定性だけが異なる2つの記録と同一シードの検出を試します。繰り返しの読み出しの拒否は合成したメモリー上の例だけです。既存の非公開群やファイルを開きません。比較はS1～S5を使用しS6は省略扱いです。`--out Checks.json` または `--compare Checks.json` を追加できます。
`isolated` は検査器を1つずつ単独で試す9件です。例えば、同じキーの2要素を逆順にしても、長さだけで判定する変更版は見逃します。元の検査器・変更版・元の検査器の順に結果を比べます。既知の7種類の不具合を使った集計と単独試験は分けて表示します。`bled-dev test --only measure` にも単独試験と `--controls` の検査が含まれます。
## 実際の子プロセスで制限を確認する

`bled-dev measure selftest --limits` を開発キットのルートで実行します。固定したBledの試験だけを起動します。上限を200 MiBに下げ、30 MiBを保持できること、300 MiBを保持しようとするとメモリー割り当てに失敗することを確認します。次に計算を1.5秒で止めて終了値124を確認し、再び30 MiBを確保します。開始時の出力と終了値、診断も照合します。別の失敗は合格になりません。公開データや任意のプログラムは入力できません。実行前に `PRESSURE` があれば中止します。

`bled-dev measure selftest --lifetime` は試験が直接起動した子に限って、起動時の引数と子からの返信を照合します。異なる識別子での要求を拒否した後も同じ子が動作していることを確認し、本来の識別子で停止します。Windowsは同じジョブ内の子の終了値、Linuxは回収前の同じ子の終了理由を検査します。最後に別の固定した入力で30 MiBの確保を確認します。外部からプロセス番号やプログラム名を指定する機能はありません。

## 旧計測器の自己試験をまとめて実行する

開発キットのルートから実行します。処理の速さによって数分かかります。

~~~text
bled-dev measure selftest --all --seed 4087544 --out Run.json
bled-dev measure selftest --all --seed 4087544 --compare Run.json
~~~

1. `--limits` と `--lifetime` で合計6回、実際の子プロセスを起動します。
2. 専用コンパイラーがシード11と指定したシードで、それぞれS1～S6と故障試験を実行します。指定できるのは11を除く0～99999999の整数です。自分で選んだシードは自己試験です。
3. 切り上げる変更についてもシード11でS6まで実行し、入力と結果の要約を照合します。並べ替えの正しさは各回の全要素で確認します。`--controls` の追加、欠落、重複読み出し等の試験も含みます。
4. 出力を省略すると標準出力に1行のJSONを返します。`--out` は新規作成に限ります。`--compare` は計算をやり直し、結果の全バイトを比較します。子での別の異常終了や入力の使い回しは成功になりません。

`bledc measure selftest --pair --seed 4087544` は手順2と3だけを実行します。この出力には実プロセスの制限や終了の判定は含まれません。旧Python実装の非公開データや他のプロセスを利用しません。件数が一致しても旧Pythonと同じ疑似乱数列を使ったことにはなりません。

## 新しく分けた公開IDの使用を記録する

手元の公開IDだけで試せます。各評価を独立にするための作業記録です。フォルダーを読める人は元のIDや振り分けを確認できます。アクセス権の管理、秘密情報の保護、複製や削除を防ぐ仕組みは含みません。従来の `split` 出力や非公開の評価記録はこの形式で扱いません。

~~~text
bled-dev measure selftest --files Trials
bled-dev measure selftest --check-files Trials
~~~

`--files` は専用の新規フォルダー内に合成ID 100件の振り分けを作り、最終群の使用を1回だけ記録します。同じフォルダーでの再使用や作成のやり直しなど6件の拒否を確認します。`--check-files` は既に作成した合成例を読み取り専用で検査します。

自分の公開IDを使う場合は、`split` と同じ `items` と任意の `strata` を指定します。各群は1件以上で、出力は改行を含めて各1 MiB以内です。表示される `sha256` を手元に保存し、以下の `HEX` に指定します。

~~~text
bled-dev measure groups prepare public.json --seed 11 --out Groups
bled-dev measure groups check Groups --sha256 HEX
bled-dev measure groups show Groups seen --sha256 HEX
bled-dev measure groups show Groups blind --sha256 HEX
~~~

開発中に使うのは `seen` です。判定条件を固定した後で `blind` を確認します。**最終群を本当に使う時だけ** `bled-dev measure groups consume Groups --sha256 HEX --by local-test` を実行します。`--by` は個人情報を含まない公開用の識別子です。英字、数字、ハイフン、下線で1～64文字を指定してください。

`groups.json` は変更しません。使用記録 `used.json` を新規作成し、書き戻しを照合してから最終群を表示します。時刻は取得せず `at` は `null` です。途中で停止しファイルが書きかけでも、同じフォルダーでの再使用を拒否します。記録の強制上書きはありません。
