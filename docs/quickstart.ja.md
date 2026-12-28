# 最初の実行

[English](quickstart.md) · [インストール](install.ja.md) · [チュートリアル](tutorial.ja.md) · [コマンド一覧](reference_cli.ja.md)

Git と Python 3.12 以降を用意します。以降のコマンドはクローンしたディレクトリで実行します。
環境に合わせて `python` を `python3` や `py -3.12` に置き換えてください。
最初の 2 節は標準ライブラリのみを使い、クローン後の通信やポートの使用はありません。

## 1. プロジェクトを作って要求を送る

```sh
git clone https://github.com/kakizawa-k/bled.git
cd bled
python -m bled new ../shop --run
```

新しいディレクトリか空のディレクトリを選んでください。ここではクローンしたディレクトリの隣に作ります。
最後の 2 行に次の応答が出ます。

```text
status: 200
{"items":[{"id":"1","title":"first"},{"id":"2","title":"second"}]}
```

要求 `GET /items` は `../shop/request.json` にあります。`../shop/dev.db.json` の `second` を
`pear` に変更し、もう一度実行します。

```sh
python -m bled run ../shop
```

応答に `pear` が含まれます。要求のパスを `/missing` に変えると 404 が返ります。
チュートリアルに進む前に `/items` に戻してください。404 でも応答を返せた場合はコマンドが正常終了します。
検査で拒否した場合やファイルを読めない場合は終了コードが 0 以外になります。

毎回、契約と手順を読み、全体契約と 4 枚の図を照合します。バイナリの再生成による一致と経路ごとの一致を確かめ、
一時的な store に署名し、実行するバイト列を検証します。試用の鍵はメモリ内でだけ使います。
操作の追加や、自分で管理する鍵を使った再利用可能な store の承認は[チュートリアル](tutorial.ja.md)で試せます。

## 2. 同梱の 2 つのサンプルを試す

```sh
python -m bled demo --no-db --clean
python -m bled demo --example tickets --no-db --clean
```

| 見本 | 操作数 | 模擬データでの要求数 |
|---|---:|---:|
| [Notes](../examples/notes/README.ja.md) | 6 | 18 |
| [Tickets](../examples/tickets/README.ja.md) | 14 | 56 |

`tampered bundle refused: yes`、`differing: 0`、`result: OK` を確認します。
1 バイト変更したコピーはコード 33 で拒否されます。要求には元の store を使います。
生成物を調べるには `--clean` を外します。`--work DIR` で作業先を指定する場合は、まだ存在しないディレクトリを選びます。
生成した store とログはバージョン管理の外に置いてください。

## 3. ローカル HTTP を試す場合

Windows x64 または Linux x86-64 で、ループバックの空きポートを 2 つ使います。
機械語の実行系が検査済みのバイナリを読み、ローカルの模擬 DB が式の結果を返します。

```sh
python -m bled doctor
python -m bled dev up ../shop --out ../shop-run
curl -H "X-Bled-Ticket: demo" http://127.0.0.1:8720/items
python -m bled dev down --out ../shop-run
```

Windows では `curl.exe` を使います。券は試験用の値です。応答を変えたいときは
`../shop/dev.db.json` を編集して起動し直します。既定のポートは 8720 と 8723 です。
変更方法は[コマンド一覧](reference_cli.ja.md)にあります。ほかの OS では `run` で試せます。

## 4. PostgreSQL も試す場合

```sh
python -m bled demo --clean
python -m bled demo --example tickets --clean
```

PostgreSQL 16 の `initdb`、`pg_ctl`、`psql` を PATH に置き、一般ユーザーで実行します。
デモは使い捨てのクラスタを 127.0.0.1 で起動し、一時的な資格情報を使い、終了時に停止します。
ツールがなければ、その旨を表示して模擬 DB を使います。特定のインストール先を必須にするには
`--pg-bin DIR` を指定します。使う SQL は信頼できる見本に限ってください。
DB 防御の追加試験は Notes が対象です。[DB 防御の説明](guard.ja.md)

## 5. 動作を確認する

```sh
python -m bled selftest
python -m bled.measure selftest
```

機械語の自己検査では一時的にポート 8720、8721、8723 を使います。`NOTRUN` は未実行の検査です。
測定ツールの自己検査は、試験用の検査器に故意に誤りを入れます。`FINDING` はその検出結果です。
`FAIL` の合計も確認してください。

モジュールの探し方、日本語設定、以前のプロジェクトからの移行は[インストール](install.ja.md)に、
ローカルでのテスト手順は[貢献ガイド](../CONTRIBUTING.md)にあります。
