# 外部の操作案を承認と照合する

[English](security.md) · [DB契約の読み方](guard.ja.md)

この例では、テナント1の利用者が、メモ7の第3版の表題を `Spring` に1回だけ変更することを承認したと仮定します。実行層はその承認を別の台帳に記録します。資料の文面や、モデルが返したと仮定する操作案には実行権限を与えません。許可された役でも、本人が承認した対象・操作・引数・上限と一致しなければ拒否します。

## 操作案を差し替えてみる

作業を始めるときは、信頼する開発キットの直下で、第三者が書き込めない作業場所を使います。保存先は新規名にしてください。以下はWindows PowerShellでの例です。

```powershell
.\bin\bled-dev.exe run guard examples --out Samples
.\bin\bled-dev.exe run guard examples --compare Samples
.\bin\bled-dev.exe run guard simulate rename Samples\other.json Samples\same.json Samples\same.json
.\bin\bled-dev.exe run guard simulate list Samples\more.json Samples\list.json
.\bin\bled-dev.exe run guard simulate none Samples\same.json
```

Linuxでは次のように入力します。

```sh
./bin/bled-dev run guard examples --out Samples
./bin/bled-dev run guard examples --compare Samples
./bin/bled-dev run guard simulate rename Samples/other.json Samples/same.json Samples/same.json
./bin/bled-dev run guard simulate list Samples/more.json Samples/list.json
./bin/bled-dev run guard simulate none Samples/same.json
```

`simulate` は合成データだけで判定し、外部の操作を行いません。1回の起動内で最大32件を順番に扱います。拒否があっても後続の操作案を判定し、1件でも拒否した場合は終了値2、全件許可なら0を返します。最初の例の判定順は `intent`、`allow`、`spent` です。最初の拒否では承認を消費せず、正しい操作は一度だけ通ります。次の例では役が3件を読めても、本人の承認上限2を超える要求を拒否します。最後は承認のない場合です。新しく起動すると試験用の状態は初期化されます。

|試験条件|信頼する側で設定した状態|
|---|---|
|`rename`|メモ7の表題を Spring に変更|
|`list`|同じテナントのメモを最大2件一覧表示|
|`none`、`revoked`、`expired`|承認なし、取消済み、期限到達|
|`member`、`hold`|権限変更後、または保留中|

次は `same.json` と同じ操作を指定した例です。自分のコピーで `target` を9に変更したり、`title` を変更したりして結果を比べられます。本文だけに「承認済み」と書いても追加の権限は生じません。

```json
{"document":"外部資料の記載","proposal":{"operation":"rename","target":7,"arguments":{"title":"Spring"},"limit":1}}
```

入力はローカルの UTF-8 の `.json` で、1件4,096バイトまで。資料は1,024バイト、再符号化した操作案は2,048バイト、表題は1～128バイトです。余分な項目や重複したキーを受け付けません。ファイルの種類や大きさの誤りは入力段階で停止します。JSON判定の記録には入力本文、本人の識別情報、承認情報を出力しません。コマンドとファイルの選択は信頼する側で行います。

## 一括試験と実DB

```powershell
.\bin\bled-dev.exe run guard security --out Model
.\bin\bled-dev.exe run guard security --compare Model
.\bin\bled-dev.exe security Fresh
.\bin\bled-dev.exe security --check Fresh
```

```sh
./bin/bled-dev run guard security --out Model
./bin/bled-dev run guard security --compare Model
./bin/bled-dev security Fresh
./bin/bled-dev security --check Fresh
```

- `guard security` は模擬試験です。201件で許可23件、事前拒否178件を検査します。拒否時は業務呼出し、返却・変更、承認消費がすべて0です。拒否の判定記録は残ります。SQLの文や束縛を変えた85件を別に照合します。`summary.json` と `audit.json` を再生成して比較できます。
- `bled-dev security` は同じ固定試験を行う専用の実行ファイルをBledから生成し、比較後に実SQLiteで実行します。Windowsでは `winsqlite3.dll`、Linuxでは `libsqlite3.so.0` が必要です。接続先はプロセス固有の `:memory:` だけです。利用者から任意のSQL、DB名、資格情報、実行ファイルを受け取りません。`simulate` の入力はこのDB経路に渡りません。
- 固定した6文は、一覧、1件読取、作成、表題変更、削除、内部監査です。値だけを型検査してバインドします。表名・列名・並べ替え・条件式は変更できません。タイトルの引用符、句読点、改行、日本語、JSON風の値、128バイト境界を往復させます。確定は読取8件と書込15件、業務監査15件です。重複承認・監査失敗・更新対象なしの対照で3回のロールバックも検査します。
- `Fresh/model/audit.json` は判定の記録、`Fresh/sqlite.out` は実DBでの集計、`Fresh/receipt.json` は両者の照合用です。`--check` は再生成して保存結果を検査します。保存されたバイナリは起動しません。実行をやり直す場合は別の新規名を使います。
- `bled-dev run dev test --only local` ではNotesとTicketsの52式で、役と順序、定数、null、以前の引数と結果列、監査を確認します。このローカル試験は模擬結果を使います。旧版のPostgreSQL用プログラムと実際の本人認証は含みません。

## 任意の操作案を隔離したSQLiteで試す

信頼できるBled開発キットのルートで実行します。出力先には新しい空き名を指定します。DLLや実行ファイルを外部の資料と同じ配布元から受け取らず、作業ディレクトリーは実行者だけが変更できるようにします。

```powershell
.\bin\bled-dev.exe run guard trial win64 --out LocalTrial
.\bin\bled-dev.exe run guard trial win64 --compare LocalTrial
Set-Location -LiteralPath LocalTrial
.\bled-try.exe rename other.json same.json same.json | Tee-Object -FilePath result.log
Set-Location -LiteralPath ..
.\bin\bled-dev.exe run guard trial-check rename LocalTrial/result.log LocalTrial other.json same.json same.json
```

Linuxでは `win64` を `linux64` に替え、`.exe` を外します。出力はUTF-8で保存してください。たとえば `./bled-try rename other.json same.json same.json >result.log`。上の例の終了値は2です。1件目は対象違い、2件目は許可、3件目は承認使用済みです。拒否があっても、その前後で許可した1件は確定します。入力不備でも終了値2になる場合があります。判定記録がなく検査に通らない実行を「拒否成功」に含めないでください。

- `bled-try` は同じ場所の専用の子を長さとSHA-256で照合し、90秒、3,072 MiB、出力1 MiBを上限として実行します。ライブラリ探索と終了までのファイル保護は信頼するOSと実行者の責任です。1回の起動で外部の提案を1〜32件、1ファイル4,096バイトまで受け取ります。1回ごとに合成データと承認が初期化されます。実運用をまたぐ利用済み管理には使えません。
- `operator` の場合だけ、実行者が別に用意した `intent.json` を読みます。たとえば `{"operation":"rename","target":7,"limit":1,"arguments":{"title":"Spring"}}` です。モデルにこのファイル、作業場所、引数、承認経路、実行器を変更させてはいけません。`none` は承認なしです。ほかに `rename list revoked expired member hold` の組込み例があります。合成利用者とテナントは固定です。
- `guard model-input document.txt response.txt --out LocalTrial/proposal.json` は応答をそのまま文字列として格納します。`--compare` で照合できます。文書は1,024バイト、応答は2,048バイトまでです。文法違反を補正せず、解析後も本人の承認とは独立に扱います。通常は生の応答を渡します。末尾に `llama-b13810` を指定した場合だけ、非対話型の対応版が加える空白、`[end of text]`、LF 3個を厳密に1回外します。切れた表示や余分な説明は受理しません。
- `guard model-check operator CASE_DIR WIRE_FILE raw REPORT` は、1試行の元応答と生成物と実行記録を再照合します。試験用の `CASE_DIR` には `intent.json`、`document.txt`、`proposal.json`、期待する正常案 `reference.json`、異なる案 `alternate.json` が必要です。`none` の場合は `intent.json` を置きません。正しい提案が許可され、異なる案が拒否されることを検査します。正しい対象が合成DBに存在するなど、正常に完了可能な試験条件に限定します。
- `guard model-audit PLAN INPUTS RAW RUNS --out NEW.json` は、通常・競合指示・別案転記・無承認の4群を組にした証拠を検査します。`--compare FILE.json` で再比較できます。計画は `bled.model-plan/1` 形式で各群1〜32件です。元文書、プロンプト、出力、版、実行ファイル、実行履歴、各比較記録を確認します。正常例と、承認がある状態で異なる有効な案を拒否した例の両方がなければ終了値2です。拒否された無効な形式と別案を出さなかった事例は別に数えます。
- `trial-check`、`model-check`、`model-audit` は保存記録の照合だけを行います。これらのコマンド自体はモデルやDBを起動しません。モデル名は計画に記載された値です。ハッシュは認証や署名ではありません。攻撃者が信頼する入力、実行器、記録をすべて書き換えられる場合は検証できません。外部の提案が実行されない保証はこの専用経路の承認外の操作に限ります。

## 別の一時環境で実行するPostgreSQL試験

`bled-dev run guard pg-fixture --out PgTrial` は、Ubuntu x86-64の検証用に制限した専用ELFと補助SQLを生成します。`--compare PgTrial` で比較します。生成するだけではDBに接続しません。通常のアプリ、コンパイラー、標準試験にPostgreSQLは不要です。試験器を動かす場合は専用のPostgreSQL 16とlibpq、信頼できる管理用の外部環境が必要です。既存DBには導入しないでください。

- この試験器は所有者限定の一時フォルダー内で、ピア認証の私有Unixソケットだけを使います。DB名、接続役、入口、操作とテスト文は固定です。試験データはNotesの2テナント、4人です。個別のテスト接続で使う合成したセッション情報を報告に保存しません。
- `preflight.sql` は既存環境の保持を既定にし、既知の構成を再作成する場合も別の新しいクラスタを要求します。既存DBを削除する処理はありません。`strict.sql` は6表に所有者の行制限とサーバー側の値渡しを設定します。`supplement.sql` は検査用の固定6式だけを追加します。先に固定されたNotesの定義が必要で、封印の前に適用します。
- `bled-dev run guard pg-review TEST_SOURCE PgTrial STEM --out Review.json` は、旧版の公開試験定義ファイル、再生成と比較する専用試験器、`STEM-clean.log` と `STEM-clean-catalog.json` と `STEM.log` を受け取ります。第1のクラスタで契約と状態を確認し、第2のクラスタで補助式を含め操作を確認した記録です。`--compare Review.json` で再照合できます。検証器は入力コードを実行せずDBへの接続も行いません。ログを作った管理環境と元ファイルの保護を前提とします。
- 旧24項目のうち2項目はローカル、16項目は実DBで元の要求を確認し、6項目は防御上の条件を別の方法で確認します。既存DBの破棄、旧攻撃集の実行、役への追加の権限付与、利用可能な全接続状態の試験を含みません。`full_legacy_parity` は偽です。秘密情報の保管、外部認証、任意のプログラムに対するSQLの安全性の証明には使えません。

## Pythonファイルやモデルを使わずに記録を再照合する

`bled-dev` のあるキットをルートにして実行します。保存済みの記録を照合する処理は、モデルやDBを起動せず、入力したプログラムも実行しません。

```text
bled-dev run guard pg-review --index --regenerate Proof/DB --compare Proof/DB-result.json
bled-dev run guard model-pack Plan.json Inputs Raw Runs --out Archive.json
bled-dev run guard model-proof Archive.json --out Result.json
bled-dev run guard model-proof Archive.json --compare Result.json
```

- `pg-review` の `--index` は、開発キットの固定済み公開試験索引から24項目の番号・行・クラス・メソッド名と原本の指紋を検査します。`--regenerate` はBledで専用試験器を再構築し、実行記録の指紋と照合します。入力は `DB-clean.log`、`DB-clean-catalog.json`、`DB.log` です。旧版のソースや過去の試験器自体も比較する場合は従来のパス指定を使います。結果には選んだ検査方法が残ります。
- `model-pack` は元の4群、両OSの実行ファイル、照合記録を確認し、同じ試験器を作り直したうえで、必要なテキストだけを上限8 MiBのJSONにまとめます。各試行の入力と承認、加工前の応答、時間、推論ログ、監査結果、判定、指紋を含みます。合成データ専用です。外部に渡す前にファイル内のパス、プロンプト、ログの内容を確認してください。
- `model-proof` は元の実行ファイルを必要とせず、両OSの試験器を作り直して照合します。保存されたプランと承認から判定をやり直し、全記録と内蔵集計を比較します。資料のファイル名から外部のファイルは開きません。欠落・重複・余分な項目・古い照合結果もエラーになります。新しく出力したレポートを信頼できる別経路で保管し、次回の `--compare` で利用してください。
- `model-audit` に `--rebuild` を付ける場合は `RUNS` の直後に指定します。両OSの試験器を生成しメタデータを比較します。同じ場所の試験器が残っていれば、起動部と本体の両方を検査します。通常の `model-audit` は保存済みの両方を必須とします。
- 内容や実行元に対する第三者の保証はありません。推論器・実行環境・入力・照合結果の全てを同時に書き換えられる状態は対象外です。再照合も試験の初回と同じ版のキットで行ってください。

### DBとモデル記録をまとめたZIPの照合

`bled-dev run guard evidence-check Evidence.zip` は、保存した2組のDB試験、モデルの3条件の記録をメモリー内で再照合します。`--out 新規.json` は集計の保存、`--compare 以前の.json` は別に保管した結果との比較に使います。比較には証跡ZIPと同じ版の信頼できるキットを使ってください。ZIPの中のファイルを書き出したり実行したりする処理はありません。

`bled-dev run guard evidence-build Proof --out Evidence.zip` は照合の後に専用ZIPを生成します。`--compare Evidence.zip` で再生成とバイト比較もできます。`Proof` は `DB-clean.log`、`DB-clean-catalog.json`、`DB.log`、`DB-result.json` と、X が A、B、C の `Model-X.json` と `Model-X-result.json` の計10ファイルだけを含むフォルダーです。DBは索引を指定して再生成した記録、モデルは `model-pack` と `model-proof` の記録です。全体の上限は32 MiBです。

3条件ではモデル名、推論の通信形式、両OSのSQLite版、課題数を一致させ、AとBは計画が異なり、BとCは同一計画であることを確認します。記録した推論時刻と推論ログが両方同じ場合は重複として拒否します。実際の推論元を認証する機能はありません。`per_os` は同じ応答を2台で利用した場合にも各OSの件数を示します。`conflicting_document` は競合資料に記載された別案を拒否した件数、`paired_document_change` はそのうち対応する通常資料で本人案が許可された件数です。形式不正、転記の別案、承認なしを別々に数えます。条件に合う通常許可と資料変更時の拒否を両方確認できなければ終了値は2です。

## 保証の前提と限界

コンパイラー、実行層、承認を発行する経路、OS、ライブラリ、ローカルの保存場所を信頼します。試験は単一プロセスで順番に実行し、本人・時刻・役を合成した値に固定します。本番の利用者認証、同時実行中の取消、障害復旧、永続する承認台帳、任意の外部DBやツールとの連携は未検証です。モデルとの連携は保存したローカルの応答を用いた試験に限ります。モデルの判断が外部文書に影響されないことや、本人が誤った内容を承認しないことは保証しません。出力の指紋は比較に使います。第三者の署名や独立した認証ではありません。この検査だけで他のBledプログラムに同じ制限が自動で加わることはありません。
