# WebAssemblyの32ビット整数演算を調べる

次の例は空のディレクトリで実行します。`bledc` はコンパイラの実際のパスに置き換えます。Bled自身が、整数演算を1つずつ行う31個の純粋な関数をWasmで作ります。外部のWasm実行環境やPythonは不要です。

```text
bledc wasm test-ops --only i32.div_s --out division.json
bledc wasm test-ops --only i32.div_s --compare division.json
bledc wasm test-ops --module edges.wasm
bledc wasm test-ops --only i32.div_s --cases division-inputs.json
bledc wasm run edges.wasm i32_div_s --cases division-inputs.json
```

1行目では、符号付き除算に34×34通りの値を渡します。値を返すのが1,121件、除数が0で停止するのが34件、最小の負数を−1で割って停止するのが1件です。命令名は `i32.div_s` で、Bledに取り込む関数名は `i32_div_s` です。

`--module` は全31関数のWasmを保存します。`--cases` は1つの命令を指定したときだけ使えます。引数、停止番号、期待値を保存するので、同じファイルで変換の前後を確認できます。BTO実行環境のある開発用キットなら、次の経路も使えます。

```text
bledc wasm compile edges.wasm i32_div_s --out division.bto
bledvm division.bto --cases division-inputs.json
```

## 全件の検査

```text
bledc wasm test-ops --out operations.json
bledc wasm test-ops --compare operations.json
```

`--only` を省くと、単項6命令と二項25命令を合計29,104回検査します。境界値は旧Bledの `repro/wasm_entry_ops.py` の `int_edges(32)` と同じ集合です。0、符号境界、シフト数、8・16ビットの境界、交互のビット列を含みます。全体で値を返すのは28,967件で、ゼロ除算とゼロを除数とする剰余は合わせて136件、符号付き除算のオーバーフローは1件です。

WasmからBLX4を作り、再読して構造を比較します。各関数をBledライブラリへ変換し、BLEXでの実行結果をBLX4のスタック計算と照合します。BLEXでの停止106は、原因を確かめてオーバーフローの場合に限り112として記録します。燃料切れは不一致です。両経路は一部の算術処理を共有します。

各命令の `results_sha256` は引数の昇順で連結した結果のSHA-256です。二項は第1引数を外側にします。各結果は停止番号1バイト、値4バイトのリトルエンディアン表現で、停止した場合の値欄は0です。比較には末尾の改行まで同じファイルを使用します。出力先は新規ファイルに限ります。

対象は[WebAssemblyの命令](https://webassembly.github.io/spec/core/binary/instructions.html)のうち `0x45–0x4f`、`0x67–0x78`、`0xc0–0xc1` です。i64、浮動小数点、分岐、メモリアクセスはこの試験の対象外です。任意のWasmの実行や、全入力での正しさを保証する試験ではありません。

[呼び出せる関数への変換](wasm-bindings.ja.md) · [日本語の目次](../README.ja.md)
## 反復するときの検査

同じ命令の試験ではライブラリーと引数の個数を固定します。最初に引数を0とした呼び出し用のBLEXを検証します。各入力について実際にBLEXを作り、ヘッダー、ダイジェスト、行、データ、命令列を確認します。先頭の1個または2個の `push` の32ビット値だけが変わってよく、それぞれが指定した引数と等しいことを検査します。この範囲でだけ制御の流れとスタックの深さの検査結果を再利用します。

`wasm test-ops --compare operations.json` はさらに、全入力で通常の検証器を再実行し、解析結果の全項目と、再実行した値・停止番号・消費した命令数が一致することを確認します。通常の `lib run`、外部から読み込むBLEXやWasmの検証にはこの再利用を行いません。

`bled-dev test --only wasm` では、ヘッダー、行、命令列、引数などの異なる15件を個別に試します。ダイジェスト自体を試す場合を除き、変更した内容からヘッダーを作り直します。想定した検査で失敗したことと、元の入力の再試験が引き続き通ることを確認します。
