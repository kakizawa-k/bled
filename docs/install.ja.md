# インストールと移行

[English](install.md) · [クイックスタート](quickstart.ja.md) · [コマンド一覧](reference_cli.ja.md)

## クローンした場所で実行する

Python 3.12 以降を使います。基準実行系にはビルド、コンパイラ、DB、パッケージ管理ツール、API キーは不要です。
`pyproject.toml` のあるディレクトリで実行します。

```sh
python --version
python -m bled demo --no-db --clean
python -m bled new ../shop --run
```

環境によっては `python` を `python3` や `py -3.12` に置き換えます。
`python -m bled doctor` で Python、OS、任意のツールを確認できます。
機械語の実行系や PostgreSQL の警告が出ても、手元の `run` は使えます。

## ほかのディレクトリから使う

現在の端末だけで `PYTHONPATH` を設定する方法があります。クローンした場所で次のいずれかを実行し、
作業ディレクトリに移動します。

| シェル | コマンド |
|---|---|
| bash、zsh | `export PYTHONPATH="$PWD"` |
| PowerShell | `$env:PYTHONPATH = (Get-Location).Path` |
| cmd.exe | `set "PYTHONPATH=%CD%"` |

仮想環境にインストールする方法もあります。クローンした場所で作成します。

```sh
python -m venv .venv
```

bash・zsh は `. .venv/bin/activate`、PowerShell は `.\.venv\Scripts\Activate.ps1`、
cmd.exe は `.venv\Scripts\activate.bat` で仮想環境を有効にし、次を実行します。

```sh
python -m pip install .
bled doctor
bled demo --example tickets --no-db --clean
```

ビルドには `setuptools>=77` が必要です。pip がビルドツールを取得することがあります。
オフラインではクローンした場所から直接実行してください。wheel にはデモ 2 組のデータと測定用の雛形が入ります。
インストール後は `python -m bled` でも `bled` でも同じ CLI を使えます。
署名を速くする任意の依存は `python -m pip install ".[sign]"`、入力の解析に使う任意の依存は
`python -m pip install ".[ingest]"` で追加できます。
機械語の HTTP 実行系は Windows x64 または Linux x86-64 の 64 bit Python が対象です。
DB も使うデモには PostgreSQL 16 のコマンドラインツールを使います。

## 以前のプロジェクトから移行する

契約、手順、全体契約、図、試験入力の原本を保存し、変更する前に差分を確認します。
共有ライブラリと生成するバイナリが変わったため、この版で新しい場所に組み直し、
[チュートリアル](tutorial.ja.md)に沿って自身の信頼する鍵で改めて承認してください。以前の承認は自動では引き継がれません。

利用者の情報を読む列は `bled/contract/common.json` の共通の式 `c.ctx` が定めます。
模擬 DB の `ctx` を指定している場合は、門の印、利用者 ID、テナント ID、役割の配列を JSON で表した文字列の順にします。

```json
{"ctx":{"status":0,"cols":["","u1","t1","[\"reader\"]"]}}
```

以前のアプリ固有の列を含む試験入力は変換が必要です。独自の DB の文も宣言した列に合わせてください。
役割の値を読み取った結果が配列でないとき、役割の検査はアクセスを拒否します。
新しい試験用クラスタへ導入する前に [DB 防御のロール](guard.ja.md) も確認してください。

## 困ったとき

| 症状 | 確認すること |
|---|---|
| `No module named bled` | `pyproject.toml` のある場所から実行するか、上記の方法でほかの場所から使えるようにします。 |
| 古いコマンドが出る | `python -c "import bled; print(bled.__file__)"` で読み込まれた場所を手元で確認します。絶対パスの公開は避けてください。 |
| 文字化け | UTF-8 の端末を使います。`python -X utf8 -B -m bled ...` なら Python のファイル入出力も UTF-8 になり、バイトコードを保存しません。 |
| 日本語で使いたい | 環境変数 `BLED_LANG=ja` を設定します。デモや一部の診断は英語です。 |
| ポートが使用中 | `run` はポートを使いません。`dev up` では `BLED_PORTS` 内の異なる空きポートを 2 つ選び、`dev down --out DIR` で同じ実行先を停止します。 |
| `initdb` が見つからない | `demo --no-db` を使うか、PostgreSQL の 3 ツールが入ったディレクトリを `--pg-bin` で指定します。 |
