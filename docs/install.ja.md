# 入れ方

状態: 初期。この頁は、今の木に在る物を書く。頁の command は、木の外の scratch の dir から、`PYTHONPATH` で package を見つける形で流した (2026-11-27・Windows 11・Python 3.12)。**`pip install` は流していない**。まっさらな機械でも試していない。下の「pip で入れる」を見る。

## 要る物

- Python 3.12 以上 (`requires-python = ">=3.12"`)。
- `docs/quickstart.md` の command には、ほかに要る物が無い。package は必須の依存が無く、これらの command は network も DB も要らない。
- 任意: `cryptography` (extra の名前は `sign`)。入っていれば、自己検査が内蔵の Ed25519 を、これとも突き合わせる。入っていなければ、署名は内蔵の参照の実装 (RFC 8032) で行う。
- 機械語の実行系の command (`runtime`・`dev`) は、Windows x64 だけ。ほかの OS では `runtime`・`dev up`・`dev down` は `NOTRUN` (この OS では流せない) を出して、終了コード 2 で止まる。自己検査は (h) を理由つきの `NOTRUN` と数え、終了コードは 0 のまま。`bled run` (参照の実行系) は、どの OS でも動く。

## 木から流す (この頁を確かめた形)

`bled/` と `pyproject.toml` の在る dir で、または、その dir を `PYTHONPATH` に入れた、どこからでも:

```
python -X utf8 -B -m bled --help
python -X utf8 -B -m bled selftest
```

`-X utf8` は Windows の console で文字を読める様にする。`-B` は、木に bytecode を書かない為。どちらも必須ではない。message は英語 (日本語は `BLED_LANG=ja`。全体の図の規則の行は、どちらでも日本語)。

木の外の dir から動かす時は、shell ごとに 1 回、package の場所を設定する (細部は `docs/reference_cli.ja.md`):

```
# bash・この repository の根 (bled/ の在る dir) から
export PYTHONPATH=$PWD
# PowerShell
$env:PYTHONPATH = (Resolve-Path .).Path
# cmd.exe
set PYTHONPATH=%CD%
```

設定しないと `No module named bled` になる。`python -m bled doctor` は機械を確かめる (Python・OS・署名の library・実行系・PostgreSQL の client・port 8720 と 8723)。`python -m bled new <dir>` は、封まで通る、操作 1 つの雛形を書く。

`selftest` は、1 台の機械で、約 30 秒で `PASS 11, FAIL 0, NOTRUN 0` と出した (2026-11-27)。項目 (h) は、機械語の実行系と偽の DB を、port 8720 と 8723 で、ごく短く起こす。ほかの物がその port を使っている間は流さない。

## pip で入れる

`pyproject.toml` は、package 名 `bled` (版 0.0.1・license Apache-2.0)・console script `bled`・標準の build の道具 `setuptools.build_meta` (`setuptools>=68` が要る)・任意の extra `sign` を持つ。

```
pip install .            # この頁では流していない: 未確認
pip install ".[sign]"    # この頁では流していない: 未確認
```

入れる時に build の道具を package の置き場から取るので、network が要る。この頁の書き手は流していない。見込みの道であって、確かめた道ではない。確かめるまでは、上の「木から流す」が、流した道。

## package にまだ無い物

- 出し手は最小。契約と流れから、`examples/notes` の操作の形 (login の門・入力の検査・role の門・読み書き・冪等の鍵・待ちの仕事 1 つ・数の上限の在る繰り返し) の口の binary を作る。ほかの形は `cannot emit` で止まる。
- `figures check` は、全体の図 4 つを、契約と両方向で突き合わせて検査する。code や実行の記録から図を起こす道具 (`docs/whole_figures.md`) は含まれない。
- DB の側: `bled guard` は、名前を渡した PostgreSQL 16 に守りを入れる (`python -m bled guard install --port N --db NAME`。既に在る DB は、明示の引数が無ければ消さない)。`python -m bled demo` は、使い捨ての PostgreSQL を作る。`docs/quickstart.ja.md`。
- `docs/translate.md` の翻訳の compile と逆コンパイルは、研究の code で、package の命令ではない。
- `examples/notes/world.sql` は見本の世界の SQL の形だけ。DB を起こす命令は無い。

測った物と、まだ実装していない所は、`docs/status.md` を見る。
