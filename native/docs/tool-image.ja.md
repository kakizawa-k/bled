# Bled が Bled のプログラムを読む

[English](tool-image.md) · [配布フォルダーで始める](../README.ja.md)

`.bto` はコンパイラーや変換ツールを動かす形式 BTO1 です。サービスの処理を表す BLEX 3 と用途が違います。以下の検査器、未使用関数を取り除くリンカーと参照実行系は Bled で書きました。配布物には同じ処理を行う `bledc bto` と `bled-tool.bto` が入っています。

```powershell
.\bin\bledc.exe bto check bin\bledc.bto --out report.json
.\bin\bledc.exe bto show bin\bledc.bto main
.\bin\bledc.exe build-tool tests\tool_virtual.bled --out hello.bto
.\bin\bledc.exe bto link hello.bto --out small.bto
.\bin\bledvm.exe --check small.bto
.\bin\bledc.exe bto eval small.bto --files tests\tool_files.json -- 世界
.\bin\bledvm.exe bin\bled-tool.bto eval hello.bto --files tests\tool_files.json -- 世界
```

検査とリンクだけでは読み込んだプログラムを実行しません。`check` はリテラル、関数名、入口、変数、引数、全命令とジャンプ先を検査します。関数ごとに先頭から到達できる位置で、スタックの不足、異なる深さでの合流、関数外への遷移を調べ、再エンコードして入力の全バイトと比較します。`--out` の一覧には各関数の定義位置、スタックの最大値、呼び出す関数と組込み操作が入ります。`show` では呼び出し元も分かります。文字列定数の内容は一覧に出しません。関数名は表示します。

`link` は `main` から呼ばれる関数と必要な定数を、元の並びを維持して集めます。実際には通らない分岐の呼出し、再帰、`attempt` も含めます。関数番号と定数番号を振り直し、元の関数内の命令位置や分岐先を維持します。再検査と再リンクのバイト一致を確認してから、新規ファイルを作ります。`doctor --root` は元のコンパイラー本体とソースの一致を調べるので、縮小後のファイルを配布版の `bin/bledc.bto` に置き換えないでください。

## 仮想ファイルで試す

`eval` には自分で作成した、または確認済みのツールを指定します。`--` 以降が `main(args)` の引数です。実行するツールの `read`、`write`、`mkdir`、`pathpart` 等は、指定された仮想ファイルだけを操作します。`--files` に指定する JSON は任意です。

```json
{"source/message":"Hello","source/bin":{"hex":"ff0012"}}
```

- 文字列は UTF-8 で、バイナリは16進文字列で与えます。ディレクトリーは入力から自動的に作ります。絶対パスと相対パスは仮想の `/` から始まります。区切りは `/` と `\`、大文字と小文字は区別し、`..` とドライブの指定は拒否します。`pathpart` の親と絶対パスはこの空間の名前で返り、ディレクトリーの一覧は名前順です。
- 戻り値は `exit`、出力は `stdout` と `stderr`、新しく作ったファイルとディレクトリーは `files` と `directories` です。上の例では `exit` が 7、`files` の `/result/log.txt` は `Hello 世界` です。ファイルは実際のディスクに作りません。ツールが正常に戻ると `bledc` 自身の終了値は 0 で、診断や上限超過は 2 です。`--out NEW.json` を選ぶと実行結果が実際のディスクに保存されます。入力の内容を出力に含めるプログラムがあるので、秘密の情報は渡さないでください。
- `--fuel` は1から1,000万命令まで。既定は100万、呼出しは192段まで。仮想ファイル合計8 MiB、ルートを含む最大4,096項目、出力は標準出力と標準エラー各1 MiB、結果の JSON は16 MiBまでです。1命令でも大量のメモリや時間を使うことがあります。評価器の外にも実行時間とメモリの上限を設けてください。

検査は構造に限ります。値の型、終了性、動作の等価性、提供元を保証しません。評価器は権限を隔離する OS の機能ではありません。通常の `bledvm.exe TOOL.bto` はファイルの読取りや新規作成が可能です。いずれの方法でも、未知のファイルを実行しないでください。
