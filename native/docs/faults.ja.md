# 契約を比較し、試験用の変更を一つずつ確かめる

[English](faults.md)

契約として単独で有効でも、以前の契約と違うことがあります。たとえば tickets の削除処理には、先に関連するメッセージを削除する順序の指定があります。この指定を外す変更は、契約の構文からは判断できません。レビュー済みの契約ファイルを比較元に指定すると、変更された式と項目が表示されます。

## 契約を比較する

標準版を展開したフォルダーで、変更前のファイルはそのまま残してください。次の例はコピーの内容を比較します。`REVIEW.json`、`result.json` には新しい名前を使います。

~~~powershell
$c = ".\bin\bledc.exe"
$old = ".\examples\tickets\op_0000000c0b.contract.json"
if (Test-Path -LiteralPath REVIEW.json) { throw "REVIEW.json は既にあります" }
Copy-Item -LiteralPath $old -Destination REVIEW.json -ErrorAction Stop
& $c contract check REVIEW.json --against $old --out result.json
& $c contract check REVIEW.json --against $old --compare result.json
& $c impact examples\tickets examples\tickets --contracts
~~~

`contract check NEW.json --against OLD.json` は両方の契約を検査し、同じ操作 ID の全項目を比較します。辞書のキー順と空白は無視し、配列の順序とスカラーの型を区別します。`exprs`、`gates`、`branches` の項目はキー名で対応付け、順序が変われば `$sequence` も記録します。未変更は終了値0、有効な変更ありは1、検査エラーや操作 ID の違いは2です。以前のレビューを自動で引き継ぐ機能はありません。

| 変更箇所 | 結果に出る項目 | 確認する点 |
|---|---|---|
| `exprs → delete_ticket → after` | `order` | 削除の順序を保証する式が残っているか |
| `idempotency` | `retry` | 同じ要求を再度受け取った時の応答が変わらないか |
| `gates`、`enforces` | `access` | 操作を許可する利用者が増減するか |
| `reads`、`writes` | `storage` | 読み書きする対象が変わるか |

報告には項目までのパス、変更の種類、両契約の正規化後の SHA-256 が入ります。順序と再実行については確認用に値の一部を示します。SQL の全文や要求本文は差分に入れません。`impact BEFORE AFTER --contracts` は両方のプロジェクトを構築して照合し、通常の影響範囲に `contracts` を追加します。追加・削除した操作は元の `added`、`removed` に、共通の操作で契約が変わった部分は `contracts.modified` に入ります。

## 公開の38件を試す

~~~powershell
& $c measure faults examples\tickets tests\tickets.faults.json --out faults.json
$LASTEXITCODE
& $c measure faults examples\tickets tests\tickets.faults.json --from 28 --limit 1
~~~

単体版や小型版では `$c` を手元の実行ファイルに合わせ、`examples\tickets` を `examples\tickets.bled` に替えます。個別契約ファイルを使う最初の例は標準版用です。

この例の最初の終了値は **1** です。38件のうち36件は指定した段階で拒否されます。`EX3-28` は削除順序、`EX3-32` は再実行時の扱いを変えます。この2件は契約の通常の検査を通り、元のバイナリとの照合と全体の再構築で拒否されます。比較元を明示する `--against` は、この固定した38件の採点に使いません。

最初に無変更のプロジェクトを検査します。変更は毎回別のメモリ上のコピーにのみ加えます。試験は `contract`、`flow`、`conform`、`figures`、`chain` をそれぞれ独立に行います。最後の段階は同じ共有ライブラリで全操作、経路、束、図を組み直し、元の全操作のバイナリと比較します。配布ストアの書き込みや承認の検査は行いません。SQL、外部コマンド、変更したバイナリを実行しません。

- `OK` は指定した段階での拒否、`OTHER` はそれ以外の段階だけでの拒否、`HOLE` はどの段階でも拒否しなかったことを示します。注釈を変えるだけの対照でも `HOLE` になります。結果には拒否理由の先頭を含むため、公開できる試験用資料だけを使ってください。
- 選んだ全件が `OK` なら終了値0です。`OTHER` または `HOLE` があれば1です。計画と入力の不一致、対照の失敗、壊れた計画、比較対象と報告の違いは2です。`selected_ok` は指定範囲、`complete` は全件実行の有無、`ok` は全件を実行して指定した段階で全て拒否した場合を示します。`--compare FILE.json` で以前の報告と照合できます。
- 入力は `bled.faults/1` の JSON で最大1 MiB、`changes` は1～128件です。`case` は重複しない試験名、`id` は対象の操作、`label` は説明、`stage` は想定する段階です。`part` は `contract`、`flow`、`figures`、`binary` のいずれかを指定します。`path` は最大64要素でキー名か0始まりの配列位置を並べます。
- `replace` は変更前の `before` と変更後の `after` が必要です。`remove` は `before` を確認して要素を削除し、`swap` は指定した位置からの2要素が `before` に一致する場合に順序を逆にします。バイナリは `toggle` 専用です。位置はバイト番号、末尾からの負の番号、または `"middle"` です。全件について前提を確認してから、1始まりの `--from` と `--limit` で実行範囲を絞ります。

出発点は公開版 Bled の `examples/tickets/run_faults.py` です。試験項目をデータに移し、複数の中間フォルダーや Python プロセスを使わずに実行します。検査の判定は実装者による申告です。独立した第三者の試験と承認は別途必要です。

## 公開の見本26項目をBledで試す

~~~powershell
.\bin\bledc.exe measure examples examples/notes.bled examples/tickets.bled --out report.json
.\bin\bledc.exe measure examples examples/notes.bled examples/tickets.bled --compare report.json
~~~

新しいファイル名を指定します。出力先を省くと結果は標準出力に出ます。`notes` と `tickets` はこの順に指定します。元のサービスのディレクトリも使用できます。手元の任意の業務サービスに適用できる一般的な検査は `check`、`contract check`、`flow check`、`conform` です。`measure examples` は公開見本に固有のデータを使います。

[契約と役割](../src/example_contracts.bled)と[実行時の利用者情報](../src/example_context.bled)で、旧版Bledの `tests/test_contract_figure_consistency.py`、`tests/test_role_consistency.py`、`tests/test_ctx_role_shape.py` の26項目を43条件に分けます。出力の形、列と型、式番号、書き込みの役割、監査、未完成の分岐、ロールの値と実際に呼ばれた式を検査します。元の入力は変更しません。

- 終了値0は全43条件の一致、1は実行できた検査の不一致、2は不正な入力や `--compare` の結果の差です。出力の `expected` が `ok` 以外なら、そこで指定した規則による拒否を期待しています。
- 一致しても承認と独立検証は行いません。権限の試験はメモリー上のモックだけで行い、実際のDBや利用者を使いません。構築時の `example_checks` は、期待する規則を1箇所だけ誤らせ、42件一致と終了値1を確認します。

## 完全なソースにある試験結果の集計ツール

`tools/test-results.bled` は、開発用の完全なソースから構築した CTest の一覧と実行ログを突き合わせます。出力ログは1ファイル8 MiBまで、テスト名は空白を含まないものに限ります。Windowsの例です。`out` は `native` を構築済みのフォルダーとします。ログはUTF-8で保存します。

~~~powershell
ctest --test-dir out -C Release -N | Set-Content -Encoding utf8 plan.txt
ctest --test-dir out -C Release --output-on-failure | Set-Content -Encoding utf8 tests.log
.\out\Release\bledc.exe build-tool native\src\core.bled native\src\json.bled native\tools\test-results.bled --out results.bto
.\out\Release\bledvm.exe results.bto plan.txt tests.log
~~~

時間制限のため実行を分けた場合は、`plan.txt` の後に全組のログを渡します。欠落、重複、スキップ、名前・番号の違い、失敗や集計の不足を拒否します。自分で採取したログを確認するためのものです。ログの発行元や改ざんの有無を保証する機能はありません。
