# 最初の 1 歩

状態: 初期。節 0 (`demo --no-db`)・1・3〜6 の命令は、2026-11-27 の夜に (Windows 11・Python 3.12)、木の外の scratch dir から、`PYTHONPATH` に `bled/` の在る dir を入れて、そのまま流した (`docs/install.ja.md`)。出力の行は、実際に出た物。port を開ける 2 つ (全部の `demo` と `selftest`) は、この直しでは流していない: 数字は確かめた記録から。きれいな機械では流していない。節 7 に、流していない物を書く。

`python` は、手元の Python 3.12 のこと。`-X utf8 -B` は任意 (`docs/install.ja.md`)。

## 0. 5 分: 1 命令

```
python -m bled demo
```

一時の置き場に、使い捨ての PostgreSQL 16 を作り、全部の道を歩きます (確かめた機械での出力は README: 43 秒・HTTP の要求 19 本・ほかの組の行に届いた回 0・攻め 180 種で通った物 0・守りの網を外すと 50 が通る)。`initdb`・`pg_ctl`・`psql` が要ります (`--pg-bin`)。守りの数字 (ほかの組の行に届いた回 0・攻め) は PostgreSQL が在る時にだけ出ます。demo は一時の置き場を残します (`--clean` で消す)。DB 無しの `python -m bled demo --no-db` は、こう終わりました (1 秒):

```
bled demo summary (1s):
  sealed bundle: 6 operations admitted, store verified
  tampered bundle refused: yes
  fake-database requests: 18, differing: 0
  result: OK
```


## 1. 命令を見る

```
python -m bled --help
```

命令: `selftest`・`doctor`・`new`・`contract check`・`flow check`・`conform`・`emit`・`run`・`dev up|down`・`figures check|emit`・`chain build`・`seal keygen|sign|verify`・`runtime build|start|stop`・`lib build`・`measure`・`guard` (DB の側。`python -m bled guard ...` か `python -m bled.guard ...`)・`demo`・`scan`。終了 code: 0 (合う)・1 (合わない)・2 (読めない・使えない・`cannot emit`)。全部の引数は `docs/reference_cli.ja.md`。message は英語 (日本語は `BLED_LANG=ja`)。

## 2. 自己検査を流す

```
python -m bled selftest
```

そのほか: network も GPU も要らない。1 項目 1 行 (`PASS`・`FAIL`・`NOTRUN`) の後に合計が出る。最新の直しの後は `PASS 15, FAIL 0`、その前は約 30 秒で `PASS 11, FAIL 0, NOTRUN 0`。見本の操作 (契約と流れの検査・conform・誤りを入れた 88 個を狙った段が拒む・見本の書き換え 1,199 件で通った 0)・Ed25519 と RFC 8032 の試験の値 1・検査の束と判・全体の図・出し手・共有の部品・参照の実行系・機械語の実行系を含む。機械語の部分は、実行系と偽の DB を port 8720 と 8723 で、ごく短い間起こす。

## 3. 見本の操作を 1 つ、検査して組む

見本は `examples/notes`。小さい notes の service の操作 6 つ。`N` をそこに置き、scratch の dir で作業する。

```
N=path/to/examples/notes
python -m bled contract check $N/op_0000000a03.contract.json
  contract ...op_0000000a03.contract.json: ok
python -m bled flow check $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json
  flow ...op_0000000a03.flow.json: ok
python -m bled emit $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json --out w
  wrote a 1525-byte mouth to w
python -m bled conform $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json \
    w/op_0000000a03.mouth.blex --names w/lib.names.json --exprno w/op_0000000a03.exprno.json
  OK op_0000000a03.mouth.blex  paths: mouth 3, contract+flow 3, procedures 1, ...
```

`emit` は、口の binary (`<id>.mouth.blex`)・式の番号・名前の表を書く。`conform` は、binary の道の全部を、契約と流れの道の全部と比べる。片側にだけ在る道は失敗。conform の通りは 2 つ目の検査で、1 つ目は、今の契約と流れから `emit` が出し直した binary と 1 byte も違わない事 (見本の 6 操作の binary は 723・1259・1525・2082・1204・1336 byte で、指紋を足す前より 32 byte ずつ大きい)。

## 4. 全体の図を調べ、共有の部品を組み、通し、判を押し、確かめる

ほかの 5 操作 (`op_0000000a01` から `op_0000000a06`) にも `emit` を流してから:

```
python -m bled figures check --figures $N/figures $N/op_0000000a01.contract.json \
    $N/op_0000000a02.contract.json $N/op_0000000a03.contract.json \
    $N/op_0000000a04.contract.json $N/op_0000000a05.contract.json $N/op_0000000a06.contract.json
  OK op_0000000a01
  OK op_0000000a02
  OK op_0000000a03
  OK op_0000000a04
  OK op_0000000a05
  OK op_0000000a06
cp $N/*.contract.json $N/*.flow.json w/
python -m bled lib build --out lib.blex
  built the shared library: 36843 bytes, 138 procedures -> lib.blex (+ .names.json)
python -m bled chain build w --out store --figures $N/figures --lib lib.blex
  admitted 6, rejected 0, whole figures ok
python -m bled seal keygen --out keys
  wrote seal.priv (secret, keep it out of the repository) and seal.pub to keys
python -m bled seal sign store --key keys/seal.priv
  OK sealed
python -m bled seal verify store --pub keys/seal.pub
  ok (0)
```

- `chain build` は、`w` の口に検査の束を流し、通った物を `store` に書く。口が入るのは、今の契約と流れから `emit` が出し直した binary と 1 byte も違わない時だけ (出し手は、契約・流れ・式の番号の指紋 32 byte を全部の binary に入れる)。道ごとの突き合わせ (`conform`) も通らなければならない。`--figures` が無いと `whole figures absent` と出て、その store は封が出来ない。図の検査は両方向: 操作が組織図に無い契約は落ち (`R1_op_listed`)、どの契約も使わない図の要素も落ちる (`reference_figures.ja.md`)。
- `chain build --lib` が受けるのは、今の package から `lib build` が作る物と 1 byte も違わない共有の部品だけです。古い物や変えた物は `NG (lib.blex): lib=ng the shared library (lib.blex) differs from the one built from this package's source ...` で断られます。
- `seal sign` は、store の中身から全部の検査を流し直し、全部通った時だけ署名し、store の全部の file を覆う: 封の後に file が変わる・足される・消えると、`bled.seal.seal.verify_store` が 36 で断る。`--figures` 無しで作った store は封が出来ない (`not sealed: ... figure missing`)。`seal verify` は判を公開鍵で確かめる。`seal keygen` は、既に在る鍵を上書きしない (`seal.priv already exists`・終了 2)。`seal.priv` は秘密: repository に置かない。
- 図の dir には、4 つの図と、世界の契約 `world.json` (図が service の全体について言う事の、文章の側) が在る。契約と図は、1 つの対として確かめる: `world.json` が無いと、`figures check` と `chain build` は `ERROR the world contract is missing ...` を出し、`chain build` は `whole figures error` で終わる。見本と `bled new` の雛形には入っている。自分の図の時は、`tutorial` の 5 節を見る。
- 口を 1 つ変えた後は、`chain build ... --since store --out store2` で、変わった物だけを検査し直す。変えていない見本では `since store: reused 6, re-checked 0 (the whole-figure check always runs)` と出た。`--timing` は段ごとの時間を出す (この 6 つで 1 口あたり約 7 ms)。(口ごとに、今の契約と流れから出し直した binary との一致も確かめるので、1 口の検査は、前の 1.07〜1.17 倍の時間になる†。)

## 5. 出してはいけない語を、dir から走査する

```
python -m bled scan $N
  scanned 27 file(s), 0 hit(s)
```

`--words <file>` で、自分の語の表 (`words` と `regex` の 2 つの list を持つ JSON) を渡せる。

## 6. 測りの道具

`python -m bled measure --help` に一覧が出る (`init`・`freeze`・`holdout`・`mutants`・`memwatch`・`selftest`)。使い方は `docs/playbook.ja.md` と `docs/for_agents.ja.md`。2026-11-27 に流して、終了コード 0 で終わった物: `python -m bled.measure selftest` (`SUMMARY PASS=10 FAIL=0 FINDING=5`・39 秒。所見 5 つは、玩具の検査の脚本自身に入れた誤りを、ほかの線がまだ見つけている、と出力が言う物)・`init`・`holdout`・`freeze` と `freeze --check`・`memwatch --once`。

## 6b. 流れを Python として読む

```
python -m bled.decompile to-python $N/op_0000000a01.flow.json -o a01.py
python -m bled.decompile to-flow a01.py --like $N/op_0000000a01.flow.json -o a01.flow.json
```

`a01.py` は `def main():` と、3 つの文 `user = flow.ctx()`・`rows = db.rows('list_notes', [user.tenant_id], ['text', 'text'])`・`flow.end(branch='ok', v={'items': rows})` を持ち、`a01.flow.json` は元の流れと同じです。`docs/decompile.ja.md` を見る。

## 7. この頁では流していない物

- `run` (参照の実行系・どの OS でも)・`dev up|down`・`runtime build|start|stop` (機械語の実行系・Windows x64): port を開ける、または、ほかの作業とぶつからない様に外した。見本の記録にある出力と一緒に `examples/notes/README.md` に書いてある。
- `bled guard install|check|attack`: PostgreSQL 16 が要り、DB の port を開ける。`bled demo` (`--no-db` 無し) は使い捨ての PostgreSQL を作る。この頁の為に流したのは `bled demo --no-db` だけ (最初の節)。
- `pip install`: 流していない (`docs/install.ja.md`)。

これらの命令が属する鎖は `docs/guarantee.ja.md`、1 行ごとの状態は `docs/status.ja.md`。
