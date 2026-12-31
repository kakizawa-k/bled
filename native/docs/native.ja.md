# Bled から単独の実行ファイルを作る

[English](native.md) · [仮想ファイルの使い方](tool-image.ja.md) · [サービスの模擬実行](mock.ja.md)

Windows x64 版の配布フォルダーから始めます。`eval` は Bled のツールソースを直接試すコマンドです。翻訳結果をファイルに残さず、BTO1 の構造を検査してメモリ上で実行します。サービスの例は `native mock` で変換します。

```powershell
.\bin\bledc.exe eval tests\tool_virtual.bled --files tests\tool_files.json -- 世界
.\bin\bledc.exe native mock examples\notes.bled --out notes-src
.\bin\bledc.exe native mock examples\notes.bled --compare notes-src
.\bin\bledvm.exe notes-src\program.bto --cases tests\notes.cases.json
cmake -S notes-src -B notes-build -A x64
cmake --build notes-build --config Release
cmake --install notes-build --config Release --prefix notes-dist
.\notes-dist\bin\bled-app.exe --cases tests\notes.cases.json
```

最後の実行結果は模擬リクエスト18件、呼出し40回、189,233命令です。冒頭の `eval` の例は仮想の `/result/log.txt` に `Hello 世界` を書きます。このファイルは結果の JSON に含まれます。

## 必要な道具

1. `bledc` が一度の構文解析から C++20 と BTO1 を生成します。ここまで Python や外部のコンパイラーは不要です。コマンドは外部プロセスを起動しません。
2. Windows の実行ファイルを作る場合は CMake 3.20 以降と C++20 対応の Visual Studio を使用します。この例は Visual Studio のジェネレーター用です。ソースとビルドとインストール先には別々の場所を指定してください。
3. 出来上がった `bled-app.exe` は、指定する入力のほかに Python、`bledc.exe` や `bledvm.exe` を必要としません。ビルドせずに `program.bto` を使う場合は `bledvm.exe` が必要です。配布時はインストール先の `licenses` も含めてください。

## 自分のツールとコンパイラー

```powershell
.\bin\bledc.exe native tool src\core.bled tests\language.bled --out language-src
.\bin\bledc.exe native tool --source-dir src --out compiler-src
.\bin\bledc.exe native tool --source-dir src --compare compiler-src
```

`native tool` は `fn main(args)` のあるツールのファイルを指定順に読みます。`--source-dir` はフォルダーの直下にある `.bled` ファイルを名前順に読みます。`eval` も同じ選択と [`bto eval` のオプション](tool-image.ja.md) を使えます。上限は1,024ファイル、計8 MiBです。`src` を指定するとコンパイラー自身のソースを翻訳します。新しくビルドしたコンパイラーの `selftest` や `build-tool` を実行できます。

`--out` は新しいフォルダーに `main.cpp`、値と OS 操作を受け持つ `host.cpp` と `host.hpp`、`CMakeLists.txt`、`program.bto`、`project.json`、権利表示4件を作ります。`--compare` は同じ入力から10ファイルすべてを再生成し、名前と内容を照合します。照合先の設定や中にあるプログラムを実行しません。生成後に CMake の出力や別のファイルをこのフォルダーに追加した場合も検査で差が出ます。`project.json` には入口から呼び出す組込み操作やファイルサイズが入ります。

実行やビルドを許可するのは、自分で用意して確認したソースと生成物に限ってください。特に `native tool` のプログラムからは実際のファイルを読んだり、新規に書いたりできます。`native mock` は入力で与えた模擬データを使うオフライン版です。本番用に署名したり、ポートを開いたり、実 DB に接続したりしません。検査は再生成の一致に限られます。
