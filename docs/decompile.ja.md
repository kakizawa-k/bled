# 逆コンパイル: 流れ -> 読める Python -> 流れ

操作の正本は、流れの file です。`bled.decompile` は、それを読んで直す、もう 1 つの道です。
流れを普通の Python に書き出し、人がその Python を編集し、編集を流れに戻します。
戻した流れは、ほかの流れと同じ鎖 (出し手・検査・封) を通ります。
この道具は、鎖が通していない binary を動かす事は出来ません。

## 命令

```
python -m bled.decompile to-python examples/notes/op_0000000a03.flow.json -o a03.py
python -m bled.decompile to-flow a03.py --like examples/notes/op_0000000a03.flow.json -o a03.flow.json
python -m bled.decompile run a03.py --contract examples/notes/op_0000000a03.contract.json --db returns.json
```

- 終了コード 2 は、読めない入力 (file・誤り・直し方・最小の例を 1 行で言う)。1 は、text や流れの断り。
- `to-python <流れの file> [-o x.py]`: Python に書き出す。段 1 つ = 文 1 つ。書いた text を、`to-flow` と同じ
  読み方で読み戻して、元の流れと比べる。違えば、何も出さず、どの段が違うかを言って断る。
- `to-flow <x.py> --like <元の流れの file> [-o 流れの file]`: 編集した Python を、流れに読み戻す。
  `--like` は、Python の文に載らない物 (流れの file の頭の欄) を渡す。
  流れに相手の無い文は、行の番号と理由つきで断る (終了コード 1)。推測では埋めない。
  読んだ流れを、もう 1 度 Python に書いて読み直し、同じにならなければ、何も出さずに断る。
- `run <x.py> --contract <契約> [--db <偽の返り>] [--req <要求>]`: Python の view を動かし、
  状態・本文・式の呼びの列を出す。要求と偽の返りの形は、`bled/runref.py` の先頭に書いてある。
  DB は起こさない。**`run` は、Python の text を実行せず、流れを自前で解釈もしない。** `ast` でデータとして読み、
  受ける形だけを流れに戻し (`to-flow` と同じ道)、その流れを出し手 (`bled.emit`) で binary にして、参照の実行系
  (`bled.refvm`) で流す。封じる物と同じ道。流れの意味は、出し手と共有の部品の 1 か所にだけ在り、`run` に写しは無い
  (上限・入力の検査・method の表・返りの行の検査を持たない)。出し手がまだ書けない形は、行つきで断り (終了コード 1)、
  別の手では動かさない: `line 3: this form cannot be made into a binary yet, so it is not run ...`。view の形でない text
  (`import`・`lambda`・内包表記・`().__class__`・`open` の呼び) は、読む所で行つきで断る。package に `exec`・`eval`・
  `compile` は無く、試験が source を走査して確かめる。binary が答え無しで止まる時 (例: 80 KiB の heap を使い切る)
  は、状態 0・空の本文・`stop` を出す。

## 偽の DB の file (`--db`)

`run` は DB を起こさない。契約の式が何を返すかは、JSON の file で渡す。**この契約の**式の key (契約の `exprs[].key`) ごとに 1 つ:

```
echo '{"list_notes": {"status": 0, "cols": ["", "[{\"id\":\"1\",\"title\":\"hello\"}]"]}}' > db.json
python -m bled.decompile run a01.py --contract examples/notes/op_0000000a01.contract.json --db db.json --req req.json
```

| 式 | `status` | `cols` |
|---|---|---|
| 読み (`db.rows`) | 0 | `["", "<行の JSON の配列>"]`。どの行も、契約がその式に宣言した列と過不足なく同じ (違うと binary は 500) |
| 書き (`db.write`) | 0 | `["", "<変えた行の数>"]` (例 `["", "1"]`) |
| 門の問い (`flow.authz`) | 0 | `["", "true", ...]`: その段が名指す門ごとに `true` か `false` |
| 監査・outbox・queue | 0 | `["", "1"]` |
| 失敗を見たい式 | 0 以外 | binary は 500 で答える |

`cols[0]` は門の印 (空 = 通す)。file に無い式は、読みなら 0 行・書きなら 0 行を返す。`ctx` の項が無ければ、ログイン済みの
admin。`examples/notes/dev.db.json` は別物で、見本の全操作の項を一度に持つ。1 つの操作に渡すと、`run` は断る
(`the fake returns name 'insert_note', ... which this contract does not have`): 流す契約の項だけを残す。
file が無い・空・JSON でない・この形でない時は、file・誤り・最小の例を 1 行で言って断る (終了コード 2)。契約・要求の file・
Python の file も同じ。どの入力も traceback を出さない。

## Python の形

```python
def main():
    flow.authz(expr='authz_facts', gates=['g2'])
    flow.gate(gate='g2')
    user = flow.ctx()
    note_id = flow.input('path.id')
    flow.check(branches=['input_path'])
    r = db.write('delete_note', [user.tenant_id, note_id])
    if (r.rowcount == 0):
        flow.fail(branch='not_found', msg=['text'], det=None)
    db.audit('audit_note_delete', ['success', 'note', note_id, {'rowcount': r.rowcount}])
    flow.end(branch='ok', v=r)
```

| Python | 流れ |
|---|---|
| `名前 = 式` | `set` |
| `x[鍵] = 式` | `setitem` |
| `if ...: / else:` | `if` |
| `for 名前 in 式:` | `for` |
| `try: / except (型,) as 名前:` | `try` |
| `名前 = flow.input('query.title')` | `in` |
| `名前 = flow.body(['title'])` | `body` |
| `flow.authz(...)`・`flow.gate(...)`・`flow.check(...)`・`flow.fail(...)`・`flow.end(...)` | 同じ名前の段 |
| `db.rows(key, [引数], [型])`・`db.write`・`db.audit`・`db.outbox`・`db.enqueue` | 同じ名前の、式の呼び |
| `flow.ctx()` | ログインしている人の ctx |
| `a.b`・`a[b]`・`[..]`・`{..}`・比べ・`and` / `or` / `not`・`len(x)` | 対応する式 |

[64ケースの対応表](decompile_forms.ja.md)に、読み戻し・生成・実行を確認した書き方を掲載しています。`to-flow` は `while`・`lambda`・`import`・未定義の `db.` 呼び出し・関数の外の文を拒否します。

## Python に書けない key

段には、Python の形を持たない key (道具が足した `marker` など) が付く事がある。その key は、属する 1 つの文を
包む形で、code の中に運ぶ。

```python
    with flow.keys({'marker': 'reviewed'}):
        note_id = flow.input('path.id')
```

包みは文の一部です。文を消せば key も消え、文を動かせば key も動き、文を足せば key は無い。key が貼り付く
「位置」は無く、注記 (comment) は何も運ばない。だから `ast.unparse`・整形・comment を落とす道具を通しても
key は残る。`main` と手続きの key は、その def の最初の文 `flow.keys({...})` で運ぶ。
行つきで断る物: `flow.keys` で 1 つの文を包まない `with`・def の最初以外の `flow.keys`・key を運べない文
(`flow.end(...)` は key を引数に書く) を包む形・文がすでに言っている key・古い形の `# flow-keys:` の comment
(最初の版の形。comment は跡を残さず消えうるので、もう読まない)。JSON が持てない値 (NaN・無限大) の key は、
`to-python` が断る。

## 名前

Python は、識別子を NFKC で読む。全角の `a` は、名前 `a` と同じになる。NFKC で変わる流れの名前は、識別子
としては書かない (段は `flow.raw_step(...)` で、綴りのまま運ぶ)。`to-flow` は、NFKC で変わる名前を、行つきで
断る (`line 3: the name ... is changed by NFKC to ...`)。NFKC が変えない見た目の似た字 (例: キリル文字の
`a`) は、Python と同じく別の名前として別のまま残る。

## 往復は毎回確かめる

- `to-python` は、書いた text を `to-flow` の code で読み戻し、元の流れと比べる (`1`・`1.0`・`true` は別)。
  違えば、何も書かず、違う所を言って断る (`flow/main/steps/6/cond/1: '==' became '!='`)。
- `to-flow` は、得た流れを Python に書き直して読み直す。同じ流れにならなければ、何も書かずに断る。

## 編集の後

1. `to-flow` が、編集した流れを出す。
2. `bled flow check`・`bled emit`・`bled chain build` は、ほかの流れと同じに扱う。契約が許さない編集
   (宣言していない式・違う拒否の code・置いただけで読まない値) は、そこで拒まれる。
3. 編集した流れと、古い binary の組は、鎖が通さない (binary は、流れから出し手が出す物と、1 byte も
   違ってはならない)。

## 確かめている事 (tests/test_decompile.py)

- 公開の見本の全部の操作で、流れ -> Python -> 流れ が、元と同じ。
- Python の view を `bled.decompile.runtime` (= 出し手と参照の実行系) で動かした結果 (状態・本文・式の呼びの列) が、
  契約から作った入力で、封じた binary と同じ。binary の無い形は、行つきで断る。
- 戻した編集は、鎖を通り、編集した Python と同じに動く。契約に合わない編集は拒まれる。
  編集した流れと元の binary の組は拒まれる。
- 規則を 1 つずつ誤らせた版は、上の確かめが落とす (`to-python` が、違う所を言って断る)。
- package の source を走査し、`exec`・`eval`・`compile`・`__import__`・process・loader が無い事。`run` は、
  抜け出そうとする text (`().__class__`・`import`・`open`) を断り、何も動かさない。
- 段の key は、文と一緒に動き (消す・足す・動かす)、`ast.unparse` を通しても残る。NFKC で変わる名前は、別の
  名前と 1 つにならない。
- 役の条件・`notin`・契約の `numbers`・`min`・`max`・`enum` の付いた本文の欄を持つ流れが、往復で同じで、
  binary と同じに動く。
- 例外の型をタプルで書いた `try` は読み戻せますが、出し手がそのステップを拒否します。DBが返す行の列が契約と合わないときはHTTP 500になります。

## まだ実装していない所

- 公開した64ケースでは、64件を読み戻し、53件を参照VMで実行できました。公開コマンド `bled emit` でも、手続き内の値なし `return` を含む同じ53件を書き出せました。[形式別の対応表](decompile_forms.ja.md)に、2つの生成経路と各ケースの拒否理由を掲載しています。
- 断りは、その形を持つ一番外の文の行を言う (method の呼びを持つ `for` は、`for` の行)。直す線: 出し手の誤りが step の
  位置を持つ。
- 流れの file の頭の欄 (`main` と `procs` の外) は、Python の text でなく `--like` から来る。流れの file が正本
  のままなら、足りている。
- `flow.keys` で運ぶ key は、step の中の並びを保たない (Python に写る key の後ろに付く)。並びだけが違う 2 つの流れは、
  ここでの確かめでは同じ流れ。
