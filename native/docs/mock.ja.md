# 作成したサービスを別の場所で試す

[English](mock.md) · [HTTP ファイルの入力](http.ja.md) · [サービスの書き方](services.ja.md) · [コンパイラーの使い方](../README.ja.md)

コンパイラーが手元にあるうちに、自分で確認したサービス定義から模擬実行用のプログラムを作ります。作成後は Windows x64 版の `bledvm.exe` と生成した `.bto` だけで、メソッドやパスを指定できます。配布フォルダーで、まだ使っていない出力名を選びます。

```powershell
.\bin\bledc.exe compile examples\notes.bled --mock notes.bto
.\bin\bledc.exe compare examples\notes.bled --mock notes.bto
.\bin\bledvm.exe --check notes.bto
.\bin\bledvm.exe notes.bto --manifest
.\bin\bledvm.exe notes.bto --method GET --path /notes
.\bin\bledvm.exe notes.bto --cases tests\notes.cases.json
```

最後の操作は18要求、189,233命令、模擬 DB 呼び出し40回になります。`tickets.bled` と `tickets.cases.json` も同じように使えます。元の JSON プロジェクトを指定する場合は `examples\notes.bled` の位置にフォルダーを指定します。

## 実行に必要なもの

- 模擬実行用のファイルは信頼できるソースから手元で生成します。BTO1 はツールを実行できる形式です。VM の `--check` は形式や命令、スタックを検査します。作者の確認や実行許可は別に必要です。任意の外部 BTO1 を開くためのサンドボックスではありません。
- 1件の要求を渡す場合は `--request request.json`、必要なら `--db mock.json` も付けます。要求の代わりに `--method` と `--path` を使えます。両方省略すると最初の操作のメソッドとパスが選ばれます。指定していない `dev.db.json` は読みません。既定の模擬応答だけでは想定した状態にならない場合は応答の見本を指定します。
- 複数の要求をまとめた `--cases FILE` には公開見本のように `request`、任意の `db`、期待値を含む配列を渡します。1〜4,096件です。個別指定用のオプションとは併用できません。`id` を明記したケースはその操作を直接選ぶため、経路の振り分けを試すときは省きます。
- `--fuel N` は要求ごとに0〜30,000,000命令、既定は上限です。1件の実行で異常停止すると終了コード3になり、`stop` に停止番号が出ます。入力エラーや期待値との不一致は終了コード2です。`--trace` は引数の内容を含みます。合成したデータだけに使います。
- `--manifest` は再構成後に操作、経路数、各指紋を表示します。`approved` は常に偽です。`--licenses` で権利表示とライセンスを読めます。配布する場合は同梱の `licenses` も一緒に保ちます。

## 生成と照合

```powershell
.\bin\bledc.exe compile examples\notes.bled --mock linked.bled
.\bin\bledc.exe build-tool linked.bled --out linked.bto
.\bin\bledc.exe compare examples\notes.bled --mock linked.bto
```

`linked.bled` は処理を実行するための Bled のツール用ソースです。契約や処理の流れを編集するときは、元のサービス定義を変更してから再生成してください。同じ版で `.bto` に直接出力する経路と、`build-tool` を経由する経路は同じバイト列になります。`compare` はサービスから再コンパイルして指定したファイルを先頭から比較します。配布時は使用する版をそろえてください。

コンパイル時に契約、フロー、図、式番号、記号経路、BLEX の検査を実行します。1ファイルにまとめる部分は BLEX 本体、共有ライブラリ、操作名、経路、式名と番号、引数数、指紋、実行に使う Bled の関数です。元のフォルダーのパス、SQL の原文、開発用 DB や試験要求は追加しません。応答文や操作内の定数は BLEX に含まれ得ます。機密情報を入れず、配布前に見直します。

全操作の BLEX 合計は896 KiB、格納用 JSON は2 MiBまでです。起動時に内容と指紋、共有手続きの入出力、各命令を検査し、束、経路、許可表を組み直します。信頼の判断には従来の署名・承認を使います。実 DB、ネットワーク待受、配布用の保管先はこの形式の対象外です。
