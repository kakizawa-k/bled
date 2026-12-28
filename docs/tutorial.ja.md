# 操作を 1 つ増やし、store を承認する

[English](tutorial.md) · [クイックスタート](quickstart.ja.md) · [契約](reference_contract.ja.md) · [手順](reference_flow.ja.md) · [全体の図](reference_figures.ja.md)

クローンした場所で Python 3.12 以降を使います。プロジェクトや生成物はその隣に置きます。
store と鍵の出力先には新しい名前を使います。DB は不要です。

## 1. 最初の操作を作る

[クイックスタート](quickstart.ja.md)で `../shop` を作った場合は、そのまま使って次の節に進んでください。

```sh
python -m bled new ../shop --run
```

## 2. 原本を読む

`../shop` の次のファイルを開きます。操作 ID が契約と手順を結び付けます。

| ファイル | 読むところ |
|---|---|
| `op_0000000001.contract.json` | `GET /items`、テナント単位の読み取り、式 `list_items` と呼び出しの条件 |
| `op_0000000001.flow.json` | 利用者の情報を取得し、`list_items` を呼んで行を `items` として返す手順 |
| `figures/world.json` | 共通の機能群や表などを記載する全体契約 |
| `figures/{org,relation,correlation,dependency}.json` | 同じシステムを 4 つの側面から示す図 |
| `request.json` と `dev.db.json` | 要求と問い合わせの模擬結果。試験用のデータだけを使います。 |

## 3. 2 つ目の操作を加える

[短い見本](../examples/add_operation.py)を読んでから、最初のプロジェクトを指定して実行します。

```sh
python examples/add_operation.py ../shop
python -m bled contract check ../shop/op_0000000002.contract.json
python -m bled flow check ../shop/op_0000000002.contract.json ../shop/op_0000000002.flow.json
```

新しい契約が宣言する経路は `GET /items/recent` です。式 `recent_items` はテナントの条件を保ち、
ID の大きい順に 5 件を選びます。成功する枝はこの式を必須とし、手順がその式を呼びます。
見本のスクリプトは `recent.request.json` を作り、`dev.db.json` に `recent_items` の結果を 1 件加えます。
変更内容を確認してください。既に 2 つ目の操作がある場合、上書きを拒否します。

拒否も試せます。新しい手順の `recent_items` だけを `recent_item` に変え、
`flow check` をもう一度実行します。規則 `F20` が未知の式を示します。確認したら元に戻してください。

## 4. 全体の図を揃える

図を更新する前に一度確認します。**終了コードが 0 以外**になり、`/items/recent` を含む診断が出ます。
操作ごとに契約と手順が合っていても、まだシステム全体とは合っていません。

```sh
python -m bled figures check ../shop
```

この操作を加えることが正しければ、4 枚の図を生成し直し、差分を確認します。
共通の事実の変更は `figures/world.json` に書きます。ビルドや実行で図が自動更新されることはありません。

```sh
python -m bled figures emit ../shop
python -m bled figures check ../shop
python -m bled run ../shop
python -m bled run ../shop --input ../shop/recent.request.json --calls
```

初めの経路は 2 件、新しい経路は 1 件を返します。操作を選んでから模擬データを引くので、両方で式番号 10000 を使えます。
`--calls` は呼んだ式の番号と引数の個数を表示します。この模擬 DB では SQL を実行しません。

## 5. store を保存して承認する

```sh
python -m bled build ../shop --out ../shop-store
```

新しい store は未署名です。承認の前に原本、図の差分、ビルド結果を確認します。
鍵はリポジトリの外にある非公開の場所に一度だけ作ります。Windows では自分だけが読める場所を選びます。
既に鍵を持っている場合は `keygen` を省きます。

```sh
python -m bled seal keygen --out ../shop-keys
python -m bled seal sign ../shop-store --key ../shop-keys/seal.priv
python -m bled seal verify ../shop-store --pub ../shop-keys/seal.pub
python -m bled run ../shop-store --pub ../shop-keys/seal.pub --input ../shop/recent.request.json --db ../shop/dev.db.json
```

署名時に検査をすべてやり直します。検証は束、共有ライブラリ、store の内容を記した一覧も対象です。
公開鍵は別途信頼を確かめたものを使い、`seal.priv` は秘密にします。
`status: 200` と `{"items":[{"id":"2","title":"second"}]}` が返ります。
要求と模擬 DB は外部からの入力です。入力を変えても承認済みの操作は変わりません。
契約を変えたときは改めてビルドし、承認します。

## 6. ローカル HTTP も試す場合

Windows x64 と Linux x86-64 では、原本のプロジェクトと試用の鍵で動かせます。

```sh
python -m bled dev up ../shop --out ../shop-run
curl -H "X-Bled-Ticket: demo" http://127.0.0.1:8720/items/recent
python -m bled dev down --out ../shop-run
```

Windows では `curl.exe` を使います。開発用サーバーは模擬データを使います。
使い捨ての PostgreSQL で DB 防御も試すには[クイックスタート](quickstart.ja.md)へ進んでください。
個別に `emit`、`conform`、`chain build` を使う手順は[コマンド一覧](reference_cli.ja.md)にあります。
