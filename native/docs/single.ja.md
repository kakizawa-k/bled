# 一つの実行ファイルで使う Bled コンパイラー

[English](single.md) · [旧版のコマンド一覧との対応](commands.ja.md) · [模擬実行と編集](compatibility.ja.md) · [リクエストの頻度制限](rate.ja.md)

`bledc-one` は Bled ツール言語のコンパイラーと、文字列、辞書、配列、数値、呼出しの処理を一つにまとめた実行ファイルです。Python、Bled VM、Bled 専用の DLL や SO は不要です。Windows x64 版は Windows のシステムライブラリ、Linux x86-64 版は glibc を使います。ZIP は信頼できる場所に展開し、実行するコードを確認してください。

## 展開した配布版で試す

`bin`、`src`、`tests`、`examples` が見える場所で実行します。`selftest` は `"selftest":"pass"` を含む JSON を返します。`new` は編集できるサービスを新規作成し、模擬データを使って1件実行します。`test` は合計22件の異なる入力を検査します。再試験では出力名を変えてください。

`standalone mock` は単独で使えるアプリのソースを新しいフォルダーに出力します。ここまでは手元の `bledc-one` だけで実行できます。ソースから新しい実行ファイルを作る工程には C17 コンパイラーと CMake 3.20 以降が必要です。最後のコマンドは標準の18件を実行し、模擬DB呼出し40回、189,233命令を返します。ポートを開かず、実際の DB、署名、外部サービスは使いません。

### Windows x64 と Visual Studio 2022

~~~powershell
.\bin\bledc-one.exe selftest
.\bin\bledc-one.exe new shop.bled --run
.\bin\bledc-one.exe test examples\notes.bled --cases tests\notes.cases.json --cases tests\notes.additional.json --min-4xx 2
.\bin\bledc-one.exe standalone mock examples\notes.bled --out notes-src
cmake -S notes-src -B notes-build -A x64
cmake --build notes-build --config Release
.\notes-build\Release\bled-app.exe --cases tests\notes.cases.json
~~~

### Linux x86-64 と単一構成のビルドツール

~~~sh
chmod u+x bin/bledc-one
./bin/bledc-one selftest
./bin/bledc-one new shop.bled --run
./bin/bledc-one test examples/notes.bled --cases tests/notes.cases.json --cases tests/notes.additional.json --min-4xx 2
./bin/bledc-one standalone mock examples/notes.bled --out notes-src
cmake -S notes-src -B notes-build -DCMAKE_BUILD_TYPE=Release
cmake --build notes-build
./notes-build/bled-app --cases tests/notes.cases.json
~~~

## 付属の Bled ソースからもう一度コンパイラーを作る

最後のコマンドで新しいコンパイラーが自分のソース一式を再生成し、先に生成した13ファイルと内容を照合します。`compared` と `matched` がどちらも `true` になることを確認します。別の C コンパイラーや異なる設定の間で実行ファイルの一致は保証していません。

~~~powershell
.\bin\bledc-one.exe standalone tool --source-dir src --out next-src
cmake -S next-src -B next-build -A x64
cmake --build next-build --config Release
.\next-build\Release\bled-app.exe standalone tool --source-dir src --compare next-src
~~~

~~~sh
./bin/bledc-one standalone tool --source-dir src --out next-src
cmake -S next-src -B next-build -DCMAKE_BUILD_TYPE=Release
cmake --build next-build
./next-build/bled-app standalone tool --source-dir src --compare next-src
~~~

`standalone tool src/core.bled tests/language.bled --out hello` で小さなツールを生成できます。同じ手順で構築し、生成した `bled-app` に `引数 test` を渡すと `Bled tool language passed` と表示します。自作のツールは `fn main(args)` を入口にします。普段は内蔵している値処理を使用します。値の管理を編集する場合は `--out` や `--compare` の直前に `--values values/src` を追加します。

## ソース配布版で初期翻訳器から構築する

`Bled-source.zip` を展開し、`native` が見える場所から実行します。初期翻訳器は C17 のテキストとして同梱しています。C++ コンパイラー、Python、既存の Bled 実行ファイルは使いません。CMake の構成では C 言語だけを有効にします。

~~~powershell
cmake -S native/single -B one-build -A x64
cmake --build one-build --config Release --parallel 2
ctest --test-dir one-build -C Release --output-on-failure
cmake --install one-build --config Release --prefix kit
.\kit\bin\bledc-one.exe standalone seed native --compare native\single\seed
~~~

~~~sh
cmake -S native/single -B one-build -DCMAKE_BUILD_TYPE=Release
cmake --build one-build --parallel 2
ctest --test-dir one-build --output-on-failure
cmake --install one-build --prefix kit
./kit/bin/bledc-one standalone seed native --compare native/single/seed
~~~

1. `native/single/seed/seed.c` と `values.inc` は、既にある Bled で書き出した初期翻訳器と値管理のソースです。`native/values` 内の C17 の接続部と一緒にコンパイルします。初期翻訳器には `bootstrap/single.bled` から呼び出す関数と値処理を収録し、ソース一式から `cmake -S native/words -B first` で x86-64 に直接翻訳する機能もあります。
2. 初期翻訳器で `native/src` と `native/values/src` の Bled ソースを変換します。定数、引数、演算、分岐先とスタックの高さを確認してから、関数呼出しや条件分岐を C の文に変換します。C コンパイラーは変換されたコードと接続部を一つの実行ファイルにまとめます。
3. 新しいコンパイラーが全体と値管理の C ソースを再生成し、照合します。`ctest` は初期翻訳器の再生成、自己試験、notes と tickets の計84件も確認します。意図的に翻訳器を変えた場合は `standalone seed native --out new-seed` で初期ソース2ファイルを新しい場所へ出力し、差分を確認します。
4. 初期ソースは信頼する入力です。再生成の一致は別の検証者による安全性の証明や本番利用の許可を意味しません。権利表示とライセンスを保管してください。

## 生成されるものと制限

- `standalone source` は `program.c` に相当する C ファイルだけを出力します。コンパイルには同じ版の接続部と `values.inc` が必要です。新規プロジェクトには `standalone tool` または `standalone mock` を使用します。
- Bled ソースは合計8 MiB、最大1,024ファイル。ツールの命令は最大1,048,576件で、生成する C ソースや定数表のサイズにも上限があります。通常は1コマンド1スレッド、最大384段の呼出し、実行量は中間命令換算で30億です。循環参照のメモリはコマンドが終わるまで残ります。
- ソースを確認せずに任意のコードを動かすための隔離機構はありません。CLI の `--compare` は再生成結果を比較し、指定先の CMake ファイルや実行ファイルを起動しません。
- C++ を経由する以前の出力方式も選べるよう、C++ のテキストは内蔵データに含まれます。従来の `native` コマンド、標準ビルドのホストと VM、古い値処理を選ぶ場合は C++20 が必要です。`direct` は対応する別のライブラリを使います。`doctor --root` は標準配布版の内容を検査する機能です。この小型版では `doctor --json` を使用します。
