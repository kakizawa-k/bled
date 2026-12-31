# 読み込んだ処理を別の言語へ出力する

[English](translation.md) · [使い方](../README.ja.md) · [断片の読取り](grammars.ja.md) · [出力先の定義](../library/targets.json)

配布フォルダーで次のコマンドを実行すると、金額が100以上かを判定する JavaScript の関数を、同じ比較を行う SQL の断片に変換できます。入力コードや出力したテキストを実行する工程はありません。

```powershell
.\bin\bledc.exe translate list
.\bin\bledc.exe translate javascript tests\fee.js.txt --targets
.\bin\bledc.exe translate javascript tests\fee.js.txt --to sql --out fee.sql.txt
Get-Content -Encoding utf8 -LiteralPath .\fee.sql.txt
```

出力は `SELECT :amount >= 100;` と改行です。各書出し先にはまだ存在しないファイルを指定します。指定の変換が未対応の場合は終了コード2で停止します。VM 版でも、先頭の実行ファイルを `.\bin\bledvm.exe .\bin\bledc.bto` に替えて実行できます。

## 入出力の条件

- `list` は82種類の出力先の全体です。`--targets` は、指定したソースの処理内容と引数から生成できるものだけを返します。例えば比較に必要な整数の範囲、比較演算子、入出力の変数、桁数が影響します。
- `ingest` が入力を読み、`observe` と同じ規則で意味と引数を取り出します。基本の33種類に、通貨ごとの集計、端数処理、分位点、曲率、バイト順、レジスターの一部分の抽出など10種類を加えました。[追加の入力規則](../library/patterns.json) は54言語の99種類です。`bled-pattern` の木は規定の前後の文字列と、型と範囲を検査した引数から作ります。CRLF と LF、末尾の改行1つを許します。自由な空白や同じ意味の別の表現をすべて読めるわけではありません。
- `src/target_order.bled` の順番で個別の出力方法を選び、条件が合わない場合は既定の書式か限定された別の表現を試します。言語まるごとの相互変換、実行環境や型の等価性の保証はありません。Python を出力先に選ぶ場合も、処理するのは Bled です。
- データベース接続、シェルや外部処理系、実機の制御は使いません。出力された断片は、可動機器や実データを使う環境に送らず、引数や実行条件を先に確認してください。

## 複数の入力をまとめる

```json
[
  {"language":"javascript","source":"function free(amount) { return amount >= 100; }","targets":["sql","xslt"]},
  {"language":"cmake","source":"set(WORKERS 8)","targets":["ruby","perl"]}
]
```

`translate --batch 入力.json --out 結果.json` は入力順で `language`、`kind`、`args`、`outputs` を書き出します。`targets` を省略すると82種類を調べます。既知でも条件を満たさない出力先は `outputs` に入りません。未知・重複した出力先や不正なソースはバッチ全体のエラーになり、部分出力を残しません。1〜256件、入力合計2 MiB、ソース1件256 KiBまで。結果は約16 MiBまでです。

## 試験で比較しているもの

CTest の `translations` は [基本例164件](../tests/translation.inputs.json)、[追加180件](../tests/patterns1.inputs.json)、[追加144件](../tests/patterns2.inputs.json) を単体版と VM 版で比較します。対照側では事前に決めた意味・引数を旧 Bled の出力関数に渡し、出力先の有無と文字列を含む JSON のハッシュを記録しました。488件×82出力先で、出力あり20,109通り、非対応19,907通りです。別途、[追加の24例](../tests/collections.inputs.json) の計190個の観測値を比較します。外部パーサー、生成先での実行、第三者による独立検証はこの試験の対象に含みません。

## 処理を Bled に移す

`lower` は1件のソースから、編集できる単独の Bled プログラムか、Bled VM 用の BTO1 ファイルを作ります。日常的な再コンパイルに C++ コンパイラーや Python は不要です。

```powershell
.\bin\bledc.exe lower javascript tests\fee.js.txt --out fee.bled
.\bin\bledc.exe build-tool fee.bled --out fee.bto
.\bin\bledvm.exe fee.bto tests\amounts.json
```

結果は `[false,false,true,true]` です。生成された `fee.bled` の冒頭には次の関数があります。

```text
fn observe(x) {
    return obs_int(x, 0, 2147483647) >= 100;
}
```

`>=` を `>` に編集し、`build-tool fee.bled --out revised.bto` で作り直すと、100の判定が変わります。編集せずにすぐ使う場合は、最初のコマンドの出力先を `direct.bto` とします。ソース生成とコンパイルを一度に行います。

複数の言語で書かれた処理を1つにまとめる例です。[処理の定義](../tests/pricing.sources.json) と [計算の入力](../tests/pricing.inputs.json) は別に持ちます。

```powershell
.\bin\bledc.exe lower --group tests\pricing.sources.json --out pricing.bto
.\bin\bledvm.exe pricing.bto --list
.\bin\bledvm.exe pricing.bto eligible tests\amounts.json
.\bin\bledvm.exe pricing.bto --batch tests\pricing.inputs.json
.\bin\bledvm.exe pricing.bto --licenses
```

`--group` の JSON は1〜256個の名前をキーにし、値は `language` と `source` の2項目です。名前は英字か下線で始まる英数字・下線の96文字以内。処理定義全体は2 MiB、各ソースは256 KiB、観測の入力値は1名前2,048件までです。観測プログラムが読む入力ファイルは単独版が1 MiB、複数版が2 MiB、出力は約4 MiBまでです。単独版には入力配列、複数版の `--batch` には名前と入力配列のオブジェクトを渡します。

生成時はコンパイラーが自身のライブラリー5ファイルから必要な関数とその依存だけを選びます。表示や入力検査、ライセンスのための処理も含みます。各プログラムの実行に必要なのは `bledvm.exe`、生成した `.bto`、入力ファイルだけです。信頼するソースから作成したものだけを実行してください。`.bto` はツール形式です。HTTP 用の BLEX 3 や署名済みの配布物としては使えません。
