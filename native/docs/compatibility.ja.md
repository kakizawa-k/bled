# 要求の入力、編集結果の試行、変更の一覧

[English](compatibility.md) · [旧コマンドの移行表](commands.ja.md)

この手順は単体版の展開先で試せます。Windows では `bledc-one` を `.\bin\bledc-one.exe` に、Linux では `./bin/bledc-one` に置き換えます。新しい出力名を使ってください。どの段階でも外部のデータベースやサービスには接続しません。

## 模擬データを使う

~~~sh
bledc-one new shop --run
bledc-one run shop --calls
bledc-one run shop --input shop/request.json --calls
bledc-one run shop --method GET --path /unknown
~~~

`new` は新しいパスか空のディレクトリを受け取ります。拡張子が `.bled` の場合は単一のサービスソースを新規作成します。最初の3例の応答は 200 です。最後は 404 が正しい応答です。`--calls` の `call_summary` は、式の番号 `number` と引数の個数 `arguments` を呼出し順に含めます。応答本文自体には模擬データが含まれます。引数の中身を調べる `--trace` はテスト専用です。実データに使用しないでください。

- `run shop` は存在すれば `request.json` と `dev.db.json` を使います。要求ファイルがないときは先頭の操作のメソッドと経路が既定です。`--db` で別の模擬応答を指定できます。単一のサービスソースでは要求と模擬データは別に用意します。
- `--input` にファイル名か `{"method":"GET","path":"/items"}` のような JSON を渡せます。メソッドは英字で、経路は `/` で始めます。ヘッダー名は HTTP のトークンで、大小文字だけ異なる重複も拒否します。旧研究版用の `--request` はファイルだけを受け取り、メソッドと経路の省略時は `GET` と `/` を使います。
- `--input`、`--request`、経路の直接指定は1つだけ選びます。`--calls` と `--trace` も同時には指定できません。`run` の `--fuel` には1〜30,000,000を指定します。生成済みの模擬アプリと `replay` は停止試験のため0も受け付けます。燃料を使い切ると実行停止を JSON で報告して3で終了します。通常のHTTP拒否応答では終了値は0です。

## 契約、流れ、生成物を比べる

~~~sh
bledc-one figures check --figures shop/figures shop/op_0000000001.contract.json
bledc-one emit --all shop --out emitted
bledc-one lib build --out shared.blex
bledc-one run emitted/op_0000000001.mouth.blex --project shop --lib shared.blex --input shop/request.json --db shop/dev.db.json --calls
bledc-one chain build shop --emitted emitted --out first
bledc-one chain build shop --emitted emitted --since first --compare first --verbose
~~~

`figures check --figures` にはすべての契約を指定します。順不同で、重複は拒否されます。`run` に渡した口のバイナリと共有ライブラリは比較にだけ使います。`--project` の全体を再検査し、再生成したバイナリと一致すること、隣の番号表・名前表があれば一致すること、要求がこの操作を選択することを確かめます。実行するのは再生成した内容です。署名済みのストアには対応しません。`matched_binary` が真でも承認済みとは限りません。

`chain build` の既定出力先は新しい `store` です。`--since` は前回の `store.pack.json` だけを変更の判定に使います。追加・削除・変更した項目、前後の指紋と再検査数を報告します。前回のデータも検査の結果も信頼せず、今回のチェックをすべて行います。過去のデータが正しいことを証明する機能はありません。比較の範囲は各操作とその名前表です。図や共有バイナリを含む11ファイルの完成形を比べるには `--compare` を指定します。

## 編集用テキストを試す

~~~sh
bledc-one decompile to-python shop/op_0000000001.flow.json -o edit.txt
bledc-one decompile to-flow edit.txt --like shop/op_0000000001.flow.json --out next.json
bledc-one flow check shop/op_0000000001.contract.json next.json
bledc-one decompile run edit.txt --contract shop/op_0000000001.contract.json --req shop/request.json --db shop/dev.db.json
~~~

`to-python` は Python に似た編集用の表示を作ります。`to-flow` は元の識別子や版を `--like` から持ち込み、定義した文法でデータとして読み直します。出力先を省くと画面に表示します。テキストを Python として実行することはありません。

`decompile run` では、契約と流れの検査、BLEX の生成、命令と経路の照合を行い、対象の操作だけを模擬実行します。隣の同名の流れがあればそのメタデータを取り込みます。なければ契約の識別子・版と既定の `http_tx1` を使います。隣の式番号表は再生成した番号と一致する必要があります。`--db` 省略時には内蔵の模擬応答を使います。プロジェクト全体の経路や図の検査には `view run` か `run` を使用します。契約の応答名を変えるなど、構文が正しくても契約に合わない編集は拒否されます。
