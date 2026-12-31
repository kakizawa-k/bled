# 1つのソースでサービスを書く

[English](services.md) · [使い始める](../README.ja.md)

`service 1;` で始まる UTF-8 の `.bled` は、操作の契約、流れ、式番号、サービス全体の定義と図をまとめる研究版の形式です。ツール言語の `fn main(args)` とは別の入力です。サービスに外のファイルを読む命令、ツール関数、マクロはありません。

## 1操作を試す

配布フォルダーで、まだ存在しない出力名を指定します。

```powershell
.\bin\bledc.exe new store.bled --resource products --run
.\bin\bledc.exe check store.bled
.\bin\bledc.exe compile store.bled --out store-out
.\bin\bledc.exe compare store.bled store-out
.\bin\bledc.exe paths store.bled
```

最初のコマンドはログインを前提とする `GET /products` を生成し、一時的な模擬応答で試します。流れの主な部分は次の通りです。

```text
main {
  set user = ctx();
  set rows = rows("list_products", [ga($user, "tenant_id")], ["text", "text"]);
  end "ok", dict([[c("items"), $rows]]);
}
```

`$user` と `$rows` はローカルの値、`c("items")` は文字定数です。SQL は契約の式 `list_products` に記述します。流れには式の名前と引数、返る列の型を書きます。出力形式、分岐、監査、権限と図の検査は JSON の場合と共通です。`--run` の模擬データは定義に保存しません。同じ条件でもう一度試すには、次の例を使います。

```powershell
.\bin\bledc.exe new store-data --resource products
.\bin\bledc.exe run store.bled --request store-data\request.json --db store-data\dev.db.json
```

## 2番目の操作を追加する

`bledc operation recent store.bled --out both --run` で同じテナントの最近の商品を取得する操作を追加し、新しいプロジェクトで試します。一般の操作は [操作の追加・差し替えと試験](editing.ja.md) に従い、1操作のファイルを編集し、既存のサービスに統合できます。

## 既存の定義を交換する

```powershell
.\bin\bledc.exe source export examples\notes --out my-notes.bled
.\bin\bledc.exe compile my-notes.bled --out notes-out
.\bin\bledc.exe compare examples\notes notes-out
.\bin\bledc.exe source import my-notes.bled --out restored-notes
.\bin\bledc.exe compare restored-notes notes-out
.\bin\bledc.exe replay examples\tickets.bled --cases tests\tickets.cases.json
```

`source export` は検査後に再読込して定義と図を突き合わせます。`source import` は新規のフォルダーに戻して再コンパイルし、束、目録、図を照合します。空白、注釈、元の JSON の記述順は復元されません。要求、模擬 DB、実行用のファイル、署名は対象外です。SQL、注釈欄など定義自体のデータは残ります。機密の自動削除は行いません。

## 記述の決まり

- 先頭行に続いて `operation op_0000000001 { contract { … } numbers {…}; flow { … } }` の形で操作を並べます。`numbers` は省略時に既定の式番号が使われます。続いて `world {…};` と `figure 名前 {…};` を書きます。図の更新は JSON プロジェクトで `figures emit` を使います。
- 契約や流れの通常の欄は `欄名 JSON;` とします。`//` で行末まで注釈にできます。JSON 値の中は厳密な JSON を使います。記号を含む名前は JSON の文字列で書けます。
- 流れは `main { … }` と `procs { proc 名前(引数) { … } }` に分けます。式は `呼出し(…)`、`$ローカル名`、配列、JSON 値を使います。`if 条件 { … } else { … };`、`for 名前 in 式 { … };` も末尾に `;` が必要です。追加情報はステップの末尾、または手続きの本体の直前に `with {…}` と書きます。
- ソースは16 MiB、操作数は4,096、段の合計は100,000、ブロックの深さは48、式の深さは64までです。後段には別の制限があります。出力は未署名の候補です。

[読込み処理](../src/service_read.bled) · [書出し処理](../src/service_write.bled) · [最初の操作の生成](../src/new.bled)
