# 実行前に命令表とスタックを照合する

[English](runtime.md) · [案内](../README.ja.md) · [サービスの構築](store.ja.md) · [整数計算の実行ファイル](objects.ja.md)

サービスの操作と共有ライブラリで、BLEX 3 の命令、処理の行先、オペランドスタックの深さが対応しているかを調べます。検査する入力を実行せず、サーバーも起動しません。同梱の `examples/notes.bled` は公開見本です。小型版は `bledc` を `bledc-direct` に置き換えます。

~~~sh
bledc runtime table --out records.bin
bledc runtime table --compare records.bin
bledc build examples/notes.bled --out reviewed
bledc runtime check examples/notes.bled --build reviewed --out checks.json
bledc runtime check examples/notes.bled --build reviewed --compare checks.json
bledc runtime inspect reviewed/lib.blex
~~~

1. `runtime table` は組立て用の命令定義を使い、旧 Bled の `runtime/rt.py` と同じ4バイトの行を作ります。長さ、必要な入力数、スタックの増減、種別の順です。行0は全て0です。行1から43までが各命令に対応し、全体で176バイトです。呼出し命令の入出力数は、対象の手続きと共有ライブラリの宣言から補います。
2. `runtime check` はソースから組み立てた各操作と共有ライブラリを照合します。`--build` が指定された場合は、指定した一式の11ファイルと再生成結果のバイト一致も要求します。`--out` と `--compare` は JSON 形式の調査結果を保存または照合する指定です。保存先は新しいファイルを使います。
3. `runtime inspect` は1つの `.blex` だけを調べます。読み込める最大サイズは82,936バイトです。共有手続きの参照先には、この版に付属するライブラリを使います。元の契約に合っていることの確認にはソースを指定した `runtime check` を使ってください。

通常の検査で確定した命令番号と別に、[命令表を用いた検査](../src/runtime_isa.bled)でバイト位置を進めます。各命令の引数、分岐先、手続きの入口を照合し、入口から順に各地点の深さを再計算します。`roots` は入口のバイト位置、`peaks` は入口ごとの最大の深さ、`checked_steps` は静的に確認した命令数です。起動回数や実行時の最大メモリ量を示す値ではありません。通常検査と命令定義を一部共有し、独立した承認処理は行いません。

## x64 の定数による乗算

`program` と `object` の Windows x64 と Linux x86-64 出力では、直前に積んだ32ビット整数が符号付き8ビットの符号拡張と一致する場合に乗算の機械語を短縮します。分岐先に当たる乗算には適用しません。二つの元の命令に対する位置と実行上限の検査を保ちます。`layout.json` の `module.immediate_multiplications` は呼出しを展開した後に短縮した回数です。Linux の算術用プログラムが使うシステムコールは標準出力への書込みとプロセス終了の二つに固定しています。
