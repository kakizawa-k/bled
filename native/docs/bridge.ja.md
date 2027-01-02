# Bledで処理を移植し、結果と条件を確かめる

[English](bridge.md) · [開発キット](development.ja.md) · [チケット管理例](desk.ja.md) · [定義から作る画面と試験の選別](bridge-changes.ja.md)

Windows x64 または Linux x64 の **Bled-dev** を信頼できる場所から入手し、本人だけが書き込める新規ディレクトリーに展開します。`bin` のある場所から実行します。開発、生成、比較、契約検査、コンパイラーの再構築はBledで行います。Python、外部コンパイラー、パッケージの導入、ネットワークは不要です。

## まとめて試す

Windowsでは次の2行を順に実行します。

~~~powershell
.\bin\bled-dev.exe bridge-demo Run
.\bin\bled-dev.exe bridge-demo --check Run
~~~

Linuxでは次のように実行します。

~~~sh
chmod +x bin/bled-dev bin/bledc
./bin/bled-dev bridge-demo Run
./bin/bled-dev bridge-demo --check Run
~~~

最初のコマンドは新規の `Run` にBledプロジェクト、比較記録、生成物、検査結果を保存します。`Run/report.html` を開くと日本語で金額、分岐、入力ごとの差を確認できます。[英語版の手順](bridge.md)に対応する画面は `Run/report.en.html` です。機械処理用には `Run/report.json` を使います。閲覧用のHTMLはスクリプト、通信、外部フォントを使いません。

2行目はファイルの再生成、チェックポイントとなる記録と照合結果の点検、コンパイラー再構築の照合を行います。保存先にあるプログラムは起動しません。実行をやり直すには `Run2` など新しい名前を選びます。作業中に他の人が書き換えられる場所や同時使用中の場所を避けます。

一括実行にはOSのSQLiteと、書き込みから実行専用の保護へ変更できるメモリーページが必要です。JITが禁止された環境では制限をそのまま保ち、`bledc bridge check` と下記の個別操作を使います。`check` はBled内での検査、`bridge-demo` は生成したプログラムの実行も含む検査です。どちらも合成データを使います。

| 保存場所 | 確認できる内容 |
| --- | --- |
| `Run/case/example` | Rustの送料関数、COBOL例、編集用の共通表現、契約、入力と手作業で設定した送料の期待値 |
| `Run/case/shipping` と `Run/shipping-run` | 正常10件と想定したエラー3件。検査済み契約、BTO1、テスト付きBledプロジェクト、両OSのZIP、実行したOSの結果 |
| `Run/case/legacy` と `Run/legacy-run` | 既存のCOBOL実行記録152行を照合。データの末尾に誤りを足した一括入力は終了値2、部分出力なし |
| `Run/case/controls` | 意図的な変更の検出、反例、仮想ファイルへの書き込み、標準出力、標準エラーの記録 |
| `Run/case/desk` と `Run/case/definitions` | 一つの定義から作ったチケット窓口、画面の見本、API仕様、入力検査の例、変更案。アプリの検査はメモリーDBで行い、サーバーを起動しません |
| `Run/case/focus` | 関数の改名、計算の変更、期待値の更新、依存が不明な場合の試験選別と全件照合 |
| `Run/logs` | 実SQLiteのメモリーDBでの承認制御、限定JITと燃料不足を別プロセスで実行した結果 |

計算結果と比較器の両方を確認します。境界を5,000円から5,500円に変えた別のプログラムは固定13件中4件、自動生成128件中6件で相違します。注文額5,000円、値引き0円の送料は基準で0円、変更版で600円です。保管したCOBOL結果の1円の変更は11行目で検出します。検査用の変更を実際の成果物に混ぜません。

## 1. 読み取り、編集、再出力

以下の `bledc` と `bled-dev` はキット同梱の実行ファイルです。Windowsでは `.\bin\bledc.exe` と `.\bin\bled-dev.exe`、Linuxでは `./bin/bledc` と `./bin/bled-dev` と読み替えます。`--out` は新規の名前、`--compare` は既存の内容を変更しない照合です。

~~~text
bledc help bridge --lang ja
bledc bridge sample --out Example
bledc bridge read rust Example/shipping.rs --out Fee.json
bledc bridge read javascript Example/shipping.js --out FromJS.json
bledc bridge read bled Example/shipping.bled --out FromBled.json
bledc bridge emit Fee.json --to bled --out Fee.bled
bledc bridge emit Fee.json --to rust --out Fee.rs
bledc bridge emit Fee.json --to javascript --out Fee.js
bledc bridge drift Fee.json --source Example/shipping.rs --to bled --generated Fee.bled
bledc bridge run Fee.json --inputs Example/rows.json
~~~

`bled.bridge/1` の `origin` は入力の言語、原文のバイト列と初回の `unit` のSHA-256を持ちます。コピーしたJSONの `unit.body` を編集できます。`origin` は保存しておきます。`drift` は原文と再読結果、必要なら出力も比較します。自動生成したヘルパーと識別値のあるコードは正規の出力に限って読み戻します。変更後は共通表現から再出力します。原文だけの変更と、計算内容の変更は別々に記録されます。

- 共通表現は副作用のない1関数です。引数1～6個は変更不可、戻り値1～6個、局所変数64個まで。`needs` は空の配列に限ります。分岐、比較、代入、検査、戻り値、四則と剰余に対応します。各演算を符号付き32ビット整数の範囲で検査し、商は0方向へ丸めます。最小整数を −1 で割る場合は剰余も失敗します。
- `unit.body` は `let`、`set`、`if`、`assert`、`return` の列です。例は `{"op":"let","to":"net","value":["amount","-","discount"]}` です。条件には比較式、`if` には `then` と `else` の2つの列、`return` には `values` を書きます。全経路で戻り値が必要です。式は20段、分岐は10段、命令は128個、式の節点は1,536個が上限です。入力原文はUTF-8で64 KiBまでです。
- Rustの `i32`、`let mut`、末尾式、`assert!`、Bledの `require(条件,"assert")`、JavaScriptの `let` と `const` など、対応する文法だけを読みます。名前は小文字の英字で始まる移植可能なASCII名です。任意の呼び出し、ループ、浮動小数点、JavaScriptの通常の `/`、暗黙の型変換などは扱いません。対象の整数モデルはJavaScriptの倍精度演算、Rustのラップアラウンド、Bledの広い整数演算と挙動が異なる場合があります。
- `run` は共通表現の計算と、生成したBledをコンパイルしたBTO1の実行を照合します。Rust、JavaScript、COBOL処理系は起動しません。出力の再読、コンパイル、実行、元処理との一致を区別してください。

### COBOL例と圧縮十進数

~~~text
bledc bridge read cobol Example/shipcalc.cob --out Legacy.json
bledc bridge read integer-flow Example/flow.json --out FromFlow.json
bledc bridge pack Example/flow.json --inputs Example/decimal.json --compare Example/decimal.bin
bledc bridge unpack Example/flow.json --inputs Example/decimal.bin --compare Example/decimal.json
bledc bridge record Example/flow.json --inputs Example/decimal.json --reference Example/reference.txt --out Old.json
bledc bridge replay Legacy.json --against Old.json
~~~

`convert` が扱う符号なし整数の限定例です。`bled.integer-flow/1` は最大14項目、各1～8桁、加減算・比較・分岐、代入時は絶対値の下位桁を保持します。`pack` と `unpack` はこのデータ定義に従い、1桁4ビット、末尾F、偶数桁は先頭0の符号なし形式だけを扱います。出力側の項目は `--outputs` で選びます。符号付き・小数・コピー句全般や任意のCOMP-3宣言の取込みは対象外です。

## 2. 観測結果の保存と差分

~~~text
bledc bridge record Fee.json --inputs Example/rows.json --captured Example/baseline.json --out Log.json
bledc bridge replay Fee.json --against Log.json --same
bledc bridge read rust Example/changed.rs --out Edit.json
bledc bridge replay Edit.json --against Log.json
bledc bridge diff Fee.json Edit.json --seed 7301 --cases 128 --out Difference.json
bledc bridge view Edit.json --against Log.json --lang ja --out Difference.html
~~~

最後の3行は変更を検出し、終了値1を返します。`diff` は両方の定数の近傍と擬似乱数で1～512件を作り、最大512試行で最初の反例を小さくします。最小性や全入力の一致は保証しません。`--inputs` で固定した入力も使えます。`view` は入力と整数の戻り値を含むため、非公開のデータは保護して扱います。

`--captured` には `{"inputs":[[1]],"observations":[{"result":{"ok":true,"value":2},"stdout":"","stderr":"","effects":[]}]}` の形で外部記録を渡せます。失敗時は `{"ok":false,"error":"名前"}`、副作用は `{"kind":"audit","target":"notes","sha256":"…"}` などの配列で渡します。種類は `write`、`mkdir`、`audit`、指紋は小文字の16進64文字です。外部記録の正しさは採取者が担保します。`--captured` も `--reference` も指定しない場合はBled内の実行を基準にします。

~~~text
bledc bridge record Example/observe.bled --tool --inputs Example/observe-rows.json --out IO.json
bledc bridge replay Example/observe.bled --tool --against IO.json --same
bledc bridge compare-logs IO.json --against IO.json --same
~~~

`--tool` は信頼できる単独ファイルの `fn main(args)` 専用です。整数引数を文字列で渡し、各行で空の仮想ファイル環境を作ります。ホストのファイルは提供しません。各行50,000、収集単位で合計10,000,000命令が上限です。任意の相手が書いたプログラムの実行隔離は保証しません。`compare-logs` はどちらの対象も実行せず、同じ順序の入力について戻り値またはエラー、標準出力、標準エラー、副作用の順序と内容を比較します。未記録の外部DBの状態は観測できません。

`--same` は対象の指紋の一致も要求します。`--pin` には信頼できる別経路で保管した記録の `sha256` を指定します。記録自体にあるハッシュは署名になりません。

## 3. 契約検査、再検査、ビルド

~~~text
bledc bridge prove Fee.json --contract Example/contract.json --out Proof.json
bledc bridge verify Fee.json --contract Example/contract.json --proof Proof.json
bledc bridge prove Fee.json --contract Example/small.json --exact --budget 32 --out Finite.json
bledc bridge build Fee.json --against Log.json --contract Example/contract.json --proof Proof.json --out Bundle
bled-dev bridge-check Bundle NativeRun
~~~

`bridge-check` はキット直下に置いたフォルダーを指定します。検査済み表現からホスト用のアプリを作り直して別の新規ディレクトリーで起動し、正常バッチと壊れたバッチを検査します。WindowsとLinuxの記録を集めたら `bledc bridge compare Bundle WinRun LinuxRun` で照合します。

`bled.bridge-contract/1` の `ranges` には引数ごとに閉区間、`requires` には前提、`ensures` には事後条件を書きます。事後条件では戻り値を `$0` から順に指定します。例えば `{"if":[["amount","-","discount"],"<",5000],"then":["$0","==",600],"else":["$0","==",0]}` は閾値を含む規則です。

- 区間法は算術例外を確認し、入力について確定した分岐条件を伝え、必要に応じて領域を分けます。検査側は分割の両側をたどり、全葉の根拠と実現可能な入力を再確認します。`--exact` は有限領域を全列挙し、再検査時は通し番号から各入力を復元します。`--budget` は領域の節点数または列挙点数で、既定512、上限4,096です。
- `proved` のみ成功です。`counterexample` は反例、`unknown` は予算不足、`vacuous` は前提を満たす入力なし、`unsupported` は検査未対応です。後者4種は終了値1です。`Example/fails.json` で反例、`Example/small.json --exact --budget 31` で未完了を試せます。入力不正、証明書改変、失敗した証明書の利用は終了値2です。
- 記録は共通表現、契約、生成したBledとBTO1の指紋を含みます。`build` に契約と証明書を一緒に指定すると、両方の再検査と全観測の一致が必要です。前提の外は件数を別記します。保証の対象は検査器が扱う整数モデルです。パーサー、検査器、コンパイラー、VM、OSの正しさを前提とします。機械語や外部言語そのものの形式証明は含みません。

## 4. AIが提案した操作を止め、承認後に再開する

~~~text
bledc bridge agent win64 --out Gate
~~~

Linuxでは `linux64` を指定し、`Gate` で `chmod +x bled-agent` を実行します。以下はWindowsで `Gate` をカレントディレクトリーにした例です。Linuxでは `./bled-agent` を使います。

~~~powershell
.\bled-agent.exe check
.\bled-agent.exe exercise
.\bled-agent.exe init
.\bled-agent.exe pause operator.json offer.json
.\bled-agent.exe resume operator.json offer.json
.\bled-agent.exe approve operator.json approve-first.json
.\bled-agent.exe resume operator.json different-target.json
.\bled-agent.exe resume operator.json offer.json
.\bled-agent.exe approve operator.json approve-next.json
.\bled-agent.exe resume operator.json offer.json
.\bled-agent.exe audit
~~~

最初の2回の `resume` は未承認と対象違いで終了値1です。正しい対象への変更は1回だけ通り、次の読み取りには別の承認が必要です。`revoke operator.json` で未使用承認を無効化し、`cancel operator.json` で処理自体を終えられます。`status` は待機状態を返します。

- `check` は実SQLiteのメモリーDB、`exercise` は新規の `trial.sqlite` を使います。44操作、確定19、拒否24、意図的なロールバック1、再接続88回です。各操作後にメモ、使用済み承認、監査、保存した進行状況を再照合します。再実行は新規のフォルダーで行います。
- 通常の操作は `approval.sqlite` を使います。1つの処理に1～3段階、最大32処理、承認は最大64件です。対象は合成データの一覧、参照、追加、改名、削除に限ります。固定した文に検査済みの値をバインドします。処理の進行、承認の消費、変更、監査を同一トランザクションで確定します。拒否時は書き戻さず、理由を標準出力に返します。拒否の記録は呼び出し側で保管します。
- 外部文書と提案には権限がありません。信頼する側が本人、役割、セッション、時刻、権限の世代、操作、対象、引数、上限、期限、承認とDBを保護します。`operator.json` 等のファイルはこの境界を再現する試験データです。利用者やモデルが承認ファイルを差し替えられる場所では成立しません。既定のWindowsでは `winsqlite3.dll`、Linuxでは `libsqlite3.so.0` が必要です。実際の本人確認、外部モデル、モデルが文書の影響を受けないことは検証していません。

## 5. 別経路の自己再構築と限定JIT

キットの先頭に戻り、Windowsでは次を実行します。Linuxでは `linux64` と対応する実行ファイルを指定し、新規に生成したプログラムには実行権を付けます。

~~~powershell
.\bin\bledc.exe bridge cross win64
.\bin\bledc.exe bridge seed win64 --out Seed
Set-Location Seed
.\bled-seed.exe win64 --out ../Stage
.\bled-seed.exe win64 --compare ../Stage
Set-Location ..
.\Stage\bin\bledc.exe bridge cross win64 --root Stage
.\bin\bledc.exe bridge jit win64 --out Kernel
.\Kernel\bled-jit.exe check
.\Kernel\bled-jit.exe Kernel/shipping.json Kernel/rows.json
~~~

- `Seed` はBledソースと信頼する小さな起動用実行ファイルを含み、既存の `bledc` の設置なしで特定版を再生成できます。`bled-seed` はソース全体の指紋を検査し、通常の命令生成器を含まず、末尾から命令を構成してラベルを解決します。`cross` は通常経路とのBTO1の同一性と、再構築したコンパイラーと設置済みのバイト単位の一致を検査します。両経路は構文解析、リンク、x64生成、値とOSの層を共有します。最初の起動用実行ファイルの信頼性は別途確認が必要です。
- `bled-jit` は入力された機械語を受け取りません。戻り値1個、加減乗算・比較・検査・前向き分岐に限定し、最大124命令、96スロット、512行、燃料65,536です。全経路の初期化、書き込み範囲、分岐先、別に生成したバイト列の一致を確認します。ページは書き込み可能、実行可能、解放の順で扱います。検査は8本43行、追加の境界入力512件、拒否16件です。行数と命令数の積に満たない燃料では実行しません。
- `bledc bridge kernel Kernel/shipping.json --inputs Kernel/rows.json` は参照計算、命令モデルとBTO1を比較します。`--against Run/logs/shipping.out` を加えるとJITの記録も確認できます。JITの結果を再取得するには `bridge-demo` を別名で実行します。通常のBledアプリには実行可能ページの操作を追加していません。

試験全体は `bled-dev test --out All.json` と `bled-dev run dev thresholds All.json` で確認できます。検査者自身が選んだ既知の入力です。他の実装が扱うすべての言語や証明体系との互換性、独立したセキュリティ監査は含みません。

実行記録を保つため、チケット窓口を起動するときは[手順](bridge-changes.ja.md)に従って新しいフォルダーに生成します。画面・仕様の生成と試験選別で参考にした4件もこの手順に記載しています。

## 取り入れた設計の出典

機能はBledで実装しました。下記の調査版は設計を比較した資料です。

| 分野 | 参照した設計 |
| --- | --- |
| 変換 | [nexus-blood](https://github.com/Shatoshinakamoto/nexus-blood/blob/e878ee898c453ae20311f46f545d74d79d58ae0f/README.md) の編集可能な共通表現、[Tetanus](https://github.com/aaronhancock/tetanus/blob/9af91098bad41f704796805d59ac751b13790897/README.md) の読める変換結果と工程ごとの検査 |
| 照合 | [Blood Anything](https://github.com/agnogad/blood-anything/blob/5660dc6c7e092e6a5d28c23e0c484f2708188d3d/README.md) の観測記録・再生・差分 |
| 契約 | [bprove](https://github.com/6xvl/blood/blob/bfdd386be35b5c3c93ef75ed0c043dc2874f3afd/README.md) の反例と未証明の区別、[Rattle](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/README.md) の再検査と前提の明示 |
| 権限 | [PsychoScript](https://github.com/anomalyco/psychoscript/blob/1796b241abb4c45d58da9354e2e6fb247d018ed4/README.md) の許可した操作への限定と中断・再開 |
| 再構築と実行 | [blood-z](https://github.com/chicagobuss/blood-z/blob/f5da0cdb804c561195a3d44f861af76561a7d6e4/README.md) の別経路による構築、[jit-blood](https://github.com/timfewi/jit-blood/blob/7907482c872f4b3858ea03f83506b3dd0158cd95/README.md) の限定した命令と実行時生成の検査 |
