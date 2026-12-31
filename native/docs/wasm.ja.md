# WebAssembly の整数関数を Bled に変換する

[English](wasm.md)　[共有手続きの文法](library.ja.md)

配布フォルダーで、負の結果を0にする引き算を試せます。`sub_floor(a,b)` は、符号なしの値として `a < b` のとき0、それ以外で `a - b` を返します。出力先には新しい名前を指定します。

```powershell
.\bin\bledc.exe wasm example --out floor.wasm
.\bin\bledc.exe wasm inspect floor.wasm
.\bin\bledc.exe wasm translate floor.wasm --out floor.blx4
.\bin\bledc.exe wasm verify floor.blx4
.\bin\bledc.exe wasm run floor.blx4 sub_floor 100 28
.\bin\bledc.exe wasm run floor.wasm sub_floor 28 100
.\bin\bledc.exe wasm lift floor.blx4 sub_floor --out floor.blib
.\bin\bledc.exe lib run floor.blib wasm_entry 100 28
```

実行の `values` は順に `[72]`、`[0]`、`[72]` です。`lift` が出力した `floor.blib` は Bled の手続きのソースで、入力モジュールを手放した後も編集、再コンパイル、実行できます。

## 変換の範囲

- `wasm profile` で上限を表示します。WebAssembly バイナリ版1、入力は最大1 MiB。引数0〜8個、戻り値1個で、すべて `i32`。直線的な局所変数、定数、算術、符号付き・なし比較、ビット演算、シフト、回転、ビット数、8・16ビットの符号拡張、`drop`、`select`、型付き選択と末尾の `return` を扱います。
- 型256件、関数128件、エクスポート128件まで。名前は96文字以内のASCII識別子です。引数・局所変数・途中の最大スタックで計32スロット。関数ごとに入力の終端を含めて1,536命令まで。変換後にも1,536命令の上限があります。標準の BLEX コード長や手続きの検査も適用します。
- 元の Bled の受け口と同様、メモリ宣言は1個必要です。この版はページの上下限だけを保持します。メモリアクセス、関数のインポートと呼び出し、表、データ、外部ポート、開始関数、構造化ループ、64ビット値、浮動小数点、機械語や実行ファイルの作成は対象外です。
- `translate` は Bled の `BLX4` 版5を生成し、読み直して一致を検査します。`verify` はその範囲で、ダイジェスト、宣言数、型、データ、各関数の開始、選択分岐の行き先、局所番号、演算の必要数と結果数、末尾を確認します。任意の Wasm 全体の検査器や、配布元を認証する署名の役割はありません。

## 実行と停止

`wasm run` は元の入力または単位ファイルから選択した手続きを Bled の `.blib` にして、BLEX 3 に翻訳し、模擬実行系の閉じた領域で動かします。結果を変換前の BLX4 命令と照合します。符号なしの基本演算は両者で共有しています。`--fuel N` と `--cases 入力.json` は [lib run](library.ja.md) と共通です。引数と返り値は0から4,294,967,295で表します。大きな符号付き負数も同じビット列をこの範囲で渡します。

実行予算の消費は101、0除算は106。`-2147483648 / -1` は BLX4 で112となり、`wasm run` の単発実行は `stop=112` と `blex_stop=106` を返します。書き出した `.blib` を単独で実行すると、この2種類の算術停止はどちらも106です。停止原因を区別したいときは `wasm run` を使用します。

## 選択処理を表示する

```powershell
.\bin\bledc.exe wasm flow floor.wasm sub_floor --out floor.json
.\bin\bledc.exe wasm to-javascript floor.wasm sub_floor --out floor.mjs
.\bin\bledc.exe wasm to-bled floor.wasm sub_floor --out floor.bled
```

この表示は、引数1〜2個で追加局所変数のない、減算・等価比較・符号なしの大小比較・選択などの狭い範囲です。`flow` は単独の手続きを調べる中間データです。`to-python` は Bled のテキスト表示用です。どのコマンドも生成したスクリプトを実行しません。

元になった Bled のモジュールは [NOTICE](../NOTICE) にあります。検査と変換は `src/wasm*.bled` にあり、実行時にPython、外部のWasm環境、コンパイラサービスを呼び出しません。

## 単独のツールを作る

```powershell
.\bin\bledc.exe wasm compile floor.wasm sub_floor --out floor.bled
.\bin\bledc.exe wasm compile floor.blx4 sub_floor --out floor.bto
.\bin\bledc.exe build-tool floor.bled --out rebuilt.bto
.\bin\bledvm.exe floor.bto 100 28
.\bin\bledvm.exe rebuilt.bto 28 100
.\bin\bledvm.exe floor.bto --licenses
```

`.bled` はツール用の Bled ソースです。`evaluate` で式を確認できます。`.bto` は単独の BTO1 プログラムで、実行時に必要なのは `bledvm.exe` とこのファイルです。Wasm もコンパイラー像も使いません。両経路の生成バイトを比較できます。必要なヘルパーだけを取り込み、定数の計算を事前に済ませます。元の計算順で0除算と符号付き除算の桁あふれを区別し、異常終了時は終了値3と `stop` を返します。

`--cases 試験.json` で `args`、任意の `want` と `stop` のある配列を渡せます。2 MiB、8,192件まで。入力は符号なし32ビットで、期待値や期待した停止番号との不一致は終了値2です。信頼する入力から自分で生成した BTO1 だけを実行します。

## 外部機能の条件を点検する

`wasm policy requests.json` には、下の形の配列を渡します。`declared` は要求、`granted` は比較用の許可一覧です。予約名の `bled_gpu.`、`bled_simd.`、`bled_tensor.` は既定で無効です。`allow_extensions` が真でも許可一覧に一致しなければ拒否します。`threads` と `memory_bytes` は任意の組で、既定の上限は16,777,216と1 GiB。`max_threads` と `max_bytes` で試験上の上限を指定できます。

```json
[{"declared":["local.example"],"granted":["local.example"],"threads":4,"memory_bytes":1024}]
```

各結果の `index` は最初に拒否した位置（0始まり）です。1件でも不可なら終了値1です。この機能は条件表だけを比較します。デバイス探索、プロセスの起動、実際の権限付与は行いません。`wasm selftest` は加算と下限付き引き算の8例、BLX4の往復、予約名の拒否を検査します。

## 読み取り専用のファイル表と関数の宣言

```powershell
.\bin\bledc.exe wasm files build tests\virtual_files.json --out layout.bin
.\bin\bledc.exe wasm files check layout.bin
.\bin\bledc.exe wasm files compare tests\virtual_files.json layout.bin
.\bin\bledc.exe wasm ports list
.\bin\bledc.exe wasm example --out calc.wasm
.\bin\bledc.exe wasm ports audit calc.wasm
```

`wasm files` は旧版の `fs_image` のヘッダー、32バイトの項目、子の一覧、名前、引数と内容を Bled で生成します。JSON の `argv` は引数の文字列一覧です。`mounts` の各項目には仮想の名前 `name`、相対名から UTF-8 文字列または `{"hex":"00ff"}` への対応 `files` と、任意のディレクトリー名の配列 `dirs` を記入します。実際のディレクトリーは読み込みません。ルートは64個、ファイルとフォルダーを合わせて16,384件、完成時のバイナリは8 MiBまでです。引数とファイル内容は平文で入るので、公開用のデータだけを使ってください。

`check` は項目の範囲、親子関係、並び、パディング等を読み戻し、再構築した全バイトと比較します。ファイル内容の変更を検出するには `compare` で元の JSON に対して照合します。この形式に署名や実行コードは含めません。

`wasm ports audit` は関数宣言に限った静的な照合です。型、外部関数、定義する関数の型番号、公開名を読み取り、元の Bled が公表した7種類と外部関数の名前・型を比べます。`i` は i32、`l` は i64、`>` より後は返り値です。`wasm ports shim FILE.wasm` は旧版 `_ports_data.py` の橋渡し用モジュールにある外部7関数と公開38関数の宣言と比較します。出力の `unexamined` は内容を検査していない節です。検査対象から外れた命令が正しいこと、実行や機能の利用を認めたことを意味しません。`wasm run` などの整数関数の実行条件は変わりません。

`wasm to-bled` は指定の公開名を使い、Bledの関数を一つ出力します。組み込み名、予約語、`main` や試験用の名前を避けたBled識別子が必要です。引数を符号なし32ビット整数として検査し、局所変数を再代入してもスタックに載せた値を保ちます。減算は2の32乗を法とします。自作の入口と一緒に翻訳するか、試験と一緒に `bledc bto test` に渡します。Bled単独の試験では、整数の参照実装、BLEX実行、`wasm bindings` の結果と照合します。JavaScriptやPythonの実行系は起動しません。
