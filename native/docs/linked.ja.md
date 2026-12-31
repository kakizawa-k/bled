# Bled でオブジェクトを生成してリンクする

[English](linked.md) · [日本語の目次](../README.ja.md) · [値のライブラリ](values.ja.md) · [利用条件](../NOTICE)

`bledc-link` は、専用言語で書いたツール、コンパイラー自身、模擬サービスから x86-64 の機械語を生成します。用意するものは実行したい OS 用のリンク版の配布物です。コンパイラーの起動とオブジェクトの出力には Python、Bled の共有ライブラリ、BTO1 の実行環境は不要です。`mock` は手元の試験用データを使い、ポートを開かずに動きます。

## 自分で作る最初のアプリ

展開したフォルダーで以下を試します。新しい名前でファイルとフォルダーを用意してください。`new` で作る最初のサービスは200を返します。`direct obj` が生成するのはオブジェクト、構成情報、ライセンス類、リンク用の `CMakeLists.txt` です。別の場所で CMake が OS のリンカーを使い、`lib` にある静的な値ライブラリを結合します。

### Windows x64

CMake 3.20 以上と Visual Studio 2022 の x64 ビルドツールを使います。既定の Visual Studio ジェネレーターで PowerShell から実行します。

~~~powershell
.\bin\bledc-link.exe selftest
.\bin\bledc-link.exe new shop.bled --run
.\bin\bledc-link.exe direct obj win64 mock shop.bled --out shop-object
.\bin\bledc-link.exe direct obj win64 mock shop.bled --compare shop-object
$lib = (Resolve-Path -LiteralPath .\lib\BledValues-1-static.lib).Path
cmake -S shop-object -B shop-build -A x64 "-DBLED_VALUES_ARCHIVE=$lib"
cmake --build shop-build --config Release
.\shop-build\Release\bled-app.exe --manifest
~~~

### Linux x86-64

CMake 3.20 以上と GCC または Clang、システムの開発用ライブラリを使います。単一構成の Makefiles または Ninja を想定しています。

~~~sh
./bin/bledc-link selftest
./bin/bledc-link new shop.bled --run
./bin/bledc-link direct obj linux64 mock shop.bled --out shop-object
./bin/bledc-link direct obj linux64 mock shop.bled --compare shop-object
cmake -S shop-object -B shop-build -DCMAKE_BUILD_TYPE=Release \
  "-DBLED_VALUES_ARCHIVE=$PWD/lib/libbledvalues1_static.a"
cmake --build shop-build
./shop-build/bled-app --manifest
~~~

`--manifest` はアプリに組み込まれた操作の一覧を表示します。`--method GET --path /items` で最初の経路を試せます。既存の例を使うには `shop.bled` を `examples/notes.bled` に置き換え、生成後のアプリに `--cases tests/notes.cases.json` を渡します。18件、模擬DB呼出し40回、189,233命令を照合できます。

## コンパイラー自身を作り直す

Windows 用の例です。

~~~powershell
.\bin\bledc-link.exe direct obj win64 tool --source-dir src --out next
$lib = (Resolve-Path -LiteralPath .\lib\BledValues-1-static.lib).Path
cmake -S next -B next-build -A x64 "-DBLED_VALUES_ARCHIVE=$lib"
cmake --build next-build --config Release
.\next-build\Release\bled-app.exe selftest
.\next-build\Release\bled-app.exe direct obj win64 tool --source-dir src --compare next
~~~

Linux 用の例です。

~~~sh
./bin/bledc-link direct obj linux64 tool --source-dir src --out next
cmake -S next -B next-build -DCMAKE_BUILD_TYPE=Release \
  "-DBLED_VALUES_ARCHIVE=$PWD/lib/libbledvalues1_static.a"
cmake --build next-build
./next-build/bled-app selftest
./next-build/bled-app direct obj linux64 tool --source-dir src --compare next
~~~

`--compare` は出力先のファイル名と全バイトをその場での再生成結果と比較します。`matched` と `compared` の両方が `true` であることを確認します。生成したディレクトリを変更せず、ビルド先を分けてください。照合の対象はオブジェクトと付属ファイルです。リンカーや OS の違いで最終的な実行ファイルのバイト列が変わることがあります。

## 形式と境界

- `win64` は AMD64 COFF の `bled-app.obj`、`linux64` は ELF64 の `bled-app.o` です。どちらのホストでも両形式を出力できます。結合と起動には出力先の OS と ABI に合った環境を使います。`tool` の後には `--source-dir` の代わりに `.bled` ファイルを順番に指定できます。
- エントリーポイントは C の `main` です。定数を読取り専用に置き、BledValues-1 の23個の外部関数を参照します。呼出しごとの遷移は Bled が計算し、リンカーは23個の参照と定数表の位置を解決します。Windows 用はさらに各関数の範囲とスタック復元に必要な再配置を出力します。Linux では実行権を要求しないスタックを宣言します。
- `.lib` や `.a` はコードを含みます。信頼できる同じ版、同じ環境向けのアーカイブだけを使ってください。`project.json` の SHA-256 は差異の確認用で、署名や承認を与えるものではありません。配布する際は `LICENSE`、`Bled-NOTICE`、`NOTICE`、`Blood-MIT.txt` を付けてください。`cmake --install` で実行ファイルと4件の表示をまとめられます。
- 値処理を最初に構築するときは Bled から C17 を生成します。OS との入出力を含む静的ライブラリを一度作ると、アプリの再構築には Bled の機械語とこのライブラリを使います。CMake はリンク用ドライバーの検出に C 開発環境を使います。生成されたアプリには C のソースを置きません。
- ソース配布で静的ライブラリだけを作り直す場合は `cmake -S values -B value-build -DBLED_COMPILER=コンパイラーの絶対パス`、`cmake --build value-build --target bledvalues_static --config Release` を使います。生成先は `value-build/lib` の下です。通常のソース構築では `bledc-link` ターゲットがコンパイラーとライブラリをまとめて構築します。

通常版をソースから構築するとき、GCC では既定で C++ の翻訳結果を6つに分けてコンパイルします。他の環境でメモリー使用量を抑えたい場合も `-DBLED_SPLIT_CPP=ON` を指定できます。`bootstrap/partition.bled` が宣言と定義の順序を調べ、分割結果から元の翻訳を復元して照合します。2世代の出力全体の比較も続けます。並列コンパイルを避けるには `--parallel 1` を使います。

[Windowsのオブジェクト仕様](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)、[ELFの再配置](https://gabi.xinuos.com/elf/06-reloc.html)、[AMD64の式](https://docs.oracle.com/cd/E23824_01/html/819-0690/chapter6-54839.html)を参照しています。