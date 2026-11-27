# 手引き: project に操作を 1 つ足す

新しい project を作り、2 つ目の操作を足して、2 つとも、全部の検査・判を押した束まで (Windows では、動く server まで) 通します。所要は 15 分ほど。

状態: 初期。下の命令は全部、2026-11-27 に (Windows 11・Python 3.12)、作業用の空の dir から、`PYTHONPATH` を `bled/` のある dir に向けて、書いたとおりに流しました (`docs/install.md`)。出力の行は、実際に出た物 (path は `...` で縮め、時間は省いた)。server の段 (9) は port 8721 と 8724 を開けて 1 回流しました。10 の「ほかの OS」は流していません。

`python` は Python 3.12 の事です。出力の文は既定で英語です (`BLED_LANG=ja` で日本語)。

## 1. 機械を確かめる

```
python -m bled doctor
```

1 項目 1 行: Python・OS・署名の library・2 つの実行系・PostgreSQL の client・port 8720 と 8723。`MISSING` = 必須の物が無い (終了コード 1)。`WARN` = 任意の部品が使えない (例: Windows x64 以外の機械語の実行系)。8 までは、それでも流れます。

## 2. project を始める

```
python -m bled new shop
  wrote a starting project to shop (8 files): follow shop\README.md
```

`shop` に、操作 `GET /items` の契約 (`op_0000000001.contract.json`)・流れ (`op_0000000001.flow.json`)・全体の図 4 枚 (`figures/`)・`dev.db.json` (偽の DB が式ごとに返す物)・README が入ります。鍵は作りません。空でない dir には書きません (終了コード 2)。

契約は、操作が出来る事を言います: 誰が呼べるか (login の門)・どの表を読むか (`app.items`)・SQL の文そのもの (口は SQL を書かず、式を番号で呼ぶ)・何を返すか。流れは、その順番を言います。どちらも JSON です。一度読んでください。

## 3. 2 つ目の操作を書く

2 つ目は `GET /items/recent` (新しい 5 件)。1 つ目と違うのは 5 か所: id・path・式の key と文・流れが呼ぶ式。次を `add_op.py` に保存して流します (標準の library だけ)。

```
import json
import sys
from pathlib import Path

d = Path(sys.argv[1])
old, new = "op_0000000001", "op_0000000002"

c = json.loads((d / (old + ".contract.json")).read_text(encoding="utf-8"))
c["id"], c["title"] = new, "GET /items/recent"
c["trigger"]["path"] = "/items/recent"
c["origin"]["ledger_id"] = "op:GET /items/recent"
e = c["exprs"][0]
e["key"], e["max_rows"] = "recent_items", 5
e["sql"] = ["select n.id::text as id, n.title from app.items n where n.tenant_id = bled.tenant() order by n.id desc limit 5"]
for b in c["branches"]:
    b["must"] = ["recent_items" if x == "list_items" else x for x in b["must"]]
(d / (new + ".contract.json")).write_text(json.dumps(c, indent=1) + "\n", encoding="utf-8")

f = json.loads((d / (old + ".flow.json")).read_text(encoding="utf-8"))
f["contract"] = new
f["main"]["steps"][1]["v"][1] = "recent_items"
(d / (new + ".flow.json")).write_text(json.dumps(f, indent=1) + "\n", encoding="utf-8")

db = json.loads((d / "dev.db.json").read_text(encoding="utf-8"))
db["recent_items"] = {"status": 0, "cols": ["", "[{\"id\":\"2\",\"title\":\"second\"}]"]}
(d / "dev.db.json").write_text(json.dumps(db, indent=1) + "\n", encoding="utf-8")
print("wrote %s.contract.json and %s.flow.json; added recent_items to dev.db.json" % (new, new))
```

```
python add_op.py shop
  wrote op_0000000002.contract.json and op_0000000002.flow.json; added recent_items to dev.db.json
```

(エディターでも出来ます: 2 つの file を写して、5 か所を手で変える。)

## 4. 契約と流れを検査する

```
python -m bled contract check shop/op_0000000002.contract.json
  contract shop/op_0000000002.contract.json: ok
python -m bled flow check shop/op_0000000002.contract.json shop/op_0000000002.flow.json
  flow shop/op_0000000002.flow.json: ok
```

断られ方を見ます。流れの式の名前に誤字を入れた写しを作って検査します。

```
sed 's/"recent_items"/"recent_item"/' shop/op_0000000002.flow.json > bad.flow.json
python -m bled flow check shop/op_0000000002.contract.json bad.flow.json
  NG F20 main[1]: the flow calls expression recent_item, which is not in the contract  [fix: call only expressions listed in the contract, with the right kind]
  NG F34 main[2]: branch ok: this path does not always call expression recent_items, which the branch must call  [fix: list the expression in `must` or `may` of the branch]
  NG F34 main[2]: branch ok: the path calls expression recent_item, which is in neither must nor may of the branch  [fix: list the expression in `must` or `may` of the branch]
  NG F26 /exprs/recent_items: the flow never calls contract expression recent_items  [fix: call the contract's expression in the flow, or remove it from the contract]
  flow bad.flow.json: 4 problem(s)
```

各行が、何が (文)・どこで (`main[1]` = 流れの main の 1 番目の段・`/exprs/recent_items` = 契約の中の path)・どう直すか (`fix`) を言います。終了コードは 1。`bad.flow.json` は消してください。

## 5. 全体の図を揃える

組織図は、操作を塊ごとに並べます。`shop/figures/org.json` の `elements` に、`GET /items` の隣へ足します。

```
{"type": "op", "id": "GET /items/recent", "keys": {"method": "GET", "path": "/items/recent"},
 "fields": {"block": {"src": "declared", "v": "items", "rule": "starter"}}}
```

```
python -m bled figures check --figures shop/figures shop/op_0000000001.contract.json shop/op_0000000002.contract.json
  OK op_0000000001
  OK op_0000000002
```

操作が組織図に無いと、検査は落ちます: 契約を全部渡すと、`figures check` は `[fix: ...]` つきの `NG ... R1_op_listed ...` を出して終了 1 になり、`chain build` も束を断ります。上のとおり、組織図に足してください。

図の dir には、世界の契約 `figures/world.json` も在ります: 図が service の全体について言う事 (塊・表・外の相手・上限) の、文章の側です。`bled new` が書きます。契約 (操作ごとの契約と世界の契約) と図は、1 つの対として確かめるので、操作が組織図に無い時は、`NG org:op GET /items/recent D1_pair ...` の行も出ます。service が既に持っている表を使う操作を足すだけなら、世界の契約は変わりません。

`world.json` の無い図の dir は、止まります: `figures check` は `ERROR the world contract is missing: put world.json next to the four figures ...` を出して終了 code 2、`chain build` は同じ行と `whole figures error` を出して終了 code 1 です。4 つの図だけを別の所に写した時は、図から世界の契約を作ります。その命令はまだ在りません。次の 1 行で作れます:

```
python -c "from bled.figures import pair, whole; figs, err = whole.load_figures('shop/figures'); open('shop/figures/world.json', 'wb').write(pair.world_bytes(pair.world_from_figures(figs)))"
```

何を比べるか・食い違いがどう出るかは、`reference_figures` の「契約と図は 2 個 1」の節に在ります。

## 6. 口を作り、契約と流れに当てる

```
python -m bled emit shop/op_0000000001.contract.json shop/op_0000000001.flow.json --out w
  wrote a 723-byte mouth to w
python -m bled emit shop/op_0000000002.contract.json shop/op_0000000002.flow.json --out w
  wrote a 731-byte mouth to w
python -m bled conform shop/op_0000000002.contract.json shop/op_0000000002.flow.json w/op_0000000002.mouth.blex --names w/lib.names.json --exprno w/op_0000000002.exprno.json
  OK op_0000000002.mouth.blex  paths: mouth 1, contract+flow 1, procedures 1, ...
```

`op_0000000001` にも同じく `conform` を流します。`conform` は binary の全部の道を、契約と流れの全部の道と突き合わせます。片側にだけ在る道は落ちます。

## 7. 2 つを 1 つの束に載せ、判を押し、確かめる

```
cp shop/*.contract.json shop/*.flow.json w/
python -m bled lib build --out lib.blex
  built the shared library: 36843 bytes, 138 procedures -> lib.blex (+ .names.json)
python -m bled chain build w --out store --figures shop/figures --lib lib.blex
  admitted 2, rejected 0, whole figures ok
python -m bled seal keygen --out keys
  wrote seal.priv (secret, keep it out of the repository) and seal.pub to keys
python -m bled seal sign store --key keys/seal.priv
  OK sealed
python -m bled seal verify store --pub keys/seal.pub
  ok (0)
```

`seal sign` は、store の中身から検査の全部を流し直し、全部通った時だけ判を押します。Windows で `cp` が無ければ `copy`。

## 8. 新しい操作を 1 回流す (どの OS でも)

```
echo '{"method":"GET","path":"/items/recent"}' > in.json
echo '{"recent_items":{"status":0,"cols":["","[{\"id\":\"2\",\"title\":\"second\"}]"]}}' > db.json
python -m bled run w/op_0000000002.mouth.blex --input in.json --db db.json
  status: 200
  {"items":[{"id":"2","title":"second"}]}
```

`run` は参照の実行系で、DB は起こしません。`--db` が式の返りを言います。その口の契約に無い key は断られるので、この file には `recent_items` だけを書きます。

## 9. 2 つの操作を手元で動かす (Windows x64)

```
python -m bled dev up shop --out dev --port 8721 --db-port 8724
  up: runtime pid=... on http://127.0.0.1:8721 , fake database pid=... on 127.0.0.1:8724 , 2 operation(s)
```

header `X-Bled-Ticket` に何か値を付けます。3 つの要求の出力 (Python の `urllib`、または `curl -H "X-Bled-Ticket: t" http://127.0.0.1:8721/items`):

```
/items         200 {"items":[{"id":"1","title":"first"},{"id":"2","title":"second"}]}
/items/recent  200 {"items":[{"id":"2","title":"second"}]}
/nowhere       404 {"error":{"code":"E_HTTP","message":"Not Found", ...}}
```

答えは `dev.db.json` から来ます。後ろに DB は無く、file のとおりに返す偽の物だけです。止めます。

```
python -m bled dev down --out dev
  down: dev: stopped (parent pid=..., worker pid=...); devdb pid=...
```

`dev up` が使う port は 8720〜8724 だけ。既定は 8720 と 8723 で、この頁は自己検査の隣で流せる様に 8721 と 8724 にしました。

## 10. ほかの OS

`doctor`・`new`・検査・`emit`・`conform`・`chain`・`seal`・`run` は、ただの Python です。`dev up` と `runtime` は Windows x64 が要り、ほかの OS では、そう言って終了コード 2 で終わります。

## やっていない事

SQL の DB は使っていません。DB に契約を守らせる道具は `bled guard` です (`docs/guarantee.md`)。判を押した束を確かめるのは、この手引きでなく、実行系が起動する時です。
