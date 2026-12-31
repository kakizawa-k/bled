# コンパイラー本体と値処理を Bled で作る

[English](words.md) · [目次](../README.ja.md) · [オブジェクト形式](linked.ja.md) · [変更と利用条件](../NOTICE)

`bledc-words` は x86-64 用の Bled 専用コンパイラーです。コンパイラーのソース `src` と、値・辞書・演算・呼出しを実装する `values/src` をどちらも Bled から直接機械語に変換します。配布物の使用には OS の標準ライブラリが必要です。Python、Bled 用の共有ライブラリ、BTO1 のインタープリターは不要です。模擬サービスはファイルにあるデータを使い、外部に接続しません。

## 起動とサービスの作成

展開した `Bled-words` または `Bled-words-linux` の直下に移動します。未使用の名前を出力先にしてください。Windows x64 では PowerShell で、Linux x86-64 ではシェルで実行します。

~~~powershell
.\bin\bledc-words.exe selftest
.\bin\bledc-words.exe new shop.bled --run
.\bin\bledc-words.exe test examples\tickets.bled --cases tests\tickets.cases.json --cases tests\tickets.additional.json --min-4xx 2
~~~

~~~sh
./bin/bledc-words selftest
./bin/bledc-words new shop.bled --run
./bin/bledc-words test examples/tickets.bled --cases tests/tickets.cases.json --cases tests/tickets.additional.json --min-4xx 2
~~~

最初の出力で `selftest` が `pass` になります。作成した `shop.bled` の模擬リクエストは200、最後の tickets の試験は62件です。既存のサービスを変更する場合は、[操作の編集](editing.ja.md)を参照してください。そこにある `bledc` を配布物の `bledc-words` に置き換えられます。

## 値処理の再生成とアプリのリンク

`runtime values-object` は9本のソースから値処理のオブジェクトと、関数、外部参照、サイズ、SHA-256を記録した `project.json`、ライセンス類を書き出します。`--compare` は出力先を変更せず、再生成したファイル名と全バイトを比較します。`direct obj` はアプリ用の別のオブジェクトと、システムのリンカーで結合するための CMake プロジェクトを出力します。アプリだけを作る場合は3行目から始められます。前の手順で作った `shop.bled` を使います。

結合には CMake 3.20 以上と、Windows の Visual Studio 2022 x64 用 C 開発環境、または Linux の GCC か Clang とシステム開発用ライブラリが必要です。付属のライブラリは、既にこの版の値処理と OS の接続処理を含みます。`values-obj` のファイルを追加でリンクする必要はありません。

~~~powershell
.\bin\bledc-words.exe runtime values-object win64 values\src --out values-obj
.\bin\bledc-words.exe runtime values-object win64 values\src --compare values-obj
.\bin\bledc-words.exe direct obj win64 mock shop.bled --out shop-obj
$lib = (Resolve-Path -LiteralPath .\lib\BledValues-1-words.lib).Path
cmake -S shop-obj -B shop-build -A x64 "-DBLED_VALUES_ARCHIVE=$lib"
cmake --build shop-build --config Release
.\shop-build\Release\bled-app.exe --method GET --path /items
~~~

~~~sh
./bin/bledc-words runtime values-object linux64 values/src --out values-obj
./bin/bledc-words runtime values-object linux64 values/src --compare values-obj
./bin/bledc-words direct obj linux64 mock shop.bled --out shop-obj
cmake -S shop-obj -B shop-build -DCMAKE_BUILD_TYPE=Release \
  "-DBLED_VALUES_ARCHIVE=$PWD/lib/libbledvalues1_words.a"
cmake --build shop-build
./shop-build/bled-app --method GET --path /items
~~~

`GET /items` は空の一覧と200を返します。アプリで `--fuel 0` を使うと呼出し前に停止101となり、プロセスの終了値は3です。`project.json` の `word_library` はこの版のライブラリ名、`library` は[従来の経路](linked.ja.md)に対応します。出力先の OS と同じ版の信頼できるライブラリを1つ選んでください。

## コンパイラーを自分で再構築する

`words` は上記と同じ開発環境を使います。付属のコンパイラーでアプリ側と値処理のオブジェクトを生成します。同版の静的ライブラリがある場合は OS 接続部を再利用し、値処理を更新したライブラリを Bled から作成します。接続部の C17 ソースはコンパイルし直しません。CMake の構成確認と結合には C 開発環境を使います。試験は起動、コンパイラーと値処理の各オブジェクトの再生成、ライブラリを再利用した場合はさらにその全バイトを検査します。リンク前の2ファイルが元のものと同じであることを確認します。最終実行ファイルにはビルド環境による差が生じる場合があります。

~~~powershell
cmake -S words -B again -A x64
cmake --build again --config Release --parallel 2
ctest --test-dir again -C Release --output-on-failure
.\again\Release\bledc-words.exe selftest
~~~

~~~sh
cmake -S words -B again -DCMAKE_BUILD_TYPE=Release
cmake --build again --parallel 2
ctest --test-dir again --output-on-failure
./again/bledc-words selftest
~~~

OS 接続部の C ソースを変更した場合は、別のビルド先で最初の行に `-DBLED_REBUILD_ADAPTER=ON` を指定してください。この場合の試験は3件です。Bled だけでライブラリを再生成する方法は[配布の手順](package.ja.md)にあります。

## Bled を導入していない環境から構築する

`Bled-source.zip` を展開し、`native` が見える場所から起動します。前述の C 開発環境を使います。Python、C++、配布済みの Bled 実行ファイルはいずれも不要です。

~~~powershell
cmake -S native/words -B first -A x64
cmake --build first --config Release --parallel 2
ctest --test-dir first -C Release --output-on-failure
.\first\Release\bledc-words.exe selftest
~~~

~~~sh
cmake -S native/words -B first -DCMAKE_BUILD_TYPE=Release
cmake --build first --parallel 2
ctest --test-dir first --output-on-failure
./first/bledc-words selftest
~~~

付属の `single/seed/seed.c` と `values.inc` は Bled のソースから作られた初回用の翻訳器です。C17 でこの翻訳器と OS などに接続するコードを構築します。翻訳器が `src` と `values/src` を2つのオブジェクトにし、標準のリンカーでコンパイラーを作ります。完成したコンパイラーによる3試験に加えて、4つ目の `words-seed` が初期ソース2本も再生成して比較します。`bootstrap/single.bled` の入口から呼び出す定義を `src/seed_select.bled` が選び直します。初回のソース、C 開発環境と OS は信頼する必要があります。

明示的に `"-DBLED_COMPILER=作成したコンパイラーの絶対パス"` を指定すると、配布済みのコンパイラーと内蔵テキストで再構築する手順に変わります。ライセンス、雛形、文法やスキーマを変更した場合は、新しい構築場所で最初から作り直してください。[C17 への変換による別構築](single.ja.md)も同じ初期ソースを使用します。

## 再構築できる配布フォルダーを作る

初回の構築と試験が終わったら、`cmake --install first --config Release --prefix kit` を実行します。配布済みのコンパイラーから再構築した場合は `first` を `again` に変えます。出力先には新しいフォルダーを使ってください。`kit` にはコンパイラーと静的ライブラリ、ソースと再構築の手順、2つの模擬サービス、試験データ、資料、ライセンスが入ります。`kit` に移り、先頭の起動手順を試せます。次回は付属の `words` を使って再構築できます。

## 機械語の生成

[引数と分岐](../src/word_fast.bled)は、ローカル変数や整数定数をレジスターへ直接読み込みます。途中に関数呼出しがある場合は、先に評価する式の結果を保存し、評価順と短絡を維持します。[関数の展開](../src/word_inline.bled)は単一の短い式を返す関数で、値を変更しない単純な引数を受け取る場合に1段だけ行います。これらの変換は値処理とOS接続を生成するときに使います。

## 残している境界

- 整数の値処理では64ビットの演算、符号付きの比較と除算、符号なしのビットシフトを使います。関数の引数は8個までです。ゼロでの除算、最小の符号付き整数を −1 で割る場合、64以上または負のシフト量は処理を止めます。対象OSの呼出し規約に従い、関数ごとのフレームは最大3,592バイトとします。
- `values/entry.c` と `values/*.h` が引数、終了、メモリー領域と添字、ファイルや浮動小数点の基本演算を扱います。整数と十進数の読み書きはBledに移しました。[専用版](system.ja.md)ではOS接続もBledです。オブジェクトは実行可能なコードを含みます。信頼できるコンパイラーのソースと同じ版の値処理だけをビルドに使用してください。
- `--compare` は差の検出用です。研究版は署名や承認を行いません。配布には `LICENSE`、`NOTICE`、`Bled-NOTICE`、`Blood-MIT.txt` を付けてください。