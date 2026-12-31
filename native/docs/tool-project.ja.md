# 試験を通したBledツールを配布する

[English](tool-project.md) · [最初のツール](first-tool.ja.md) · [試験の書き方](tool-tests.ja.md) · [専用版](system.ja.md)

送料を計算するツールにソースを追加し、WindowsとLinux向けの実行ファイルを作る手順です。信頼できる専用版のフォルダーから実行してください。以下の `bledc` はWindowsでは `.\bin\bledc.exe`、Linuxでは `./bin/bledc` です。出力先には未使用の名前を使います。

~~~text
bledc new delivery --tool-project
bledc test delivery --tool --out tests.json
bledc build delivery --tool --out dist
bledc build delivery --tool --compare dist
bledc package check dist/win64.zip
bledc package check dist/linux64.zip
~~~

`new` で金額と送料の関数、引数を読む主関数、2件の試験、ファイル一覧を作ります。`test` の結果の `tests.counts.passed` が2になります。`build` はソースを再度読み込み、そのときの試験に通った場合に限って `dist` に3ファイルを作ります。

| 出力 | 内容 |
|---|---|
| `build.json` | 入力ごとのSHA-256、試験、2個のZIPのサイズとSHA-256、起動用のパス |
| `win64.zip` | 展開後の `Bled-executable/bled-app.exe` とメタデータ、ライセンスと出典 |
| `linux64.zip` | 展開後の `Bled-executable-linux/bled-app` とメタデータ、ライセンスと出典 |

対応するOSで信頼するZIPを新しい場所に展開します。Linuxの実行権が失われた場合には `chmod +x Bled-executable-linux/bled-app` を実行します。Windowsでは `.\Bled-executable\bled-app.exe 6999` で500、Linuxでは `./Bled-executable-linux/bled-app 7000` で0と表示します。どちらのOSでも同じ金額を渡せます。両方のZIPを配布する際には同梱した権利表示を残してください。

## しきい値を変更する

1. `delivery/src/fee.bled` の `amount>=7000` を `amount>=8000` に変えて保存します。
2. `bledc build delivery --tool --out dist2` では、7,000円の注文で送料0を期待する試験が失敗し、終了値が1になります。`dist2` は作りません。
3. `delivery/tests/threshold.bled` の境界を7,999、8,000、8,001に変更します。負の金額を拒否する試験も残して、同じ命令でもう一度ビルドします。新しい実行ファイルに7,000を渡すと500です。
4. `bledc build delivery --tool --compare dist` は古い内容との違いを検出し、終了値2を返します。`--compare dist2` は0で終わります。

## ファイルを追加する

`delivery/bled.json` の初期値は次のとおりです。

~~~json
{"format":"bled.tool-project/1","sources":["fee.bled","main.bled"],"tests":["threshold.bled"]}
~~~

`sources` は `src/`、`tests` は `tests/` の直下にあるファイル名を指定します。各1〜256本。例えば `discount.bled` に割引の関数を書いたら `sources` に追加します。同一の関数名を使わず、`main(args)` はソース側に1個だけ定義します。`test_` で始まる関数は試験用ファイルに書きます。試験ファイルごとに1件以上が必要です。補助関数は置けます。フォルダー内のファイルと定義が食い違う場合や大文字小文字だけが異なる名前の重複を拒否します。`.bled` の合計は8 MiBまで。名前は80バイトまでで、英数字、下線、ハイフン、ピリオドを使います。任意の外部コマンドの登録や埋め込みデータの指定には対応しません。

試験と配布用のコード生成は、1回の命令が読み込んだ同じソースを使います。試験は1件ずつ別の仮想ファイル環境、1件10万ステップ、合計1,000万ステップまでです。`build` は生成した実行ファイルを起動しません。実行ファイル自体はローカルの通常のプログラムです。`--compare` は出力先の全ファイルを再生成したバイト列と照合します。発行者の承認や本人確認には別の手続きが必要です。

## 編集中に試す

~~~text
bled-dev run run delivery --tool -- 6999
bled-dev run run delivery --tool --out run.json -- 7000
bled-dev run run delivery --tool --compare run.json -- 7000
~~~

先頭の `run` は開発用ランナーの指定です。内側の `run` からが `bledc` の引数です。毎回プロジェクトを読み、同じ入力から試験用と本番用の関数を分けます。試験に失敗した場合は `executed_main` が偽になり、主関数は呼びません。成功すると本番用の関数だけを新しい仮想環境で実行します。最初の例では `result.stdout` が `"500\n"` になります。ZIPの作成やOS用の実行形式の起動は行いません。

`--` より後の引数はそのまま主関数に渡します（256件、JSON化して64 KiBまで）。`--files map.json` で仮想ファイルの初期値を与えられます。例は `{"in":"text","bytes":{"hex":"00ff"}}` です。主関数に渡したファイルは試験からは見えません。主関数の書き込みは `result.files` と `result.directories` に記録します。出力やエラーには入力が含まれる場合があります。秘密情報は使わないでください。

`--fuel` は主関数の上限で既定100万、指定範囲1〜1,000万です。試験の上限は変わりません。大きな結果は `--out` で新しいJSONに保存します（8 MiBまで、`src` と `tests` の外）。照合では入力、引数、初期ファイル、上限、試験、生成したコード、実行結果のすべてを再検査します。終了値0は成功、1は試験の失敗または主関数が0以外を返した場合、2は指定・実行上のエラーや記録の不一致です。主関数の終了値は `result.exit` です。
