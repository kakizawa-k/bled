# Tickets

[English](README.md)

2 テナントの問い合わせ窓口です。役は `requester`、`agent`、`admin` の 3 種類です。チケットは `open`、`in_progress`、`closed` の順に進みます。

| 操作 | ファイル名の先頭 | 確認できること |
|---|---|---|
| `GET /my/tickets` | `op_0000000c01` | 依頼者のチケットだけを返す |
| `GET /tickets` | `op_0000000c02` | 窓口の 2 つの役に一覧を見せる |
| `POST /tickets?priority=&title=` | `op_0000000c03` | 優先度と長さを検査し、チケット、先頭のメッセージ、監査を記録する |
| `GET /my/tickets/{id}` | `op_0000000c04` | 本人のチケットを 1 件読む。見えなければ 404 を返す |
| `POST /tickets/{id}/assign?assignee=` | `op_0000000c05` | 役を検査し、割り当てができなければ 404 を返す |
| `POST /tickets/{id}/start` | `op_0000000c06` | 未着手から着手済みにする。すでに着手済みなら書き込みを省く |
| `POST /tickets/{id}/close` | `op_0000000c07` | 着手済みから完了にする。完了済みなら書き込みを省く |
| `POST /tickets/{id}/reopen` | `op_0000000c08` | 管理者だけが再開できる。すでに未着手なら書き込みを省く |
| `POST /tickets/{id}/replies` | `op_0000000c09` | 返信と更新時刻を書き、完了済みなら 409 を返す |
| `GET /my/tickets/{id}/replies` | `op_0000000c0a` | 本人のチケットの返信を読む |
| `DELETE /tickets/{id}` | `op_0000000c0b` | 管理者が完了済みのチケットを削除する。2 表を順に更新して監査を残す |
| `GET /stats/tickets` | `op_0000000c0c` | 役を検査し、状態別に件数を集計する |
| `GET /tickets/{id}`, `GET /tickets/{id}/replies` | `op_0000000c0d`, `c0e` | 窓口の閲覧用。本人用の操作とは別に役を検査する |

## 見本を実行する

クローンした Bled のルートで Python 3.12 以降を使います。

```sh
python -m bled demo --example tickets --no-db --clean
```

14 操作が検査を通り、署名と検証の後、1 バイト変更したコピーは拒否されます。
模擬データで 56 件を実行して差異が 0 件になることを確認してください。
ポートは開きません。`--clean` はその実行で作った作業先を削除します。
中身を見るには `--clean` を `--work ../tickets-demo` に置き換え、新しい場所を指定します。

1 件だけ試す場合は次の内容を UTF-8 で `../tickets-request.json` に保存します。

```json
{"method":"GET","path":"/my/tickets"}
```

```sh
python -m bled run examples/tickets --input ../tickets-request.json --calls
python -m bled figures check examples/tickets
python -m bled build examples/tickets --out ../tickets-store
```

`dev.db.json` の `printer is jammed` が応答に含まれます。ログイン済みの利用者と DB の応答を模擬するため、
書き込みは保存されません。`build` の出力先には新しい場所を指定します。
[署名する前に](../../docs/tutorial.ja.md)、操作の契約と手順、`figures/world.json` と全体の図 4 枚を確認してください。

## 任意で HTTP を試す

Windows x64 または Linux x86-64 では、1 行目の起動後に `X-Bled-Ticket: demo` を付けて
`http://127.0.0.1:8720/my/tickets` へ GET を送れます。模擬 DB は 8723 で待ち受けます。
確認後は同じ作業先を指定して 2 行目で止めます。[ポートを変える方法](../../docs/reference_cli.ja.md#ports) もあります。

```sh
python -m bled dev up examples/tickets --out ../tickets-dev
python -m bled dev down --out ../tickets-dev
```

## 任意で PostgreSQL も使う

`python -m bled demo --example tickets --pg-bin <bin-directory> --clean` で `initdb`、`pg_ctl`、`psql` のある場所を
指定します。使い捨てのクラスタに [DB 側の守り](../../docs/guard.ja.md) を入れ、参照実行系から HTTP で試します。
`world.sql` はスキーマを表し、`db/product.sql` はフック、権限、行ポリシーを指定します。

## 各段階を再現する

新しい作業先を使います。2 行目と 3 行目は 1 行目の出力を読みます。

```sh
python examples/tickets/run_checks.py ../tickets-check
python examples/tickets/run_ref.py ../tickets-check
python examples/tickets/run_faults.py ../tickets-check
```

- `run_checks.py` は各操作の契約と手順、バイナリ、図を検査し、束を作って使い捨ての鍵で署名し検証します。
- `run_ref.py` は 56 件の応答と呼び出した式を確かめます。
- `run_faults.py` は無変更の対照例が通ることを確認してから故障を 1 件ずつ入れます。`OTHER` は想定した段階以外で拒否、`HOLE` はどの段階でも拒否しなかったことを示します。作れない故障や想定した段階で拒否できない故障があれば正常終了しません。

現在は **38 件中 36 件が想定した段階で拒否**され、`run_faults.py` の終了コードは 1 です。
残りは `delete_ticket.after` を空にした場合と、着手操作の冪等性を `none` にした場合です。
どちらも契約としては書ける形です。元のバイナリを使う試験では再生成した結果との不一致で
この 2 件も拒否され、合わせて 38 件すべてがどこかで止まります。新しい契約を承認するときは、
書き込み順と繰り返し時の扱いが意図どおりか確認してください。

`gen.py` は操作の契約、手順、式の番号、図 4 枚の生成元です。**実行すると隣のファイルを書き換える**ため、
使い捨てのコピーで試してください。`figures/world.json`、`dev.db.json`、SQL は別に管理しています。
`finding_body_range` は過去の調査資料です。本文の制約の現状は [手順の参照](../../docs/reference_flow.ja.md) にあります。
