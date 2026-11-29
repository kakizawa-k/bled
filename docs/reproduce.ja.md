# 数字の出し直し

README と論文の数字のうち、この repository で出し直せる物には、`repro/` に脚本が 1 本ずつ在ります。この頁の「論文」は、準備中の技術報告で、まだ公開していません。
どの脚本も、Python の標準の library と `bled` だけを使い、待ち受けの port を開かず、network を使いません。

共通の使い方:

- `--tree DIR` — `bled` を読む repository の根 (既定: 脚本の在る repository)。
  **出力の 1 行目は、必ず、読んだ package の場所** (`bled package: ...`) です。確かめてください。
- `--seed N`・`--quick` (数秒で終わる抜き取り)。既定は全部。
- 最後の行は機械が読める形: `RESULT name=... tried=... admitted=... expected=... ok=true|false sec=...`
  (`duplicate_and_prefix.py` は 2 行・`wasm_entry_ops.py` は 3 行)。全部が期待どおりの時だけ、終了 code が 0。
- 鎖が断った理由の行 (`NG ...`) は出しません。見たい時は `--verbose`。

全部を流す: `python repro/all.py` (または `python repro/all.py --quick`)。最後に表と `RESULT name=all ... ok=true|false` を出し、1 本でも ok でなければ終了 code 1。

要る物: Python 3.12 (3.12.10 で測った)。どの OS でも流れます。ただし、`wasm_entry_ops.py` の機械語は x86-64 だけ (Windows x64 で測った。ほかでは参照の VM で流す)、置き場の書き換えのうち `\\?\` の名前・別の data の流れ・junction は Windows だけ。
秒は、Windows 11 x64 の 1 台で、ほかの仕事が同時に走っている時の物です。空いた機械では短く成ります。
今の木での実測: `all.py` の全部 **669 秒**・`all.py --quick` **136 秒** (7 本)。

## Python表現の対応範囲

`python -X utf8 -B repro/decompile_forms.py --check-docs` は固定した64ケースを流し、各判定を日英の対応表と照合します。[形式別の結果](decompile_forms.ja.md)を参照してください。この試験は毎回同じ入力を使い、`repro/all.py` とは別に実行します。

## この repository で出し直せる主張

| 主張 | 命令 | 出る筈の数字 | 短い版 | 全部 |
|---|---|---|---|---|
| 見本の契約と流れの葉を 1 つずつ書き換えて、元の binary と一緒に入れると、全部断られる。出し直しの段を外すと、通る物が出る。 | `python repro/mutation_closure.py` | `admitted=0`・`no_reemit>0`。論文: 35,007 / 0 / 2,371 (23 操作)。今の木は 35,350 / 0 / 2,357 (件数は見本の契約に従う。論文の後に見本が変わった)。 | 5 秒 | 151〜301 秒 |
| 測り (主張ではない): 同じ書き換えを、書き換えた物から binary を出し直して、鎖と全体の図の検査に通す。今も通る物を、path の形ごとに数える。 | `python repro/consistent_rewrites.py` | 2026-11-29 の直しの後: 35,429 件・通った 2,499 件 (形ごとの読みは status)。 |
| 機械が作る操作の複製 (同じ / 別の id・同じ / 別の経路・書き方だけ違う経路・図に無い操作) で、封まで通った 0・束に原本以外 0。 | `python repro/duplicate_and_prefix.py` (`name=duplicate`) | `tried=300 admitted=0` | 8 秒 (100) | 27〜34 秒 |
| 前置が同じ経路の契約 (後ろに語や引数・語を引数に・引数を語に) を、口の id が小さく / 大きく成る id で足しても、元の経路の要求は元の口以外に届かない。 | `python repro/duplicate_and_prefix.py` (`name=prefix`・種類ごとに 5) | `tried=255 admitted=0 refused=95 both_ok=160` | 16 秒 (51) | 44〜75 秒 |
| 役は式を呼ぶ所で強制される: 流れ 237・binary 236・券 4 種 = 944 回で、式の `roles` に無い券でその式が呼ばれた 0 (鎖が断った流れも動かす)。 | `python repro/role_enforcement.py` | `tried=944 admitted=0 flows=237 emitted=236`。**鎖を通った / 断った の内訳は種で変わる** (種 1 で 76/160・ほかの種で 73/163・66/170)。線は、役を越えた数 0。 | 12 秒 | 30〜39 秒 |
| 登録された関門の全部に、その関門だけが止める誤りが在り、1 つずつ見えなくすると自己検査が赤。 | `python repro/gate_knockout.py` | `admitted=0`。論文: 21 / 21。今の木は 21 個 (21 / 21)。 | — | 35〜37 秒 |
| 封の後の置き場の書き換え (file の追加・変更・削除・末尾が点や空白・別の data の流れ・空の dir・hard link・junction) で、確かめを通った 0。 | `python repro/store_tamper.py` | `tried=21 admitted=0 cannot_create=2` (Windows・symbolic link の権限なし。ほかの OS は件数が減る) | — | 5 秒 |
| 読み戻し: 見本 20 の往復が同じ・契約から作る入力で Python の見え方と binary の食い違い 0・受けた編集は自分の binary と同じ・悪い編集は断る・`ast.unparse` を通しても同じ・機械が作る text の編集で違反 0 (key が動く・名前が潰れる)。 | `python repro/decompile_roundtrip.py` | `admitted=0`。`--quick` (種 1) が論文の 897 入力・92 編集。全部: 入力 2,685・編集 276 (悪い 150/150 を断る)・整形 92/92・text の編集 2,400 件中 数えた 2,365 (飛ばした 35)・違反 0。 | 34 秒 | 75〜87 秒 |
| 汎用の入口 (外の道具なし): 壊した module 1 万個で、決まった `Reject` 以外の例外 0。書き換えた単位 1,500 個で、決まった拒否か決まった止まり以外 0。 | `python repro/wasm_entry_ops.py` | `wasm_broken_modules tried=10000 admitted=0`・`wasm_rewritten_units tried=1500 admitted=0` (ここでは 読みか検証が拒む 1,148・決まった終わり 229・実行の前に拒む 123)。論文の内訳 (1,294 / 140 / 66) は、この repo に無い C の library の単位を使った数。線は 0。 | 2 秒 | 12 秒 |
| 汎用の入口: 命令 188 種 × 端の値 294,908 組で、参照の実行系と、機械語の 3 つの形 (全部の template・まとめた形と register の形を切った物・stack の釣り合いの検査つき) が、全部の組で、結果の byte か止まりの種類が同じ。番地の守りを 1 page 緩めた対照は「違う」と報告される。 | `python repro/wasm_entry_ops.py` (iii・x86-64) | `wasm_instruction_sets tried=294908 admitted=0 forms=3 external=none control=detected` (対照は 613 組で違う)。`--only iii --wasmtime PATH` を付けると、同じ module をその実行系でも流し、4 つの形の全部をそれと比べる: `external=wasmtime`・違い 0・数でない値の中身の違い 0 (wasmtime 51.0.0 で測った)。 | 16 秒 | 16 秒 (外の実行系つきは 84 秒) |

**命令ごとの比べ (`repro/wasm_entry_ops.py` の部 iii)。** 試験の module は、脚本が自分で作る (受け入れる命令 188 種ごとの関数と、端の値の表を順に渡す駆動役。全部で 294,908 組)。全部の組を、package の参照の実行系と、機械語の 3 つの形で流し、結果の byte か、止まりの種類が同じである事を求める。番地の守りを 1 page 緩めた対照は、「違う」と報告されなければならない。外の実行系なしで示すのは、この package の 4 つの形が互いに一致する事と、比べが緩めた守りを見付ける事。**示さない**のは、その共通の動きが WebAssembly の仕様どおりである事 (参照の実行系と template が同じ読み違いをしていれば通る)。それを足すには `--wasmtime PATH` を付ける。部 iii は x86-64 の機械 (か `--wasmtime`) が要る。ほかでは、比べる相手が無いので `ok=false` を出し、`all.py` は終了 code 1 に成る。

## まだ、ここでは出し直せない物

| 主張 | 足りない物 |
|---|---|
| 汎用の入口: 戻しを 1 か所抜いた版 623 / 623 を落とす。 | 戻しを 1 か所ずつ抜く脚本が、まだこの repo に無い。 |

## この repository では出し直せない物

- **受け継いだ言語の本体** (式 45・library の 163 行・非同期の脚本 50): 元の解釈系の source・外の library の source (zlib・OpenSSL・libffi・numpy ほか)・wasm 向けの C の compiler・wasm の実行系が要る。どれも、この repo に無い。
- **速さ**: 機械に依る。状態の置き場が 1 page ずれるだけで ±17% 動き、その直しが公開の木に、まだ入っていない。
- **DB の側の守り** (`python -m bled guard attack`): 自分で管理する PostgreSQL が要る。使い捨ての PostgreSQL を起こし、守りの設定を向け、`python -m bled guard attack` を流す。出る筈の結果: 通った攻め 0。この repo は DB を起こさない。
- **敵対の読みの回と、根の分け**: 人と agent の読みの数で、脚本の数ではない。

## 論文の表 1 の行ごと

| 表 1 の行 | 出し直す脚本 | ここで出せない理由 |
|---|---|---|
| E1 re-emission equality (35,007; 0; 2,371) | `mutation_closure.py` | — (件数は見本に従う。上を見る) |
| E1 shared part (21 部品; 521 byte; 0; 0) | — | 公開の脚本がまだ無い |
| E2 adversarial rounds (3 回・33) | — | 読みの過程で、脚本でない |
| E3 roots (33 → 8) | — | E2 の分けで、脚本でない |
| E4 checks by kind (104) | — | code を読んだ数で、脚本でない |
| Roles closure (944 回・236・0) | `role_enforcement.py` | — |
| Route closure (300; 255; 0; 0) | `duplicate_and_prefix.py` | 「仕組みを外した」欄 (138; 134) は、直す前の木が要る |
| Gate table (21) | `gate_knockout.py` | — (今の木は 21) |
| E5 guard (攻め 243 種) | — | PostgreSQL が要る |
| Round 4 on the guard | — | 読みの過程 |
| E6 unit files (1,500・0) | `wasm_entry_ops.py` (ii) | 「直す前 69」は前の入口が要る |
| E5 guard faults (15; 93; 62) | — | PostgreSQL が要る |
| E5 role self-rewrite (98 文) | — | PostgreSQL が要る |
| E6 instructions (188 種・294,908 組) | `wasm_entry_ops.py` (iii) | 外の実行系との一致は `--wasmtime` が要る・「623 / 623」は公開の脚本がまだ無い |
| E6 CPython (式 45) | — | 受け継いだ本体の build が要る |
| E6 with libraries (163 行) | — | 受け継いだ本体と library の source が要る |
| E6 asynchronous (50) | — | 受け継いだ本体の build が要る |
| E7 decompiler (20/20; 897; 0) | `decompile_roundtrip.py --quick` | 「誤りの規則 12 個のうち 11 個を見つける」は、公開の脚本がまだ無い |

表 1 に無いが出し直せる物: 封の後の置き場の書き換え (`store_tamper.py`)・壊した module 1 万個 (`wasm_entry_ops.py` の i)。
