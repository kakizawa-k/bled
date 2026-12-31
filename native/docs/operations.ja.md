# 操作単位の検査と出力

[English](operations.md) · [案内](../README.ja.md) · [サービスの構築](store.ja.md) · [命令表](runtime.ja.md)

編集中の契約1件だけでも検査できます。標準版の展開先で、公開例の先頭の操作を使う手順です。PowerShell なら `bledc` を `.\bin\bledc.exe` に置き換えてください。小型版で公開例を単一の `.bled` から取り出すときは、先に `bledc-direct source import examples/notes.bled --out notes` を実行し、下記の `examples/notes/` を `notes/` に読み替えます。

~~~sh
bledc contract check examples/notes/op_0000000a01.contract.json
bledc flow check examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json
bledc emit examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json --out one
bledc conform examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json one/op_0000000a01.mouth.blex --names one/lib.names.json --exprno one/op_0000000a01.exprno.json --verbose
~~~

- `contract check` は契約の形、対応するHTTPの規則、式番号の割当てを検査します。`flow check` では契約の識別子や版、処理の流れ、役割と監査の整合性も調べます。最初に見つかった問題で停止します。
- `emit` は発行した操作のバイナリ、式番号、共有の名前表を新しいフォルダーに書き、読み戻します。既定の出力名は `mouth_out` です。既存のフォルダーには上書きしません。`--compare` はファイルの集合と全バイトを照合します。
- `conform` は名前表と番号表を照合し、既存バイナリに対する経路比較に加え、改めて生成したバイナリとの全バイト一致も求めます。`--verbose` では経路数、命令数、確認した範囲を返します。ループの確認は0回と1回のモデルです。検査の通過は承認を意味しません。

## 全操作を確認する

~~~sh
bledc emit --all examples/notes --out emitted
bledc emit --all examples/notes.bled --compare emitted
bledc lib --out shared.blex
bledc chain build examples/notes --emitted emitted --figures examples/notes/figures --lib shared.blex --out review
bledc build examples/notes --compare review
~~~

`emit --all` は入力フォルダーの契約と流れを全件調べます。フォルダー入力のこの段階では全体図は不要です。1件でも発行できない場合は出力を開始しません。単一のサービスの `.bled` を指定した場合は全体図も検査します。式番号表を入力が持つ場合は、割当て結果との一致を求めます。公開例 notes の出力は操作6件で13ファイルです。

`chain build` は従来版の平置きのファイル構成、または `--emitted` に分けた操作ファイルを検査します。契約と流れを1つのフォルダーに置き、全体契約と4枚の図を直下の `figures` または `--figures` に置きます。`--lib` を指定した場合、内蔵ソースから作ったライブラリとの一致を求めます。省略時もライブラリは再生成します。比較範囲は独立した出力フォルダーで厳密です。同一フォルダーの平置きでは対象外のファイルも置けますが、余分な `.mouth.blex` と `.exprno.json` は拒否します。

`chain build` の出力は `build` と同じ11ファイルの未署名の一式です。過去の検査やタグは再利用せず全操作を検査します。`--since` は前回保存したデータとの相違を報告し、`--verbose` は経路の集計を出します。[操作例](compatibility.ja.md)を参照してください。署名、運用ストアの発行、操作別のサブフォルダー入力には対応しません。いずれのコマンドもデータベースへ接続せず、外部の生成プログラムを実行しません。

## 旧版で空の出力先を用意していた場合

`bledc emit --all examples/notes.bled --out empty --legacy-output` は空のフォルダーまたは新しい名前を受け付けます。6操作を書き出して13ファイルを読み直し、成功時に `emitted 6 mouth(s)` を表示します。入力のフォルダーに対応するフローがなければ終了値は2です。既存のファイルやリンク、空でないフォルダーを出力先とする指定は拒否します。`--legacy-output` は `emit --all` の明示した `--out` の直後に限って使用できます。既定のJSON出力と `--compare` の全バイト照合は従来どおりです。
