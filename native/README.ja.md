# Bled 専用コンパイラ

## 送料とCOBOLの移植を試す

Bled-devを展開し、Windowsでは `.\bin\bled-dev.exe bridge-demo Run`、Linuxでは `./bin/bled-dev bridge-demo Run` を実行します。Linuxで必要なら先に `chmod +x bin/bledc bin/bled-dev` を実行します。`Run/report.html` で処理の流れ、固定入力ごとの差、契約の検査と意図的な変更の結果を確認できます。OSのSQLiteとJITを許可する環境で、合成データと新規フォルダーを使用します。

[言語変換・再生・契約・承認・自己再構築の手順と制限](docs/bridge.ja.md) · [English](docs/bridge.md)

[1つの定義からチケット管理画面とAPIを生成し、変更が届く試験を選ぶ](docs/bridge-changes.ja.md)

## ブラウザーでチケットを管理する

Windows用の開発キットを展開し、`bin` のあるフォルダーで次のコマンドを順に実行します。OSのSQLiteを使います。Pythonは不要です。

~~~powershell
.\bin\bled-dev.exe run desk win64 --out Desk
Set-Location Desk
.\bled-desk.exe
~~~

[ローカル画面](http://127.0.0.1:8787/) を開きます。Ctrl+Cで終了します。再開は同じフォルダーで最後のコマンドだけを実行します。本人だけが使う端末で架空データを使ってください。認証はありません。

[Linuxの手順、保存の確認、エラーの修正](docs/desk.ja.md) · [SQLとAI操作の防御試験](docs/desk.ja.md#proof)

## Bled-dev で開発する

`bin` に `bled-dev` と `bledc` がそろっていれば、このフォルダーでBledの開発、ビルド、試験、配布ができます。Windowsでは次の手順で始めます。

~~~powershell
.\bin\bled-dev.exe test --only compiler
.\bin\bled-dev.exe run new shop.bled --run
.\bin\bled-dev.exe run check shop.bled
.\bin\bled-dev.exe guide --lang ja --os win64
~~~

Linuxでは `./bin/bled-dev` と `--os linux64` を使います。新しいサービスは模擬データで動作します。`shop.bled` が存在する場合は未使用の名前に変えてください。`guide` に `--topic test` を加えると試験に関する例だけが出ます。

[ソースZIPから再構築する方法と試験の説明](docs/development.ja.md) · [時間とメモリーの上限](docs/runner.ja.md)

`Bled-project.zip` はソースと資料だけの配布物です。起動には対応する信頼済みのBledキットが必要です。サービスの本番用署名や外部DB接続は標準試験に含みません。Deskと防御試験は端末上のSQLiteを使用します。

## 関連資料と別の配布形式

[English](README.md) · [Bledでビルドと試験を行う](docs/development.ja.md) · [開発用ランナー](docs/runner.ja.md) · [CSVを読み書きする](docs/csv.ja.md) · [チケット管理の例を生成する](docs/ticket-generation.ja.md) · [i32演算を確かめる](docs/wasm-exercises.ja.md) · [実行ファイルの検査](docs/native-check.ja.md) · [最初のBledツール](docs/first-tool.ja.md) · [ツールの試験と配布](docs/tool-project.ja.md) · [送料と割引の明細](docs/shipping.ja.md) · [Wasmの関数を取り出す](docs/wasm-extract.ja.md) · [変換した関数を呼び出す](docs/wasm-bindings.ja.md) · [文字の位置](docs/text-locations.ja.md) · [前後の文字を表示](docs/excerpt.ja.md) · [公開例を使った自己試験](docs/selftest.ja.md) · [計算式と補助手続き](docs/expressions.ja.md) · [小数の定数加算を置き換える](docs/fold.ja.md) · [長い行の折り返し](docs/wrap.ja.md) · [変換できる組合せ](docs/translation-matrix.ja.md) · [変換元と出力先の実行記録](docs/directions.ja.md) · [追加例と過去の構文木照合](docs/alternates.ja.md) · [追加記録の影響を試算する](docs/receipts.ja.md) · [日英の対応表を作る](docs/table.ja.md) · [82種の公開試験](docs/reproduction.ja.md) · [契約と処理をBledで編集](docs/parts.ja.md) · [Bledで試験を書く](docs/tool-tests.ja.md) · [132規則の検査](docs/rules.ja.md) · [ツールの静的検査](docs/lint.ja.md) · [移行診断と図の照合](docs/migration-review.ja.md) · [1本で使うBled](docs/system.ja.md) · [Bledだけで再構築する版](docs/core.ja.md) · [コンパイラーと値処理の直接生成](docs/words.ja.md) · [配布ZIPの作成と照合](docs/package.ja.md) · [リンク版とオブジェクトの生成](docs/linked.ja.md) · [単体版と C17 での初回構築](docs/single.ja.md) · [契約の比較と38件の試験](docs/faults.ja.md) · [構文データの出力](docs/input-units.ja.md) · [旧版のコマンド一覧との対応](docs/commands.ja.md) · [模擬実行と編集](docs/compatibility.ja.md) · [リクエストの頻度制限](docs/rate.ja.md) · [設計と範囲](docs/design.ja.md) · [値ライブラリを Bled から再構築](docs/values.ja.md) · [操作の確認と編集](docs/review.ja.md) · [操作ごとのコマンド](docs/operations.ja.md) · [操作の追加・差し替えと試験](docs/editing.ja.md) · [命令表の検査](docs/runtime.ja.md) · [運用設定と公開記録の照合](docs/offline.ja.md) · [構築とデータ照合](docs/store.ja.md) · [参照経路の調査](docs/graph.ja.md) · [他言語へ変換](docs/translation.ja.md) · [HTTP 入力と受信の順番](docs/http.ja.md) · [Windows 実行ファイルの直接生成](docs/direct.ja.md) · [Linux 実行ファイルの直接生成](docs/linux.ja.md) · [外部に出す名前](docs/names.ja.md) · [x64 の実行ファイルとオブジェクト](docs/objects.ja.md) · [WebAssembly とブラウザー出力](docs/wasm-output.ja.md) · [起動計画とログ](docs/supervisor.ja.md) · [未署名データと公開署名の検査](docs/public.ja.md) · [Blood の調査ツール](docs/blood_index.ja.md) · [変更と出典](NOTICE) · [Blood の MIT 全文](licenses/Blood-MIT.txt)

**Bled-dev を展開した方へ**　`bin` がある場所で、Windowsは `.\bin\bled-dev.exe test --only compiler`、Linuxは `./bin/bled-dev test --only compiler` と入力します。起動試験、2世代のコンパイラー再生成、試験と配布ファイルの照合をまとめて行うには末尾を `verify 試験01` に変更してください。試験先には新しいフォルダー名を指定します。[監督用プログラム](docs/runner.ja.md)と[Bledで開発する手順](docs/development.ja.md)を参照してください。信頼する初期コンパイラーと対象OSが必要です。Python、CMake、C/C++や外部の仮想機械をインストールする必要はありません。

**Bled-native を展開した方へ**　Windows では `.\bin\bledc.exe selftest`、Linux では `./bin/bledc selftest` を試してください。[サービス作成とコンパイラーの再生成](docs/system.ja.md)に進めます。専用ライブラリや外部のコンパイラーは不要です。[公開例の43条件](docs/faults.ja.md)も同じコンパイラーで実行できます。

**Bled-core を展開した方へ**　Windows では `.\bin\bledc-core.exe selftest`、Linux では `./bin/bledc-core selftest` で起動を確認し、[Bledだけで実行ファイルを作る手順](docs/core.ja.md)へ進んでください。OS接続用のライブラリと編集用のBledソースが付属しています。

研究版です。契約、流れ、全体契約と4枚の図から BLEX 3 を生成し、ローカルで模擬実行します。ビルドと実行に Python は要りません。従来の Bled と併存し、承認済みの配布先には書き込みません。

## コンパイラーと値処理を直接生成する版から始める

展開先の `bin` に `bledc-words.exe` または `bledc-words` がある場合は、[専用コンパイラーの使い方](docs/words.ja.md)を参照してください。コンパイラー自身と値や演算を扱う部分を、ともにBledから機械語にして再構築できます。

## リンク版から始める

展開先の `bin` に `bledc-link.exe` または `bledc-link` がある場合は、[オブジェクトの生成と結合](docs/linked.ja.md) の例を使います。コンパイラー自身と模擬サービスを直接 x86-64 に翻訳し、付属の静的ライブラリと結合できます。

## 単体版から始める

[単体版の手順](docs/single.ja.md) では Windows x64 と Linux x86-64 のどちらでも `bledc-one` 一つで編集、照合、模擬実行ができます。展開先で次を試します。Linux では `.\bin\bledc-one.exe` を `./bin/bledc-one` に読み替えます。

~~~powershell
.\bin\bledc-one.exe selftest
.\bin\bledc-one.exe new shop.bled --run
.\bin\bledc-one.exe standalone mock shop.bled --out shop-src
~~~

`shop-src` は C17 プロジェクトです。実行ファイルを作るには CMake と C17 コンパイラーが必要です。配布ソースからコンパイラーを初めて構築する際も `cmake -S native/single -B build-one` で C17 の経路を選べます。以降の節で `bledc-direct`、`bledvm`、`bledc` を使う場合はそれぞれ対応する配布版を用意してください。

## Linux x86-64 でコンパイラーとサービスを再構築する

[専用の手順と上限](docs/linux.ja.md)を確認し、展開した配布版の直下で実行します。生成した実行ファイルと同じ場所に `libbledvalues1.so` が必要です。

```sh
./bin/bledc-direct direct linux64 tool --source-dir src --out next
chmod u+x next/bled-app
cmp bin/bledc-direct next/bled-app
./next/bled-app direct linux64 mock examples/notes.bled --out notes-app
chmod u+x notes-app/bled-app
./notes-app/bled-app --cases tests/notes.cases.json
```

## コンパイラー自身とサービスを Windows x64 に直接コンパイルする

```powershell
.\bin\bledc-direct.exe direct tool --source-dir src --out next
.\next\bled-app.exe direct tool --source-dir src --compare next
.\next\bled-app.exe direct mock examples\notes.bled --out notes-app
.\notes-app\bled-app.exe --cases tests\notes.cases.json
```

Bled が関数と分岐の機械語を生成します。実行には出力先に同梱する `BledValues-1.dll` が必要です。配布版からの再構築には C++ コンパイラーや VM は不要です。[詳細と制限](docs/direct.ja.md)を参照してください。

## Windows x64 で整数計算を直接コンパイルする

```powershell
.\bin\bledc.exe program win64 tests\invoice.blib invoice --out bill
.\bin\bledc.exe program win64 tests\invoice.blib invoice --compare bill
.\bill\program.exe 120 3 10
```

この計算例は小計360、税36、合計396を返します。対象は外部機能を使わない32ビット整数関数です。既存のフォルダー名は使えません。[出力形式と上限](docs/objects.ja.md)も参照してください。

## ブラウザーで開ける計算例を作る

```powershell
.\bin\bledc.exe program wasm32 tests\invoice.blib invoice --example 120,3,10 --labels subtotal,tax,total --out bill-web
```

`bill-web\index.html` はオフラインで開けます。[WebAssembly 出力の手順](docs/wasm-output.ja.md)には、モジュールだけを組み込む例もあります。計算は32ビットで折り返します。

## Linux x86-64 で実行する計算プログラムを作る

Windows 側で次を実行して、生成された `bill-linux` を Linux に置きます。Linux 側では `chmod +x bill-linux/program` の後に `./bill-linux/program 120 3 10` を実行します。Bled 本体を Linux 側にインストールする必要はありません。

```powershell
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --out bill-linux
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --compare bill-linux
```

[計算の出力と制限](docs/objects.ja.md) · [文字コードと改行の点検](docs/source-text.ja.md)

## まず動作確認

配布フォルダーで次のコマンドを実行します。既存のファイルを変更しません。

```powershell
.\bin\bledc.exe help --lang ja
.\bin\bledc.exe doctor --root . --lang ja
.\bin\bledc.exe demo --no-db --lang ja
.\bin\bledc.exe demo --no-db --example tickets --lang ja
.\bin\bledc.exe explain F34 --lang ja
```

`doctor` は内蔵データと模擬実行を確認します。`--root .` で配布フォルダーの原文を照合し、ソースから再生成したコンパイラ像を `bin/bledc.bto` と比較します。これで検査できるのは配布物の内部整合性です。配布元の証明や承認は含みません。

`demo` は `examples` と `tests` の公開見本を読み、BLEX、束、模擬実行の記録を照合します。ほかのフォルダーから使うときは `--root 配布先` も指定します。`explain list --lang ja` は規則の一覧です。旧版が複数の検査に使う番号には、詳細行を読むための説明を加えました。掲載した全規則をこの版で検査するわけではありません。`--json` と `--lang ja` は `doctor`、`demo`、`explain`、`scan` に使えます。ヘルプは日本語表示もでき、通常のエラー詳細は英語です。

[単独の実行ファイルを作る](docs/native.ja.md) · [Bled による検査・リンク・仮想実行](docs/tool-image.ja.md) · [変更による検査](docs/conform.ja.md) · [模擬DBの返答](docs/devdb.ja.md) · [データベースの検査条件と経路](docs/guard.ja.md) · [見本からの作成・個別試験](docs/samples.ja.md) · [公開前の点検とパターンの試験](docs/scan.ja.md) · [試験の作成・記録・比較](docs/measure.ja.md)

## 1ファイルから始める

配布フォルダーから、まだない名前で作ります。模擬リクエストの結果は最初のコマンドで確認できます。

```powershell
.\bin\bledc.exe new store.bled --resource products --run
.\bin\bledc.exe check store.bled
.\bin\bledc.exe compile store.bled --out store-out
.\bin\bledc.exe compare store.bled store-out
```

[サービスの書き方とJSONとの交換](docs/services.ja.md)に沿って編集できます。`examples/notes.bled` と `examples/tickets.bled` は実際にコンパイルできる見本です。

## コンパイルしたサービスを持ち出す

```powershell
.\bin\bledc.exe compile examples\notes.bled --mock notes.bto
.\bin\bledc.exe compare examples\notes.bled --mock notes.bto
.\bin\bledvm.exe notes.bto --cases tests\notes.cases.json
```

[単独の模擬実行](docs/mock.ja.md)には `bledvm.exe` と自分で作成した `.bto` と指定した入力だけを使います。模擬 DB は `--db` で渡します。データベースへの接続も、配布物への署名も行いません。

## 配布フォルダーで試す

Windows x64 の PowerShell で配布フォルダーを開きます。結果を置く `shop` と `shop-out` は新しい名前にしてください。

```powershell
.\bin\bledc.exe selftest
.\bin\bledc.exe new shop --run
.\bin\bledc.exe check shop
.\bin\bledc.exe compile shop --out shop-out
.\bin\bledc.exe compare shop shop-out
.\bin\bledc.exe paths shop
.\bin\bledc.exe run shop --method GET --path /items
```

最初の実行では HTTP 200 と2件のデータが返ります。`shop/dev.db.json` で模擬応答を変更できます。`new shop --resource products --run` なら `/products` になります。`shop-out` の操作、共有ライブラリ、名前表、束、目録はすべて未署名です。`compare` は元の入力から作り直して全ファイルの名前と内容を照合します。

```powershell
.\bin\bledc.exe figures check examples\notes
.\bin\bledc.exe replay examples\notes --cases tests\notes.cases.json
.\bin\bledc.exe replay examples\tickets --cases tests\tickets.cases.json
.\bin\bledc.exe licenses
```

`run` と `replay` はプロジェクトの入力から毎回コンパイルします。実 DB、ネットワーク、鍵は使いません。`--trace` には模擬引数が含まれるので、架空データでのみ使用してください。`inspect` はファイル構造を検査します。`paths PROJECT FILE.blex` は経路の照合後に再生成との一致を要求します。どちらも実行許可や署名を与えません。

## 変更の影響を調べる

```powershell
.\bin\bledc.exe graph examples\notes
.\bin\bledc.exe graph --source-dir src
.\bin\bledc.exe lib plan
.\bin\bledc.exe ingest list
```

`graph --input FILE.json` には `{"app":["lib"],"lib":[]}` のように依存先を書くと、依存順と循環を調べられます。`impact OLD_PROJECT NEW_PROJECT` は両方を検査して、操作、経路、テーブル、後続の読取り、図と束の変化を返します。表と式から推定するため、運用中の全影響を保証するものではありません。

- [共有手続きの定義、検査、必要な部分だけをリンクする方法](docs/library.ja.md)
- [1バイトの入力を扱う16関数を選んで使う](docs/bytes.ja.md)
- [文字と整数を扱う31関数を使い、入力ごとの結果表を作る](docs/units.ja.md)
- [WebAssembly の整数関数を Bled に変換する](docs/wasm.ja.md)
- [他言語の断片、文法の作成、読みやすい形式と流れの交換](docs/grammars.ja.md)

## コンパイラ自体を Bled で再構築する

`src/*.bled` はコンパイラ実装用の新しい言語拡張です。利用者の契約と図には従来の JSON と `service 1;` が使えます。次の操作には配布物の実行器とコンパイラ像だけを使います。入力は信用できるソースに限定してください。BTO1 ツールにはファイルを読み、新規作成する権限があります。

```powershell
.\bin\bledvm.exe bin\bledc.bto build-tool --source-dir src --out next.bto
.\bin\bledvm.exe --check next.bto
.\bin\bledvm.exe next.bto selftest
.\bin\bledvm.exe next.bto build-tool --source-dir src --out again.bto
(Get-FileHash next.bto).Hash -eq (Get-FileHash again.bto).Hash
```

最後が `True` になります。変更後のツールを使うには `.\bin\bledvm.exe next.bto check shop` のように指定します。`bledc.exe` は C++20 を経て同じソースから先に機械語にした版です。この標準版の初回構築、ホスト機能の変更、OS ごとの VM 作成には C++20 が必要です。

文法や手続きも編集した場合は配布フォルダーのコピーを使い、`--data-dir .` を指定します。

```powershell
.\bin\bledvm.exe bin\bledc.bto build-tool --source-dir src --data-dir . --out custom.bto
.\bin\bledvm.exe custom.bto ingest list
```

`src/embedded.bled` の `embed assets;` は [Bled の組み込み処理](src/resource.bled) を実行します。`library`、`schemas`、`licenses` の原文を UTF-8 として読み、改行 CRLF を LF に揃えます。1ファイル1 MiB、合計4 MiBまでです。指定を省くと実行中のコンパイラの原文を継承します。再構築時も権利表示を残してください。研究版の版をまたぐ場合は実行器と像を一緒に更新します。

## ソースツリーで一から構築する

Bled のルートで CMake 3.20 以降と C++20、C17 のコンパイラを使います。Windows では Visual Studio 2022 の C++ ビルドツールで試験しました。

```powershell
cmake -S native -B out -DCMAKE_BUILD_TYPE=Release
cmake --build out --config Release --parallel 2
ctest --test-dir out -C Release --output-on-failure
cmake --install out --config Release --prefix dist
```

`dist` が配布フォルダーになります。ソースツリーでは既存の JSON スキーマ4件と Bled の LICENSE、NOTICE、公開見本を参照します。ビルドで出力済みの BLEX を読み込むことはありません。

## 現在の範囲

- 対象はログインとロールを使う HTTP の読み書きの一部です。未対応の入力は拒否します。各入力の上限は32 MiB、記号経路はループを0回と1回に限定します。未見の任意のプログラムに対する等価性の証明はありません。
- 実 DB 防御、署名、承認、公開サーバー、旧版の全取り込み機能や全操作は移行の途中です。従来の配布経路と独立検査は残しています。現時点で本番の代替手段として使用しないでください。
- `bledc --help` は現在の操作一覧を表示します。エラーは原則終了コード2、模擬機械の異常停止は3です。
