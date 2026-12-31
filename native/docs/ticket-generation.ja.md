# チケット管理の例をBledで組み立てる

キットのルートから実行する例です。Windowsでは `bin/bledc` を `.\bin\bledc.exe` に読み替えます。

```text
bin/bledc sample generate tickets --out support
bin/bledc sample generate tickets --compare support
bin/bledc replay support --cases tests/tickets.cases.json
bin/bledc source export support --out support.bled
```

最初のコマンドは14操作の契約、処理手順、式番号と、組織・関係・相関・依存の4図を作ります。合計46ファイルです。手入力のワールド定義も `support/figures/world.json` に保存します。入力を明示するときは次のようにします。

```text
bin/bledc sample generate tickets --world world.json --out another
```

`--world` のときはワールド定義以外の見本ファイルを読みません。既定ではキットの `examples/tickets.bled` か、リポジトリの `examples/tickets/figures/world.json` からワールド定義を取得します。作業場所が違う場合は `--root` でキットかリポジトリのルートを指定します。`--world` と `--root` は一緒に使えません。

## どこを変更するか

独自プロジェクトにするには、出力先の契約とフローを編集するか、エクスポートした `support.bled` を編集します。生成した直後のファイルは `--compare` で照合できます。編集した場合は元の例との差が報告されます。出力先には新しいパスが必要です。

生成元を変える場合は、次のBledソースを編集し、[コンパイラを作り直します](system.ja.md)。

- [問い合わせ](../src/ticket_reads.bled)には本人と担当者の閲覧、集計があります。
- [書き込み](../src/ticket_writes.bled)は作成、担当者の割り当て、返信、削除を定義します。
- [状態遷移](../src/ticket_transitions.bled)は作業開始、完了、管理者による再開、同じ要求を繰り返したときの処理を定義します。
- [式と監査](../src/ticket_model.bled)、[分岐と番号](../src/ticket_build.bled)、[全体図](../src/ticket_figures.bled)は共通です。

`--compare` は出力先を変更しません。既定で照合先のワールド定義を入力に使います。生成対象の46ファイルはCRLFをLFにした後で文字列全体を照合します。ワールド定義はJSONの値を比較します。さらに再ビルドして、操作ごとの指紋、束のバイト列、図を確認します。

生成や模擬実行にはPython、サーバー、データベースが要りません。ユーザーのデータや鍵、実DBの作成用ファイル、模擬リクエストは生成しません。出力は未署名です。

[公開例の確認](selftest.ja.md) · [目次](../README.ja.md)