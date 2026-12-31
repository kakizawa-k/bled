# Bled から値ライブラリを作り直す

[English](values.md)

コンパイラー自身が使っている辞書、文字列、演算、呼出しの管理を `values/src` の Bled 関数で実装しました。既存のライブラリと `bledc-direct` があれば、`runtime values` で Bled 部分をもう一度変換できます。その後に C17 の接続部分と組み合わせてライブラリを作り、新しいプロセスで次のコンパイラーを試します。作業中のライブラリは上書きしません。

## 配布版で試す

展開したフォルダーで `bin`、`src`、`values` が見えることを確認します。最初の変換と比較までには付属の Bled だけを使います。共有ライブラリの構築には CMake 3.20 以降と対象 OS 用の C17 コンパイラーが必要です。再試験では出力名を変えるか、新しい場所に展開します。確認済みのソースと実行ファイルだけを使ってください。

### Windows x64 と Visual Studio 2022

~~~powershell
.\bin\bledc-direct.exe runtime values values\src --out rebuilt.inc
.\bin\bledc-direct.exe runtime values values\src --compare rebuilt.inc
$c = (Resolve-Path .\bin\bledc-direct.exe).Path
cmake -S values -B value-build -A x64 "-DBLED_COMPILER=$c"
cmake --build value-build --config Release
.\bin\bledc-direct.exe runtime values values\src --compare value-build\values.inc
.\bin\bledc-direct.exe direct tool --source-dir src --runtime value-build\Release --out check-app
.\check-app\bled-app.exe selftest
.\check-app\bled-app.exe direct tool --source-dir src --runtime check-app --compare check-app
~~~

### Linux x86-64 と単一構成のビルドツール

~~~sh
chmod u+x bin/bledc-direct
./bin/bledc-direct runtime values values/src --out rebuilt.inc
./bin/bledc-direct runtime values values/src --compare rebuilt.inc
cmake -S values -B value-build -DCMAKE_BUILD_TYPE=Release -DBLED_COMPILER="$PWD/bin/bledc-direct"
cmake --build value-build
./bin/bledc-direct runtime values values/src --compare value-build/values.inc
./bin/bledc-direct direct linux64 tool --source-dir src --runtime value-build --out check-app
chmod u+x check-app/bled-app
./check-app/bled-app selftest
./check-app/bled-app direct linux64 tool --source-dir src --runtime check-app --compare check-app
~~~

`selftest` は `"selftest":"pass"` を含む JSON を返します。最後の `--compare` はコンパイラー本人が再生成した7ファイルをバイト単位で照合します。異なる C コンパイラーで作った DLL や SO 同士のバイト一致は前提にしません。

## どの処理を Bled で書けるか

| ファイル | 担当する処理 |
|---|---|
| [storage.bled](../values/src/storage.bled) | 小さい整数を直接格納し、大きい値やオブジェクトを参照で保持。最後の参照がなくなったら待ち行列を使って解放 |
| [maps.bled](../values/src/maps.bled) | 挿入順を保つ辞書、リスト、キーの探索、比較 |
| [numbers.bled](../values/src/numbers.bled) | 64ビット整数の範囲確認、基数、倍精度数を元に戻せる短い文字列の選択 |
| [decimal.bled](../values/src/decimal.bled) | 十進表記と有限の倍精度数との相互変換、中点を偶数へ丸める処理、往復できる最短の桁数の選択 |
| [strings.bled](../values/src/strings.bled) | UTF-8、バイト列、分割、結合、置換 |
| [files.bled](../values/src/files.bled) | パス、ディレクトリ、ファイル、メモリ情報に関する処理 |
| [primitives.bled](../values/src/primitives.bled) | 48種類の組込み操作の名前と引数の個数、呼び分け |
| [calls.bled](../values/src/calls.bled) | 定数表、引数、関数の呼出し、スタック、反復、失敗時の復帰と実行上限 |
| [errors.bled](../values/src/errors.bled) | 処理中の関数とエラー箇所の表示 |

[変換器](../src/value_emit.bled) は通常の Bled ツール言語の字句・構文解析を使います。ライブラリ内部に限り、値は64ビットの整数と範囲を確認するメモリブロックの番号で表します。加算などは64ビットで折り返し、右シフトは論理シフト、比較と除算は符号付きです。通常のツールでの整数の加減乗除は範囲を検査します。関数、条件、`while`、短絡演算が使えます。リストや辞書のリテラル、添字、`for`、`attempt`、`embed assets` は生成対象外です。

`runtime values` は直下の `.bled` 最大128ファイル、合計8 MiB を読み、23個の `api_` 関数と引数の個数を確認します。出力は16 MiB 以下の新しい `.inc` です。`compiled` は常に `false` です。比較では出力を変更せず、一致時に `compared` が `true` になります。CLI が C コンパイラーを呼ぶことはありません。

## 残っている接続部分と制限

- [platform.h](../values/platform.h) はメモリ確保と範囲の検査、バイトの移動、実数の基本演算を行います。過去の値ソースとの互換性のため残した十進変換の入口は、今の値ソースからは呼びません。[system.h](../values/system.h) は OS の引数、ファイル、ディレクトリ、メモリ情報を扱います。[entry.c](../values/entry.c) が命令から呼ばれる C の入口です。
- 実行は1コマンド1スレッドです。呼出しは384段、実行量は中間命令換算30億、ファイルと文字列は32 MiB が上限です。最後の参照を手放しても循環する値はコマンド終了まで残ります。任意のライブラリソースを隔離して実行する機構はありません。
- 配布版からの再構築には Python、VM、C++ コンパイラーは不要です。`native/single` の初回構築には C17 を使用します。`native` から最初の翻訳器を用意する従来の手順は C++20 を使い、VM、`bledc` と `native` コマンドの出力にも C++ が残ります。旧ライブラリはソース全体の構築時に `-DBLED_LEGACY_VALUES=ON` で比較に使えます。
- 実行結果の照合は配布者の認証、署名、本番利用の承認を行いません。ライセンスと権利表示を同梱してください。

## 4桁単位の変換

[整数の変換](../values/src/numbers.bled)は、4文字以上残っているときに4バイトをまとめて調べ、十進・十六進に応じて変換します。最小の負数も扱うため負数側に蓄積します。まとめて進めない場合は1桁の処理に戻ります。[JSON](../src/json.bled) の引用符、バックスラッシュ、制御文字、数字の検出も、4バイト単位と1バイト単位の判定を組み合わせます。元のBloodの関数は [NOTICE](../NOTICE) に記載しています。

[試験コード](../tests/digits.bled)は `src/core.bled`、`src/json.bled` と一緒にコンパイルします。`--small` で7,168通りのバイト位置、`--tables` で十進4桁、十六進4桁、隣接する2バイトの全組を確認します。