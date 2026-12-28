# DB の側の守り: 導入の手引き

`python -m bled guard install | check | attack | selfmod` と、5 分で通しを見る `python -m bled demo`。この頁は、道具がしてくれない 2 つ、(1) 入る役と動かす役を分ける構成 (2) 機械語の実行系を接続をまとめる物 (pooler) の後ろに置く形、を書く。

2026-11-28に、PostgreSQL 16.15と18.6の新規クラスタで操作テスト5件が通りました。導入、テナント単位の読み取り、ノート作成と監査記録、削除時の権限判定、残りのサンプル操作を確かめています。

## 現行のデモと実行権限

最初は `python -m bled demo --no-db --clean` で契約から実行までを確認できます。
DB も試すときは `python -m bled demo --pg-bin <bin-directory> --clean` を使います。
見本用の PostgreSQL クラスタが作られます。`guard install` はクラスタの役と権限も
変更するので、共有クラスタや大切なデータのある場所を使わないでください。

| 役 | 担当 |
|---|---|
| `bled_owner` | 守りの表と要求の状態を扱う関数を所有します。 |
| `bled_call` | 入口の `api.call` を所有し、要求の状態を更新する関数を呼び出します。 |
| `bled_exec` | 操作の式とフックを、指定された補助関数とテーブル権限の範囲で動かします。 |

この 3 つの内部役は、接続する役を分ける `--split` とは独立です。既存の導入先をそのまま
更新する手順は未検証です。新しいテスト環境で SQL、権限、`c.ctx` の列の順序を確認し、
[移行の手順](install.ja.md) に従って組み直してから承認してください。

## 守りがする事と、しない事

- **守りは、管理者の側の変更を見付けるが、防ぎはしない。** superuser は何でも変えられる (組み込みの関数の差し替え・権限の付与・設定の書き換え)。守りは、install の時に取った基準と今の状態を比べ、違えば入口を止める (`bled.net_seal()`・`guard check`・要求ごとに読む軽い digest)。`guard check` は、口の役が入口のほかに持っている物を取り上げもする。変更を確かめた管理者が、基準を取り直す (`bled.fp_accept()`)。
- **守りの DB ごとに、口の役を 1 つ。** 1 つの cluster に守りの DB を幾つも置けるが、DB ごとに口の役を分ける (`--port-role`・`--entry-role`)。`guard install` は、ほかの DB に既に繋げる口の役を断る。
- **役を分ける構成は既定でない。** `--split` なしでは、1 つの役が繋いで動き、自分の password を持つ (下を参照)。
- 口の役が実行できるのは入口 `api.call` だけ: ほかの関数も、集約も、window 関数も、演算子も、catalog の表も使えない。

## 口の役に出来る事

口の役に出来る事は、挙げずに数える: `bled.mouth_can()` が、権限を持つ全部の種類の全部の物 (表と列・view・sequence・集約と window 関数を含む全部の関数・型と domain・言語・schema・cluster の全部の DB と tablespace・foreign data wrapper と server・large object・parameter) と、口の役が所属で届く全部の役を、catalog から読む。権限の名前は PostgreSQL 自身の既定の ACL から取る。許すのは、`api.call` の `EXECUTE`・schema `api` と `pg_catalog` の `USAGE` (parser が `integer` などの SQL の型の名前を `pg_catalog.int4` に直し、修飾した名前は `USAGE` を要る。名前を引けるだけ)・この DB の `CONNECT`・(分けた形で) 入る役の、動く役への所属 だけ。なので口の役は、入口のほかに何も実行できない: ほかの関数も、集約も window 関数も (`count(*)`・`row_number()` は断られる)、演算子も、catalog の表も。install の後の `select count(*) from bled.mouth_can()` は 4 (繋ぐ役と動く役が同じ形) で、全部 許す行。ほかの行が在れば `guard check` が言い、封は立たない。確かめた事: catalog から作った GRANT 6,051 個 (全部の物・PostgreSQL の知る全部の権限) を、1 つずつ全部見つけた。install がほかの行を全部閉じ (PUBLIC が持っていた物は、守りの役と、ほかの login の役が持つ `bled_functions` へ移す)、`guard check` と `bled.net_seal()` が残りを数える (0 が要る)。catalog の表と view もこれに入る (口は `pg_class` も統計の view も読めない)。状態の基準は、組み込みの catalog (関数の本文と属性・演算子・cast・型の入出力・集約・照合順序・`pg_catalog` / `information_schema` の view の本文と ACL・server の版) と、server の設定 (`pg_settings` の値と出どころ・`postgresql.auto.conf` を含む設定の file の全部の行、反映の前も) も持つ。PostgreSQL の版を上げたら、基準を取り直す (`bled.fp_accept()`)。

1 つの cluster に守りの DB を幾つか置く時は、DB ごとに口の役を分ける (`--port-role`・`--entry-role`、例 `bled_port_notes`)。ある DB の守りは、ほかの DB の共有の catalog しか見えず、中は見えないので、そこに守りが立っているかを確かめられない。そこへ繋げる口の役は、その DB が PUBLIC に残す物を読める。`guard install` は、ほかの DB に既に繋げる口の役を、理由を言って断る。確かめた事: 見本の notes と tickets を 1 つの cluster の 2 つの DB に入れ、両方とも封が立ち、もう一方を入れた後の `guard check` も両方 0。1 つ目と同じ口の役での 3 つ目の install は断られた。`--split` では数えは 9 行で、全部 許す物 (入る役が、動く役の 4 行を受け継ぎ、所属の 1 行が足される)。守りの役の password は、install の時に基準を取り、`guard check` が比べる (`password_changed`)。封そのものは読めない (superuser だけが読める)。管理者が `pg_catalog` に入れた変更 (組み込みの関数の差し替え・その付与) は、次の封か check で入口を止める。次の `guard check` が付与を取り上げるまでの間は、口がその関数を直に呼べる: 守りは管理者の側の変更を見付けるが、防ぎはしない。

## 接続の状態

入口は、要求ごとに、接続を決まった状態に戻す (`RESET ALL`・`CLOSE ALL`・`UNLISTEN *`・advisory lock を外す)。口が接続に残した設定・cursor・`LISTEN` は、式にも守りにも届かない。prepared statement は戻さない: 入口は、名前・由来・本文の全部が一致した自分の文しか流さない。`default_transaction_read_only` を立てた口は、自分の要求が断られるだけ。費用は、入口の 1 回の呼びに約 13 µs (前の測りの +2〜3%)。

## `check` が見る物

`guard install` は、規則の表 (`bled.x_expr`) と役の門 (`bled.gate_ok`) を、**契約から機械で出して**入れる。`guard check` は、契約から出し直し、DB に入っている物と、式ごと・欄ごと (種類・順 `req` / `rr`・回数 `mx`・行数 `max_rows`・結び `binds`・監査の種類・冪等 `idem`・役 `roles`) に比べ、違えば「どの式の、どの欄か」を 1 行ずつ出す。製品の式の SQL の中の役の名前も、契約の役の門と合う事を見る。式の SQL の本文は製品の物 (入口の 1 行の形に包んである) なので、式が何をするかの違いは、`check` には見えない。契約の欄を 1 つずつ変える機械の試験 (`python -m bled.guard drift-test`) で、見本 (notes) の 93 通りの変更のうち、気づかれない物を数える (最新の直しの前は 24・後は 0・流し直した)。DB に入る式の本文も、今は契約から機械で出し、式の本文を変えた DB 62 個を、検査が全部見つけた。

## 役を分ける構成 (`--split`)

`--split` なしでは、1 つの役 (`bled_port`) が、入りも動きもする。PostgreSQL は、役が自分の password と設定を変える事を止められないので、変えた password は、直に入る道として残る。

`--split` では、次の 2 つの役を作る。

| 役 | LOGIN | 権限 | 用途 |
|---|---|---|---|
| `bled_in` (入る役) | 在る | 無し。`bled_port` の構成員 | pooler が繋ぐ役 |
| `bled_port` (口の役) | 無し | 入口の `EXECUTE` だけ | `SET ROLE bled_port` で入る |

`bled.cfg` の `mouth_in` = `bled_in`・`mouth_run` = `bled_port`。どちらかの役に、許した設定以外が付いている間、入口は要求を断る。

入る役は、password で入れてはいけない (変えた password が、残る道になる)。`pg_hba.conf` で、その道を閉じ、pooler は、クライアント証明書で入る。雛形 (広い行より**前**に置く):

```
# 入る役: pooler の住所から、証明書だけ
hostssl all bled_in 127.0.0.1/32 cert
host    all bled_in 0.0.0.0/0    reject
host    all bled_in ::/0         reject
# ほかの役は今までどおり (scram-sha-256)
```

pooler は、`bled_in` で server 側の接続を開く時に `SET ROLE bled_port` を流し、次の客に渡す前に、session の設定を戻す (`RESET ALL`・`DEALLOCATE ALL`・`SELECT pg_advisory_unlock_all()`)。参照の実行系と `bled demo` は、`bled_port` で直に SCRAM-SHA-256 で入るので、この pooler の場合ではない。

使い捨ての cluster (PostgreSQL 16・127.0.0.1) で確かめた: `python -m bled.guard selfmod --split` が、口が自分を書き換える 40 文 (password・役の設定・DB ごとの設定・属性) を流し、次の要求に残る物は **0 / 40**。`--split` なしの同じ文では **1 / 20** が残る (password。それで直に入ると、入口が動く)。この確かめで password の道を閉じたのは、入る役への `reject` の 1 行。証明書の所は、導入する人が設定する。

名前: `--owner-role`・`--exec-role`・`--port-role`・`--entry-role`・`--guard-schema`・`--api-schema` で、既定の名前を全部替えられる (`install`・`check`・`attack` に同じ引数を渡す)。

## 機械語の実行系を pooler の後ろに置く

機械語の実行系は、startup (役・DB の名前) を送って、そのまま問い合わせる。password の認証はしない。認証する pooler の後ろに置く: 実行系は pooler の port に、入る役 (`--split` なしでは口の役) で繋ぎ、pooler が、PostgreSQL に証明書か SCRAM で入り、上の戻しをする。DB の名前と pooler の port は、実行系を組む時 (`runtime build`) に決まる。実行系と pooler は、127.0.0.1 か私的な網に置く (守りは、口の役に、それらの道でしか届かない事を前提にする)。この形は `bled demo` では流さない (demo の参照の実行系は、自分で SCRAM-SHA-256 で PostgreSQL に入る)。

## 作った側でない目で、守りを破ろうとした

守りを作っていない読み手が、守りを破ろうとしました。破れは 1 つ (2 回再現): 口の役が、制約の検査の時を自分で前倒しにする文を挟むと、宣言された監査の無い書き込みが確定しました。閉じた (流し直した): 要求の行に「式が走っている間」の印を持ち、確定の時の検査が、その間に走ったら断ります。その後: 攻め 197 種で通った物 0・網を外すと 52・誤りを入れた版 15 / 15・契約の 1 欄ずつの書き換え 93 通りで気づかれない数 24 → 0・式の本文を変えた DB 62 個を全部見つける・試験 10 本。その読みで 1 回ずつ見えた所見 (large object が次の接続に残る・WAL への書き込みの関数・session 単位の lock が残る・通知の関数・ほかの組を含む行数の統計) は閉じた: 口の役は、それらの関数も view も実行できない。鎖の側と合わせた全部は `docs/guarantee.ja.md`。

## 開いている所

- 封は、守りの役の password を読めない (superuser だけが読める)。`guard check` が、install の時の基準と比べる (`password_changed`)。
- 管理者の変更は、次の封・check・要求の時に見付かる。それまでの間、口は与えられた物 (例えば組み込みの関数への付与) を使える。`guard check` が、その付与を取り上げる。
- 権限を持つ catalog の列 (`pg_catalog` の `aclitem[]` の型の列) は、全部、守りが読む物でなければならない。`guard check` が、ほかの列を言う (`acl_catalogs_unknown`)。PostgreSQL の版が権限の種類を足せば、気づく。
- 守りの code に、まだ手で書いてある物: 状態の指紋の部品の種類の一覧・installer の中の守りの役の名前。(`check` は、規則の表の列の全部を、catalog から読んで比べる。)
- まだ狙っていない所: 2 本以上の接続の競り合い・2 相の確定の前に挟む形。
