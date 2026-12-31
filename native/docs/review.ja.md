# 操作を確認し、変更を試す

[English](review.md) · [サービスの書き方](services.ja.md) · [起動方法](../README.ja.md)

配布フォルダーで実行します。ここでの `PROJECT` は JSON のフォルダーか `service 1;` 形式の `.bled` です。どの出力にも未使用のパスを指定します。

## 契約から補われる処理を見る

```powershell
.\bin\bledc.exe ir show examples\notes op_0000000a03
.\bin\bledc.exe ir export examples\notes --out before.json
.\bin\bledc.exe ir verify examples\notes.bled before.json
```

削除操作の `main` では `gate` と式の直前の `list_in` に注目します。前者は `authz` が生成した権限判定のどれを使うか、後者は券の役が契約に合うかを示します。許可されない場合の `apperr` に403と文言、許可される場合の後続に `dbwrite` と `audit` の分類と動作があります。実行時には入口で確かめた役が使われます。表示は処理の意味を表し、バイナリの命令列や値の全記録ではありません。

`bled.ir/1` は操作 ID ごとに `main`、`procs`、`authz`、`gates`、成功時の既定以外の `status` を持ちます。`source` は契約・流れ・式番号・共通定義の正規化 JSON、`image` はその操作の BLEX の SHA-256 です。すべての操作を検査してから表示します。比較は JSON の値・型・配列順に対して行い、最初の差の場所を返します。一致は終了値0、差は1、入力異常は2です。中間表現は比較専用です。署名、承認、配布物全体の照合は別の手続きです。記録には式名や定数が残ります。

## 操作だけ編集して模擬実行する

```powershell
.\bin\bledc.exe view extract examples\notes op_0000000a01 --out list.txt
.\bin\bledc.exe view run examples\notes op_0000000a01 list.txt
.\bin\bledc.exe view replay examples\notes op_0000000a01 list.txt --cases tests\notes.cases.json
```

`list.txt` の末尾にある `"items": rows` を `"items": flow.sl(rows, 0, 1)` に変えてから次を実行します。

```powershell
.\bin\bledc.exe view run examples\notes op_0000000a01 list.txt
.\bin\bledc.exe view apply examples\notes op_0000000a01 list.txt --out edited.bled
.\bin\bledc.exe run edited.bled --db examples\notes\dev.db.json
.\bin\bledc.exe ir verify edited.bled before.json
```

模擬データ2件のうち先頭の1件が返り、照合は差を返します。項目名だけを `documents` に変えると契約に違反し、再コンパイルは `F51` で止まります。`view run` の経路は指定した操作を選ぶ必要があります。パスに変数がある場合は `--path /notes/5` のように具体的な値を渡してください。`view replay` は変更を適用したサービス全体の試験です。元のサービスと変更後の全操作をそれぞれ検査し、再生成した BLEX を模擬実行します。`.bled` に模擬応答は保存されません。

## 旧形式のテキストを交換する

```powershell
.\bin\bledc.exe view export examples\notes\op_0000000a01.flow.json --out editable
.\bin\bledc.exe view import editable\flow.py.txt --meta editable\meta.json --out result.flow.json
```

`view export` と `view import` は流れ単体の往復用です。テキストは旧 Bled の Python 風の限定文法です。読み取り時に外部の Python を呼びません。`view apply`、`view run`、`view replay` は元の検査済みサービスの付帯情報を使います。別の `meta.json` は受け取りません。実 DB、鍵、通信は扱いません。`--trace` には呼び出しの引数が残るため架空のデータで試してください。

## 生成した操作を照合する

```powershell
.\bin\bledc.exe compile examples\notes.bled --out notes-out
.\bin\bledc.exe explain paths examples\notes.bled notes-out\op_0000000a01.blex --lang ja
.\bin\bledc.exe explain paths examples\notes.bled notes-out\op_0000000a01.blex --also notes-out\op_0000000a02.blex --json
.\bin\bledc.exe compare examples\notes.bled notes-out
```

`explain paths` は対象の契約と流れを読み直し、操作 ID が一致する BLEX を照合します。経路とその経路内の観測番号は 1 から、`contract.exprs[0]` などの配列位置は 0 から始まります。観測番号はソースの行番号とは別です。最初に違った分岐・入力・権限・式・監査・応答などを表示します。条件や引数の実際の値は表示しません。

終了値 0 はモデル上の経路と全バイトが一致、1 は不一致、2 は入力不正・検査範囲外などで判定不能です。`--also` は `--json` と併用し、最初のファイルを含めて最大128件です。結果は引数順で、1件でも不一致なら終了値 1 です。経路検査はループを0回と1回で調べます。経路が一致した場合も再生成したバイト列と違えば `bytes` と報告します。全ファイルの照合には `compare` を使います。これらのコマンドは承認や署名を行いません。

`explain seal 34 --lang ja` は従来の署名検査が返す番号の説明です。31、33、34、35、36 に対応し、保管ファイルや鍵を開きません。JSON では常に `checked: false` です。
