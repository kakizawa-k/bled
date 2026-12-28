# Notes

[English](README.md)

2 テナントのノートサービスです。各テナントには一般利用者と管理者がいます。

| 操作 | ファイル名の先頭 | 確認できること |
|---|---|---|
| `GET /notes` | `op_0000000a01` | ログインを確認し、一覧を読み取る |
| `POST /notes?title=...` | `op_0000000a02` | タイトルの範囲を検査し、ノートと監査を記録する |
| `DELETE /notes/{id}` | `op_0000000a03` | パス変数と管理者権限を確認し、該当行がなければ 404 を返す |
| `PATCH /notes/{id}` | `op_0000000a04` | JSON 本文と冪等キーを使う。重複なら 409、対象がなければ 404 を返す |
| `POST /outbox/{id}` | `op_0000000a05` | メール送信の依頼を出箱に積む |
| `POST /notes/purge` | `op_0000000a06` | 本文の ID をたどり、最大 50 回書き込む。空なら書き込まず成功する |

## 見本を実行する

クローンした Bled のルートで Python 3.12 以降を使います。

```sh
python -m bled demo --no-db --clean
```

6 操作が検査を通り、署名と検証の後、1 バイト変更したコピーは拒否されます。
模擬データで 18 件を実行して差異が 0 件になることを確認してください。
ポートは開きません。`--clean` はその実行で作った作業先を削除します。
中身を見るには `--clean` を `--work ../notes-demo` に置き換え、新しい場所を指定します。

1 件だけ試す場合は次の内容を UTF-8 で `../notes-request.json` に保存します。

```json
{"method":"GET","path":"/notes"}
```

```sh
python -m bled run examples/notes --input ../notes-request.json --calls
python -m bled figures check examples/notes
python -m bled build examples/notes --out ../notes-store
```

`dev.db.json` の `hello` が応答に含まれます。ログイン済みの利用者と DB の応答を模擬するため、
書き込みは保存されません。`build` の出力先には新しい場所を指定します。
[署名する前に](../../docs/tutorial.ja.md)、操作の契約と手順、`figures/world.json` と全体の図 4 枚を確認してください。

## 任意で HTTP を試す

Windows x64 または Linux x86-64 では、1 行目の起動後に `X-Bled-Ticket: demo` を付けて
`http://127.0.0.1:8720/notes` へ GET を送れます。模擬 DB は 8723 で待ち受けます。
確認後は同じ作業先を指定して 2 行目で止めます。[ポートを変える方法](../../docs/reference_cli.ja.md#ports) もあります。

```sh
python -m bled dev up examples/notes --out ../notes-dev
python -m bled dev down --out ../notes-dev
```

## 任意で PostgreSQL も使う

`python -m bled demo --pg-bin <bin-directory> --clean` で `initdb`、`pg_ctl`、`psql` のある場所を
指定します。使い捨てのクラスタに [DB 側の守り](../../docs/guard.ja.md) を入れ、参照実行系から HTTP で試します。
`world.sql` はスキーマを表し、`db/product.sql` はフック、権限、行ポリシーを指定します。

## 1 操作を詳しく見る

```sh
python -m bled contract check examples/notes/op_0000000a01.contract.json
python -m bled flow check examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json
python -m bled emit examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json --out ../notes-one
python -m bled conform examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json ../notes-one/op_0000000a01.mouth.blex --names ../notes-one/lib.names.json --exprno ../notes-one/op_0000000a01.exprno.json
```

これは 1 操作の道筋を検査します。全体を通すには再生成したバイナリとの完全一致と全体の図の照合も必要です。
個別の時間は `chain build --timing` と `seal sign --timing` で測れます。
`chain build --since` は変更のない単位を再利用できます。署名はすべてを再検査します。

## 過去の測定

同じ 6 操作を別の ID で複製して 1 台の機械で測った当時の記録です。全体の図の検査も含みます。
測定スクリプトはこのリポジトリに含まれていません。別環境での速さは保証しません。

| 操作数 | 検査と store の書き出し | 再検査と署名 | 合計 | 1 操作変更して `--since` |
|---|---|---|---|---|
| 6 | 0.05 s | 0.08 s | 0.13 s | 0.02 s |
| 500 | 3.2 s | 3.0 s | 6.2 s | 0.14 s |
| 1,500 | 9.6 s | 9.2 s | 18.8 s | 0.46 s |
