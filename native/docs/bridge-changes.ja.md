# ひとつの定義でチケットを作り、変更の影響を調べる

[English](bridge-changes.md) · [5分野を試す](bridge.ja.md) · [従来のチケット管理](desk.ja.md)

以下は開発キットの `bin` がある場所から実行します。Windowsの `bledc` は `.\bin\bledc.exe`、Linuxでは `./bin/bledc` です。展開後のLinuxで必要なら `chmod +x bin/bledc bin/bled-dev` を実行します。どの例も合成データ専用です。新しい出力先を使ってください。

## 優先度を増やす

~~~text
bledc desk model --out Definitions
bledc desk edit Definitions/desk.json --patch Definitions/add.json
bledc desk edit Definitions/desk.json --patch Definitions/add.json --out Next.json
bledc desk edit Definitions/desk.json --patch Definitions/add.json --compare Next.json
bledc desk win64 --model Next.json --out Window
bledc desk win64 --model Next.json --compare Window
~~~

Linuxでは `win64` を `linux64` にします。`--compare` は起動前のフォルダーの照合に使います。`Window/preview.html` は見本です。チケットの件名を押して詳細を開けます。見本への入力は保存されません。

実際に操作する場合は `Window` に移動し、Windowsでは `.\bled-desk.exe check` と `.\bled-desk.exe` を順に実行します。Linuxでは `chmod +x bled-desk` の後、`./bled-desk check` と `./bled-desk` を実行します。サーバーが起動したら同じ端末で [問い合わせ窓口](http://127.0.0.1:8787/) を開きます。停止は Ctrl+C です。

1. 「計画対応」を選んで架空のチケットを追加します。「着手する」を押して「対応中」にします。
2. サーバーを止め、同じ場所で再起動します。ページを再読み込みして状態を確認します。`tickets.sqlite` は起動したフォルダーに残ります。
3. 元の3段階版も比較できます。`bledc desk win64 --model Definitions/desk.json --out Original` をキットから実行します。各アプリは別のフォルダーで、1つずつ起動します。
4. `bledc desk edit Next.json --patch Definitions/freeze.json --out Fixed.json` で「再開する」を無効化できます。`--model Fixed.json` から新しいアプリを作ると、画面、API仕様、検査、SQLiteへの書き込みで同じ制限が働きます。

### 生成物の読み方

- `model.json` の `priorities` が値1から順に3～6個のラベルを定義します。`actions` は着手、完了、再開です。再開だけは `null` で無効化できます。ホスト、テナント、権限、SQL文、遷移先は変更できません。
- `openapi.json` は実際のJSON APIをOpenAPI 3.1の形で記述します。`contracts/` は従来の論理的な契約で、入力を複数箇所に分けています。実際のJSON入力は `title`、`text`、整数 `priority` の3項目です。状態変更は `revision` だけを受け取ります。`actions.json` は許可された遷移、`inputs.json` は各入力の受理・拒否を確認する例です。
- `check` は実SQLiteのメモリーDB上で生成した入力例、フォームの復号とヘッダー、旧画面、範囲外、競合、監査失敗時の取り消し、別テナントの状態を確認します。新しい4段階版は `model_inputs` が31、`writes` と `audits` が各4です。再開禁止なら各3です。通信は行いません。
- 画面用のHTML生成、フォームの解析、JSON API、ビルドと試験はBledで動きます。新しい画面はJavaScriptを使いません。同じオリジンを示す `Origin` と `Sec-Fetch-Site` を送信できる最近のブラウザーを使います。従来の `desk win64 --out Desk` も残しています。
- 本文はUTF-8、全体で最大4,096バイトです。送信形式によって長さが変わります。件名は100文字、本文は1,000文字かつ2,048バイト以内です。空白だけの文字列は使えません。JSON APIでは整数を10進数字で送ります。OpenAPIだけで入力検査のすべてを再現できるわけではありません。

最初の `desk edit` は結果のプレビューです。`--out` は元を残したまま別ファイルへ書きます。`base` は正規化した元定義のSHA-256、`revision` は元の版です。古い変更案、定義の取り違え、未知の対象を拒否します。指定できる `target` は `priorities/append`、`title`、`actions/start`、`actions/close`、`actions/reopen` です。識別値には承認権限はありません。本人だけが書き込める場所で使い、他の版のDBをコピーしないでください。対応する構成ごとにDB形式を確認し、既存DBの移行は行いません。

## 関数を変えたときに試験を選ぶ

~~~text
bledc bridge focus-sample --out Edits
bledc bridge focus Edits/before.json Edits/renamed.json --out Rename.json
bledc bridge focus Edits/before.json Edits/changed.json --out Differences.json
bledc bridge focus Edits/before.json Edits/changed.json --selected-only --out Quick.json
bledc bridge focus Edits/before.json Edits/reviewed.json --out Updated.json
bledc bridge focus Edits/before.json Edits/uncertain.json --out All.json
~~~

`changed.json` を使う2つのコマンドは意図的に失敗し、結果を保存して終了値1を返します。エラーで中断する環境では各行を個別に実行します。

| 変更 | 選択件数 | 全8件と照合した結果 |
| --- | ---: | --- |
| `renamed` | 0 | 関数名、変数名と格納場所の変更。出力差なし |
| `changed` | 4 | 送料の境界が5,000円から5,500円に移動。送料と請求総額で2件失敗、見逃し0件 |
| `reviewed` | 4 | 新しい料金規則に合わせた期待値の例。8件とも一致 |
| `uncertain` | 8 | 依存の把握が不十分な場合の全件実行 |

`bled.focus/1` は最大256 KiBです。`nodes` に最大16個の関数、`tests` に最大128件の試験を入れます。関数は `language`、表示用の `file`、埋め込んだ `source`、入力を受け取る関数の識別子の列 `from` を持ちます。ファイル名を読み込み先として使いません。`source` は対応する整数関数の文字列か、`language` が `plan` なら編集済みの共通表現です。制限は[変換の手順](bridge.ja.md)と共通です。外部のコンパイラーもサービスも起動しません。

`from` が空の関数に同じ試験入力を渡し、以降は指定順に先行する関数の戻り値を並べて渡します。例ではRustの値引き計算の後にJavaScriptの送料計算を置き、Bledの請求総額が両方を参照します。1試験内で同じ関数を複数箇所から参照すると、その試験の計算済みの値を再利用します。整数の範囲外や表明の失敗は後続に伝わります。循環、入力の個数が合わない接続、存在しない関数、未対応構文は終了値2で止まります。

- 識別子を維持したまま、関数名とファイルを変えられます。変数名は宣言順に対応付けます。式、数値、引数の順番、分岐、受け取る処理の識別値と並びを比較します。言語一般での意味の同一性は証明しません。
- `context` が変わったとき、`coverage` が `unknown` のとき、試験が削除されたときは残る試験をすべて実行します。試験の削除は検証済みとして扱いません。宣言されていない外部の処理を自動探索する機能はありません。
- 通常は変更前、選択した試験、変更後全件の3つを実行します。変更前の失敗も再選択します。`audit.missed` は見逃した試験、`inconsistent` は選択結果と全件実行の不一致です。過去の選択を確認する場合は `--compare` で保存結果と再照合できます。
- `--selected-only` は選んだ分だけ実行し、検証済みを表す `verified` は常に偽です。変更前の失敗も調べません。変更のない部分の失敗は見逃す可能性があります。配布の全件検査は省略しません。実行ごとのBTO1の上限は1回50,000、コマンド全体10,000,000ステップです。ステップ数に変換・コンパイル時間は含みません。

## 設計の参考

[BloodScript](https://github.com/rbaljinder/BloodScript/blob/a85488a1051960008a8473eb04d87acd52114a0e/README.md) の画面・ルールの定義、[Brindle](https://github.com/Manzoor231/brindle/blob/85c5bbee0c230df7c5db84431288efa5a477d118/README.md) の入力検査と仕様・編集対象の確認、[Bloodの関数識別実験](https://github.com/typesend/blood/blob/fcaa1f983f6b555cc6c7bf3b99772725eb1c11b0/.github/README.md) の改名追跡、[bloodtest](https://github.com/steveyackey/bloodtest/blob/afb25194ff091a139b91d52bce9032b68ffb2e48/README.md) の依存関係による再試験を参考にしました。実装はBledです。
