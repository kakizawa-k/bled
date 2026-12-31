# Bled から Windows x64 の実行ファイルを直接作る

[English](direct.md) · [Linux x86-64](linux.ja.md) · [配布版の案内](../README.ja.md) · [ツール言語](design.ja.md) · [サービスの作成](services.ja.md)

Windows x64 配布版の `Bled-x64` 直下で実行します。`bin\bledc-direct.exe` は Bled 自身がこの方法で生成したコンパイラーです。初回のソースからの構築を済ませた配布版では、Python、CMake、Visual Studio、`bledvm.exe` を使わずに、ツールと模擬サービスをコンパイルできます。

## 1. サービスの模擬実行版を作る

```powershell
.\bin\bledc-direct.exe direct mock examples\notes.bled --out notes-app
.\bin\bledc-direct.exe direct mock examples\notes.bled --compare notes-app
.\notes-app\bled-app.exe --cases tests\notes.cases.json
```

18件、模擬DB呼出し40回、189,233命令が期待値です。`examples\tickets.bled` と `tests\tickets.cases.json` では56件、154回、646,010命令です。ポートを開く処理、実DBとの通信、署名・実行の承認はありません。[オプションと入力形式](mock.ja.md)は BTO1 版と共通です。

## 2. 自分のツールを作る

```powershell
.\bin\bledc-direct.exe direct tool src\core.bled tests\language.bled --out hello
.\hello\bled-app.exe 引数 test
```

`Bled tool language passed` と表示されます。`fn main(args)` が入口です。ファイルの指定順、または `--source-dir DIR` で指定したフォルダー直下の `.bled` を名前順に読みます。ソースは合計8 MiB、1,024ファイルまでです。

## 3. コンパイラー自身を作り直す

```powershell
.\bin\bledc-direct.exe direct tool --source-dir src --out next
.\next\bled-app.exe direct tool --source-dir src --runtime next --compare next
.\next\bled-app.exe build-tool --source-dir src --out next.bto
(Get-FileHash .\next\bled-app.exe).Hash -eq (Get-FileHash .\bin\bledc-direct.exe).Hash
(Get-FileHash .\next.bto).Hash -eq (Get-FileHash .\bin\bledc.bto).Hash
```

配布時のソースと内蔵データが同じなら、2行とも `True` になります。出力先には毎回新しい名前を付けます。`--compare` は7ファイルすべてを再生成して名前と全バイトを確認します。指定先のアプリや DLL を起動しません。

## 実行時に必要なもの

- `bled-app.exe` はプログラム本体です。同じフォルダーにある `BledValues-1.dll` が必要です。出力には `project.json` と4件の権利表示も入ります。一緒に保管してください。
- `--runtime DIR` でコピー元の DLL があるフォルダーを指定できます。省略すると作業フォルダーの `bin` です。コンパイラーはファイルの形式と必要な名前を簡易検査してコピーします。出所や署名の確認はできません。信頼できる配布物を指定し、自分で確認したソースと実行ファイルだけを使ってください。
- ツールにはローカルファイルを読み、新規に書き込む機能があります。未知の入力を隔離する仕組みはありません。`--compare` の一致や `approved: false` を含む報告を本番の許可として使えません。

## 何を Bled が生成するか

1. [Bled のフロントエンド](../src/tool.bled) が構文を解析し、[中間形式](tool-image.ja.md)の命令、変数、呼出し、スタックの高さを検査します。入口から呼ばれる関数に絞り、再度検査します。
2. [命令生成](../src/direct_emit.bled)が、各関数の開始と終了、分岐、反復、短絡、直接呼出し、失敗からの復帰を x64 の命令に変換します。[PE 生成](../src/direct_pe.bled)が Windows の実行ファイルを組み立てます。プログラムの命令列を実行時に解釈する処理はありません。
3. [DLL の値の管理](values.ja.md)、文字列、コレクション、演算と実行上限は Bled で処理します。C17 がメモリ確保、ファイル入出力、引数などを受け持ちます。入力ごとの再ビルドはありません。呼出し深さは384、処理は中間命令換算で30億までです。読取り専用の定数表と参照表は8 MiB、機械語は24 MiB、ファイル全体は32 MiBまでです。
4. 初回のソース構築は CMake、C++20 と C17 を使用します。Windows x64 の MSVC ビルドで、BTO1 版が実行ファイルを生成し、その実行ファイルで次の世代を生成します。両方の7ファイルと、そこから戻した BTO1 を比較します。

仕様の参照先は Microsoft の [x64 呼出し規約](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170)、[PE 形式](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)、[例外処理用の表](https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64?view=msvc-170)です。
