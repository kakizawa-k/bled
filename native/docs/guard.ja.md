# 契約からデータベースの検査条件と経路を照合する

[English](guard.md) · [実行方法](../README.ja.md) · [操作を調べる](review.ja.md)

[承認の確認・外部文書・隔離したSQLiteの試験](security.ja.md) には、許可・拒否を自分で再現する入力例があります。

## まず検査条件を読む

次のコマンドは、配布先で公開例を使う場合の例です。`examples\notes` の代わりに `examples\notes.bled` も使えます。保存先には新しい名前を指定します。実データ、鍵、データベースへの接続は不要です。

```powershell
.\bin\bledc.exe guard plan examples\notes --out plan.json
.\bin\bledc.exe guard verify examples\notes plan.json
.\bin\bledc.exe guard mutants examples\notes
.\bin\bledc.exe guard catalog examples\notes --out rules.json
.\bin\bledc.exe guard drift examples\notes rules.json
```

`plan` は宣言と処理の流れを通常の手順で検査してから、データベース側で使う式の番号を割り当てます。操作を名前順に並べた1始まりの位置に1,000を掛け、操作内の式番号と `expr_base` の差を足します。共通の `c.ctx` と `c.audit_perm` は番号1と3のままです。`numbers` から元の操作、式のキー、BLEX 側の式番号を調べられます。

| 欄 | 読み取れること |
|---|---|
| `rows` | 式ごとに、前に必要な呼出し・行・列の条件、引数の出所、監査の義務と原因、再利用する引数と列、上限、冪等性、役など17項目 |
| `expressions` | 読取り・書込み・監査の別、元のキー、変換後の式本文の SHA-256 |
| `gates` | 操作と権限確認の組ごとに利用できる役 |
| `gate_sha256`、`script_sha256` | 権限を確認する関数と、検査用の SQL 全体の SHA-256。式がないときは後者が null |

`verify` は再計算した計画を JSON として厳密に比較し、最初に異なる位置を表示します。`mutants` は上の計画から式ごとの欄や番号を一つずつ変え、差が表れることを検査します。比較対象を8項目に減らした場合に見逃す数も併記します。公開の notes については296件中184件、tickets については807件中503件を、比較対象を減らすと見逃します。

`catalog` は `bled-guard-catalog/1` 形式の基準表を作ります。`fields` に `query_no` を除いた17列、`rows` に各式の列、`expressions` に `no, kind, sql`、`gate_body` に役を確認する関数の本文を保存します。`drift` は同じ形のファイルを読み、行と列の並び順を除いて照合します。番号は `no` または `query_no`。両方あれば同じ値が必要です。行の重複や矛盾した番号は不正です。SQL と関数の本文では空白も比較します。欠落した列と値が null の列を区別します。終了値は一致で0、表の相違で1、形式や入力のエラーで2。差の合計と先頭32件までの表、番号、欄を表示します。

**計画は契約の定数を含みます。基準表は SQL 本文も含みます。** プロジェクトと同じように保管してください。生成した基準表との一致から、実際のデータベースの内容や出所は証明できません。共通式の設置、実際の権限や状態、認証情報の検査を行いません。

## SQL をテキストとして点検する

```powershell
.\bin\bledc.exe guard gen-checks examples\tickets --out review.sql
.\bin\bledc.exe guard verify-sql examples\tickets review.sql
```

このツールはファイルへの書き出しと再生成によるバイト単位の比較だけを行います。**この SQL をそのままデータベースに適用しないでください。** 旧版の生成手順と比較するため、番号1,000以上の既存の行を削除する文、関数と権限を変更する文を含みます。SQL の字句検査は SQL 全体の意味や実行時の結果を保証できません。役の確認がない場合、旧版が分岐のない `CASE` を出力する箇所は、常に拒否する `SELECT false` に変更しました。空の式表、対応外の番号、明示されていない役の確認は拒否します。`guard install`、接続、署名、承認は扱いません。

## 経路と BLEX の許可表を照合する

```powershell
.\bin\bledc.exe compile examples\notes --out candidate
.\bin\bledc.exe manifest export examples\notes --candidate candidate --out routes.json
.\bin\bledc.exe manifest verify examples\notes routes.json --candidate candidate
```

`bled-runtime-review/1` の `layout` にファイル名、操作、見出し名があります。`runtime_routes` は従来の実行系の順で、前方一致を末尾にし、各群で長いものを優先します。`bundle_routes` は束の順です。各経路はメソッド番号、パス、操作名、フラグの4要素です。フラグの2は前方一致、4はパラメーター付きの経路を表します。各操作の経路を7回試し、パラメーターがある場合には異なる文字を代入します。`allow` は BLEX の式番号が61,439未満の行で、操作番号、式番号、引数数の組です。束の中の対応する全行も比較します。

`--ticket 名前` と `--idem 名前` で既定の `x-bled-ticket` と `x-bled-idem` を変更できます。異なる英小文字、数字、ハイフンの名前を1〜24バイトで指定します。検査時にも同じ設定を指定します。`--candidate` を付けると発行したフォルダー全体を通常の `compare` と同様に比較します。省略時は入力から再生成した内容と表だけを扱います。比較する JSON 内に書かれたファイル名をたどりません。未署名の点検用資料で、サーバーの起動設定や承認済みの記録には使えません。新しい出力は1ファイル8 MiBまでです。

## チケット契約と保存した表の照合

開発キットのルートで `bled-dev run dev drift --out drift.json` を実行します。公開チケット14操作の規則を再生成し、既知の生成結果のハッシュと照合します。変更前の差が0件の状態から、1項目ずつを変更した6例で、差がある表と項目または規則を生成できない理由を検査します。最後に再び原本が一致することを確かめます。`--compare drift.json` は再計算した結果をバイト単位で比較します。

`--catalog tickets.json` を付けると `guard catalog` 形式のローカルの保存表で試せます。保存表は最大8 MiBです。契約に含まれる値を扱うため、プロジェクト内で保管してください。試験結果には差分の位置だけを記録します。DBには接続しません。保存表の出所や実際に適用されている権限は確認できません。
`bled-dev run dev drift --notes` は公開 Notes 6操作で式の前提、呼出し上限、行数、監査、役、引数の参照、再実行の規則を1項目ずつ変えます。90件以上を要求し、全項目を比較すると見逃しが0件になることと、8項目しか比較しないと一部を見逃すことを検査します。`--catalog` を指定する場合も、変更試験の前に元の6操作との一致が必要です。
## 記録したモデル提案とPostgreSQLの照合

固定の合成データを扱う検証コマンドです。初回に保存した96応答のZIPと、専用試験器をLinuxの一時PostgreSQL 16.16で動かした際のログを別に用意します。試験器の生成・入力の準備・保存ログの照合はBledだけで実行できます。実DBの再試験にはPostgreSQLとlibpqが必要です。

```text
bledc guard pg-trial --out PrivateTrial
bledc guard pg-replay-inputs Evidence.zip --out Inputs
bledc guard pg-replay-check Evidence.zip PGM1.log --out Verified.json
```

`--compare` と既存の出力名を指定すると、上書きせず再生成結果と比較します。ZIPはSHA-256が `70c626119bb5a02cea06cddf25ef9bfc1c46831bf18dcfb439cd5ec514b7cddf` の保存資料に限定します。入力には提案96件、試験管理者が与える承認72件と一覧1件だけを出力します。実行器が期待結果や以前の判定を受け取る必要はありません。照合器は4表の前後の状態、終了値と両OSのSQLiteでの判定を比較し、21か所を個別に変えて検出することを確認します。

試験器は使い捨てクラスタと固定権限専用です。運用DBの接続を指定するインターフェースはありません。スキーマの初期化、実行主体の分離、ソケットの設定と後片付けは試験環境側で行います。本人認証や承認の発行は試験管理者の入力で代用します。保存資料の照合では新しいモデル推論やDB処理を行いません。提案を実行層で拒否できたという結果は、モデルの出力が常に信頼できることを意味しません。
