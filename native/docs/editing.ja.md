# Bled で操作を追加し、動作を調べる

[English](editing.md) · [サービスの書き方](services.ja.md) · [1操作ずつの検査](operations.ja.md) · [案内](../README.ja.md)

1操作を編集するときに使う `unit 1;` 形式、全体を表す `service 1;` 形式は Bled の研究版のテキスト表現です。どちらも UTF-8 で拡張子は `.bled` です。このページのコマンドは Windows x64 版の `Bled-x64` 直下で実行します。小型版はコマンド名を `.\bin\bledc-direct.exe` に読み替えてください。全体の定義を変更するときは出力先に新しい名前を使います。

## 一覧に「最近の5件」を加える

~~~powershell
.\bin\bledc.exe new store.bled --resource items --run
.\bin\bledc.exe operation recent store.bled --out shop --run
.\bin\bledc.exe run shop --request shop\recent.request.json
.\bin\bledc.exe operation recent store.bled --compare shop
~~~

最初は `GET /items` だけです。次に `GET /items/recent` が増えます。後者では元のテナント境界を保ち、IDの降順で最大5件に絞ります。`--limit 3` など1から100を指定できます。模擬値は2番目の項目1件です。2操作とも式の番号に10000を使えるのは、式を操作ごとに解決しているからです。元の1操作を変更した場合は以下の編集手順を使います。

`recent` は元のチュートリアルの `examples/add_operation.py` に相当します。新しいフォルダーに出す場合に限り、固定した模擬入力 `request.json`、`recent.request.json`、`dev.db.json` を添えます。入力元の別ファイルはコピーしません。`--run` は模擬応答で確認します。

## 操作を単独で編集する

~~~powershell
.\bin\bledc.exe operation extract shop op_0000000002 --out recent.bled
.\bin\bledc.exe operation check recent.bled
.\bin\bledc.exe operation add store.bled recent.bled --out both.bled
.\bin\bledc.exe operation recent store.bled --compare both.bled
.\bin\bledc.exe check both.bled
~~~

`recent.bled` は `unit 1;` と1つの `operation` ブロックを持ちます。ブロック内はサービスと同じ契約、式番号、流れです。式番号を省いた場合は契約から決まる既定値を使います。全体の図や模擬DB、ファイルの取り込み、ツール言語の関数は含みません。`operation check` はここまでの型・意味、コンパイル後のバイト列と検査可能な経路を調べます。プロジェクトの整合性は追加時に調べます。

たとえば `recent.bled` を別名の `edited.bled` に保存し、タイトルを変え、契約の `rev` と流れの `contract_rev` をともに2にします。

~~~powershell
.\bin\bledc.exe operation replace both.bled edited.bled --out revision.bled
.\bin\bledc.exe impact both.bled revision.bled
.\bin\bledc.exe run revision.bled --request shop\recent.request.json --db shop\dev.db.json
~~~

- `add` は新しい ID、`replace` は存在する ID を必要とします。出力前に4つの図を既存の全体定義から作り直し、契約と図、ルート、式番号、バイナリを再検査します。他の操作は契約・流れ・式番号と実行用バイト列をもとと照合します。
- 既存の図で引き続き存在する項目は同じ値の由来や注記を保持します。不要になった要素は図から外れます。全体定義へのテーブルや所有者の新規追加は別途行ってください。
- 書き出し先が `.bled` なら全体を単一ソースに、それ以外なら定義と図のフォルダーにします。編集結果ではオブジェクトのキー順をそろえます。コメント、空白、任意の補助ファイルは移しません。`--compare` は同じ手順で作った出力のファイル名とバイト列を確認します。余分なファイルも差になります。元の入力は変更しません。書込み中に OS エラーが起きたときは出力が一部だけ残り得ます。

従来の JSON からも同じ単体を作れます。

~~~powershell
.\bin\bledc.exe operation prepare shop\op_0000000002.contract.json shop\op_0000000002.flow.json --exprno shop\op_0000000002.exprno.json --compare recent.bled
~~~

## 操作ごとに試験件数を確認する

~~~powershell
.\bin\bledc.exe test examples\tickets.bled --cases tests\tickets.cases.json --min-other 2 --out checks.json
.\bin\bledc.exe test examples\tickets.bled --cases tests\tickets.cases.json --min-other 2 --compare checks.json
.\bin\bledc.exe test examples\notes.bled --cases tests\notes.cases.json --min-4xx 2
~~~

最初の2回は14操作・56件で成功します。最後は4xx応答の試験が2件に満たない操作があるため、終了値は1です。`shortfalls` に対象の ID、`missing` に不足する種類を表示します。入力形式の誤り、検査結果の違い、比較結果の差は終了値2です。

試験ファイルを追加するときは、元の例をそのまま残して `--cases` を繰り返します。指定順で合計64ファイル・32 MiBまでです。

~~~powershell
.\bin\bledc.exe test examples\notes.bled --cases tests\notes.cases.json --cases tests\notes.additional.json --min-4xx 2
.\bin\bledc.exe test examples\tickets.bled --cases tests\tickets.cases.json --cases tests\tickets.additional.json --min-4xx 2
~~~

操作のログインが成立しない場合の8件、HTTP のメソッドが違う場合の2件を追加します。2つの実行で計84件になり、全20操作がそれぞれ2件以上の4xxと1件以上の成功を含みます。ログイン不成立では共通の模擬処理で先頭列に `A` を指定し、操作固有の式を呼ばないことも確認します。

試験は1～4,096件の配列です。各ケースに `request` の `method` と `path`、期待する `status` （200～599）を明記します。`name` は指定する場合に一意にします。任意の `id` はルーティング結果と一致する必要があります。`db` は模擬出力、`contains` は応答に含まれる文字、`must` と `never` はその操作の呼ぶべき式と呼んではいけない式の名前です。停止の期待値 `stop` は0だけを扱います。ほかの停止や操作名を固定した単体試験には `replay` が使えます。

~~~json
[
  {"request":{"method":"GET","path":"/items"},"status":200,"must":["list_items"]},
  {"request":{"method":"GET","path":"/items/recent"},"status":200,"must":["recent_items"]}
]
~~~

操作とリクエスト、模擬DBの定義を正規化して重複を除き、以下を操作ごとに集計します。リクエスト定義が異なっても同じ経路になることがあります。

| オプション | 区分 | 既定の最低件数 |
|---|---|---:|
| `--min-success` | 200～299 | 1 |
| `--min-other` | 300～599。旧版 tickets の2区分に対応 | 0 |
| `--min-4xx` | 400～499。サーバーエラーを分けて調べる場合に使用 | 0 |

同じ定義を繰り返した場合も `cases`、`statuses`、`instructions`、`calls` と式番号別の呼出し数には全実行を含めます。レポートには全体の実行記録の指紋を含めます。要求、応答、模擬データの内容を掲載しません。試験は1回3,000万命令、合計1億命令、実行記録16 MiBまでです。この件数は分岐網羅と本番承認を意味しません。実際のDBやネットワークへの接続、署名、過去の合格記録の再利用はありません。
