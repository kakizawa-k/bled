# Bled だけでコンパイラーとアプリを作り直す

[English](core.md) · [目次](../README.ja.md) · [配布用 ZIP](package.ja.md) · [契約と手順の編集](editing.ja.md)

`bledc-core` はコンパイラー本体と値処理をBledから直接機械語に翻訳する版です。配布されたキットから再構築するときにPython、Cコンパイラー、アセンブラー、リンカー、Bled VMは使いません。OSとの接続には、同じ版の `bin/BledPlatform-1.dll` または `bin/libbledplatform1.so` が必要です。対象は Windows x64 と Linux x86-64 です。Linuxはglibcを使います。

## 手元で動かす

信用できる配布元から受け取ったZIPを新しいフォルダーに展開し、`Bled-core` または `Bled-core-linux` に移動します。Linux版の実行権を保持する展開ツールを使ってください。次の例では `shop.bled` と出力先が未使用であることを確認してください。

~~~powershell
.\bin\bledc-core.exe selftest
.\bin\bledc-core.exe new shop.bled --run
.\bin\bledc-core.exe direct core win64 mock examples\notes.bled --out notes-run
.\notes-run\bled-app.exe --cases tests\notes.cases.json
~~~

~~~sh
./bin/bledc-core selftest
./bin/bledc-core new shop.bled --run
./bin/bledc-core direct core linux64 mock examples/notes.bled --out notes-run
chmod +x notes-run/bled-app
./notes-run/bled-app --cases tests/notes.cases.json
~~~

`notes` の公開試験は18リクエスト、40回の模擬呼出しです。追加の試験は `tests/notes.additional.json` にあります。`mock` で使える入力は単一のサービスファイルまたは対応するプロジェクトです。外部接続、実DBへの書込み、署名と承認は行いません。生成先には実行ファイル、OS接続部、生成情報と4つの権利表示が入ります。配布する際は一緒に扱ってください。

## コンパイラーの更新

`src/*.bled` が本体、`values/src/*.bled` が値、辞書、算術や呼出しを実装するソースです。変更の前に元のZIPを保管し、再生成したプログラムは新しい場所で試します。以下はWindowsでの例です。

~~~powershell
.\bin\bledc-core.exe direct core win64 tool --source-dir src --out next
.\next\bled-app.exe selftest
.\next\bled-app.exe direct core win64 tool --source-dir src --compare next
.\next\bled-app.exe package core win64 . --out Bled-core-next.zip
.\next\bled-app.exe package check Bled-core-next.zip
.\next\bled-app.exe package core win64 . --compare Bled-core-next.zip
~~~

Linuxでは `./bin/bledc-core`、`linux64`、`./next/bled-app` を使用します。初めて起動する前に `chmod +x next/bled-app` が必要です。`direct core` は入力フォルダーにあるBledソースを読み、再利用する資源は起動中のコンパイラーから取得します。`--kit DIR` で別のOS向けの接続部と値ソースを指定できます。省略時は現在のディレクトリです。

`package core` は[同梱一覧](../src/package_paths.bled)に載ったファイルから、キットに含めるバイト列を先に読みます。本体、値、同梱の設定や事例の資源を使ってコンパイラーを新たに生成します。既存の `bledc-core` のバイナリを入力としてコピーしません。新しいファイル名を追加すると、一覧の更新と新しい一覧が入ったコンパイラーが必要です。CとC++出力機能に使う補助テキストは、起動中の信頼した同版のコンパイラーから引き継ぎます。ソースZIPにはこれらの原文もあります。

## アプリだけをZIPに入れる

~~~powershell
.\bin\bledc-core.exe package binary win64 mock examples\notes.bled --list
.\bin\bledc-core.exe package binary win64 mock examples\notes.bled --out notes.zip
.\bin\bledc-core.exe package check notes.zip
.\bin\bledc-core.exe package binary win64 mock examples\notes.bled --compare notes.zip
~~~

`tool src/core.bled tests/language.bled` と指定すると言語の動作例をコンパイルできます。`package check` はZIPを展開も実行もしません。形式と権利表示、機種、ライブラリが提供する名前などの検査です。コンテンツ全体の比較には、信頼できる入力からの `--compare` を使います。署名と配布元の確認は別途必要です。

## 配布済みの実行ファイルがない場合

ソース配布物のルートで実行します。CMake 3.20以降、Windows向けのMSVCまたはLinux向けのGCC・Clangのいずれか、標準的な開発環境が必要です。Windowsでの例です。

~~~powershell
cmake -S native/core -B build-core -A x64 -DBUILD_TESTING=ON
cmake --build build-core --config Release --parallel 2
ctest --test-dir build-core -C Release --output-on-failure
cmake --install build-core --config Release --prefix ./local-core
~~~

Linuxは最初のコマンドの `-A x64` を `-DCMAKE_BUILD_TYPE=Release` に置き換えてください。最初にだけ、Bledソースから生成済みのC17の変換器とOS接続部を構築します。最初の変換器はBledから実行ファイルを直接生成します。自己再構築と動作例の試験もこの構成に含まれます。

## 仕組みと制限

- Bledで書いた値処理の内部呼出しとコンパイラーの処理を同じ出力に結合します。WindowsはPE32+の例外情報、LinuxはELF64とglibcの開始手順を使います。値処理のソースから任意の外部関数を呼ぶことはできません。
- OS接続部はメモリー、ファイル、引数の処理や浮動小数点数の変換などのための32関数を公開します。初期化と終了が2つ、定数とエラーが3つ、基本処理が27個あります。接続部を変更するときはC17の構築が必要です。
- 設計資料とコマンドの説明は各配布形態で共通です。専用の静的ライブラリ、CMake、Cソース、以前の共有ライブラリが必要な別の手順は、このコンパクトなキットだけでは実行できません。出所のわからないプログラムやライブラリを信用する仕組みはありません。
