# Bled から Linux x86-64 の実行ファイルを作る

[English](linux.md) · [案内](../README.ja.md) · [Windows 版](direct.ja.md) · [HTTP ファイル](http.ja.md)

## 配布版から再構築する

Ubuntu 24.04 の x86-64 で使う研究用です。実行には glibc と同梱の `libbledvalues1.so` が必要です。信頼できる場所に ZIP 全体を展開し、`bin` と `src` があるディレクトリで実行します。コンパイラーは Python、VM、外部のアセンブラーやリンカーを使用しません。新しい実行ファイルに実行権限が付かない場合があるため、確認したものにだけ `chmod u+x` を使います。

```sh
chmod u+x bin/bledc-direct
./bin/bledc-direct selftest
./bin/bledc-direct direct linux64 tool --source-dir src --out next
chmod u+x next/bled-app
cmp bin/bledc-direct next/bled-app
./next/bled-app direct linux64 tool --source-dir src --runtime next --compare next
./next/bled-app direct linux64 mock examples/notes.bled --out notes-app
chmod u+x notes-app/bled-app
./notes-app/bled-app --cases tests/notes.cases.json
./next/bled-app http encode tests/http-get.json --out get.http
./notes-app/bled-app --http get.http
```

`cmp` が成功したら、新しい実行ファイルは配布したものと同一です。`--compare` は、再生成した7ファイルの名前と全バイトを比較します。模擬サービスの期待値は18件、模擬DB呼出し40回、189,233命令です。最後のコマンドではローカルの HTTP 200 応答を表示します。新規作成専用なので、再実行時は別の出力名を使います。

- `direct linux64 tool PATH.bled ...` で自作のツールも変換できます。`fn main(args)` が入口です。`direct` の直後の OS を省略すると、従来どおり Windows x64 が選ばれます。Linux 上でも `linux64` を明記します。
- 実行ファイルと同じディレクトリに値ライブラリが必要です。`--runtime DIR` の省略時には作業ディレクトリの `bin` を調べます。対象 OS に対応する正式な値ライブラリがあれば Windows から Linux 用に、Linux から Windows 用にも出力できます。
- `project.json` は生成結果の情報です。出力先の `LICENSE`、`Bled-NOTICE`、`NOTICE`、`Blood-MIT.txt` を一緒に保管してください。配布元の認証や本番承認を行う機能はありません。ローカルファイルを読むツールとして、確認した入力だけを扱ってください。

## ソースから最初に構築する

ソースのルートで CMake 3.20 以降と C++20、C17 のコンパイラーを使います。次は単一構成のビルドツールを使う場合です。

```sh
cmake -S native -B bled-build -DCMAKE_BUILD_TYPE=Release
cmake --build bled-build --target direct_compiler --parallel 2
./bled-build/direct/Release/bledc-direct selftest
```

このターゲットでは、[最小の翻訳器](../bootstrap/seed.cpp) から Bled の第1世代を用意し、[VM](../host/bto_vm.cpp) で BTO1 形式のコンパイラーを実行して第2世代の実行ファイルを作ります。第2世代が第3世代を生成します。[構築手順](../bootstrap/direct.cmake)は7ファイルの一致と第3世代が再生成した BTO1 の一致を検査します。`cmake --build bled-build` では C++ 経由の実行形式も作ります。全体を構築後、`ctest --test-dir bled-build --output-on-failure` で試験できます。

## 生成する内容と上限

[ELF64 の生成](../src/direct_elf.bled) は位置独立の実行ファイルを組み立てます。読取り用の領域、起動時に参照を解決する領域、命令の領域を分けます。動的リンカーは `/lib64/ld-linux-x86-64.so.2` です。`$ORIGIN` を使って値ライブラリを指定します。運用時は実行場所と環境変数も信頼できるものに限定してください。

[命令生成](../src/direct_emit.bled)は Bled の関数、直接呼出し、分岐、失敗時の復帰を機械語にします。[値ライブラリ](values.ja.md)は Bled で文字列、コレクション、演算を実装し、C17 で OS の入出力などに接続します。呼出し深さは384、実行は中間命令換算で30億までです。定数と参照表などは8 MiB、機械語は24 MiB、実行ファイルは32 MiBまでです。

参考にした仕様は [ELF の動的リンク](https://gabi.xinuos.com/elf/08-dynamic.html) と [x86-64 System V ABI](https://gitlab.com/x86-psABIs/x86-64-ABI) です。
