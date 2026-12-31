# 最初のBledツールを作る

[English](first-tool.md) · [試験を書く](tool-tests.ja.md) · [実行ファイルの作成](system.ja.md) · [目次](../README.ja.md)

配布フォルダーで次の手順を試せます。ここで使うBledはコンパイラー自身を書くための言語です。HTTPのサービスを作る場合は `new shop.bled --run` を使います。ツール用のファイルには関数を書きます。

## Windowsで始める

~~~powershell
.\bin\bledc.exe help new --lang ja
.\bin\bledc.exe new fee.bled --tool --run
.\bin\bledc.exe bto test fee.bled
.\bin\bledc.exe eval fee.bled -- 7000
.\bin\bledc.exe compile win64 tool fee.bled --out fee-win
.\fee-win\bled-app.exe 6999
.\fee-win\bled-app.exe 7000
~~~

## Linuxで始める

~~~sh
./bin/bledc help new --lang ja
./bin/bledc new fee.bled --tool --run
./bin/bledc bto test fee.bled
./bin/bledc eval fee.bled -- 7000
./bin/bledc compile linux64 tool fee.bled --out fee-linux
chmod +x fee-linux/bled-app
./fee-linux/bled-app 6999
./fee-linux/bled-app 7000
~~~

出力先は使っていない名前を選びます。既存のファイルを上書きしません。作成するソースは `fee.bled` の1本です。入力は合計金額、出力は送料です。引数がないときは6,999円で試します。`new` で `--run` を付けると、2個の試験と主関数が仮想ファイル環境で動きます。`tests.passed` は2、`run.stdout` には500と改行が入ります。`eval` には `--` の後に渡す値を書きます。最後の2つの実行例では500と0が順に表示されます。

### 静的検査の入口を指定する

`bledc lint tool fee.bled` は通常の `main` から到達しない試験関数2個をTL07として報告します。配布用の実行ファイルから試験関数が外れることを確認できます。試験時の入口も指定してすべての関数を検査するには次のようにします。

~~~text
bledc lint tool fee.bled --entry test_fee_threshold --entry test_invalid_order --strict
~~~

### 自分で送料を変更する

1. `fee.bled` を開き、`delivery_fee` 関数の `amount>=7000` を `amount>=8000` に変えます。試験はそのままにして `bledc bto test fee.bled` を実行します。従来の条件を確認する試験が失敗し、終了コードが1になります。
2. `bledc eval fee.bled -- 7000` では500になります。すでに作成済みの実行ファイルは元のままです。
3. `test_fee_threshold` の金額を7,999、8,000、8,001に合わせ、試験を再度実行します。2件合格したら別の `--out` を指定して再コンパイルします。負数の試験は残します。

`bto test` は `test_` で始まる引数なしの関数だけを呼びます。ツールを実行ファイルにすると通常のローカルプログラムとして動きます。信頼できるソースを使い、配布時は同じフォルダーのライセンスと出典を添えます。

## 命令を調べる

~~~text
bledc help list --lang ja
bledc help compile --lang ja
bledc compile --help
bledc help --json --lang ja
~~~

引数なしでは見本の実行、新規作成、動作確認の順に手順を表示します。`help list` は最上位の命令62種類を表示します。個別の説明には準備、例、終了コードを載せています。`help --json` は `bled.help/1`、`help compile --json` は `bled.help-topic/1` です。例の `bledc` には実行ファイルへのパスを指定してください。見本中の作成先は互いに独立した例で、再試行時は新しい名前にします。

## 手元のコンパイラーを再構築して照合する

Windowsの `Bled-native` では `.\bin\bledc.exe doctor --native win64 --lang ja`、Linuxの `Bled-native-linux` では `./bin/bledc doctor --native linux64 --lang ja` を実行します。別の場所にあるキットは `--root ディレクトリ` で指定します。処理には時間がかかります。

検査ではキットのファイルを読み、メモリ上でコンパイラーを再構築し、指定された実行ファイルと全バイトを比較します。指定先へ結果を書き込まず、比較するファイルを新しく起動することもありません。`src`、`src/system`、`values/src` の直下のBledファイル一覧、権利表示とOS接続用の定義を確認します。C/C++出力用の7つのテンプレートは検査に使うコンパイラー自身から引き継ぎます。

同じ機械語になるコメントの変更などは実行ファイルの差として出ません。資料や利用者が追加したファイルの完全性、発行元を証明する機能ではありません。キットの出所を確認した上で使います。開発版の中間コードを調べる従来の指定は `doctor --root DIR` です。
