# 契約と流れを移行前に調べる

[English](migration-review.md) · [操作単位の検査](commands.ja.md) · [目次](../README.ja.md)

旧版の操作ごとのJSONを持っている場合に使います。フォルダー全体を事前に翻訳する必要はありません。同じ操作、同じ版の2つのファイルを指定してください。

~~~text
bledc flow review op_0000000a01.contract.json op_0000000a01.flow.json --lang ja
bledc explain N02x --lang ja
~~~

`findings` の各項目に、規則番号 `type`、場所 `at`、従来版の修正区分 `fix` が入ります。配列の番号は0から始まります。`main[4].then[0]` は本体の5番目の段から条件が成立する側に進んだ最初の段です。`rules` には表示言語の説明と修正の手がかりがあります。問題の箇所を調べる際は元のファイルを開いてください。式の引数やSQL本文を報告用のJSONに転載しません。

| 区分 | 判断 |
|---|---|
| `auto` | 従来版が機械的な修正候補を特定できる形です。書き換えは行いません。 |
| `ask` | 入力や処理の目的を確認して決めます。 |
| `redo` | 条件の両側が空です。元の処理で訳し残した部分を見直します。 |
| `inspect` | 契約や流れの整合性の確認事項です。 |

`normal_check` は通常の `flow check` が通るかどうかを表し、`first_error` は最初に止まる規則の番号です。番号で分類できないエラーは `other` です。診断の出力は承認、署名、BLEXの発行、データの更新のどれも行いません。終了値0は通常の検査が通り移行上の指摘もない場合、1は指摘あり、または通常検査で拒否された場合、2は引数や読み取り、形式などの問題で調査を完了できない場合です。

## 範囲

移行の手がかりを得るための構造の検査です。書き込みの件数を調べる条件、監査、宣言した門と入力、失敗を捕捉する処理、空の行の取り扱いなどを調べます。手続きの呼び出しをまたぐ値の関係、ループのすべての反復、例外の経路を再現する保証はありません。通常のBLEXの発行条件や、記号経路の照合条件に変更はありません。例えば `operator` の範囲を事前に調べられても、専用版のHTTP実行では `login` と `role` に制限されます。

## 図の出力を照合する

~~~text
bledc figures emit shop --out next
bledc figures check --figures next shop/op_0000000001.contract.json
bledc figures emit shop --compare next
bledc measure figures --out evidence.json
bledc measure figures --compare evidence.json
~~~

`shop` は `bledc new shop` で作ったディレクトリです。操作を追加した場合は検査時に契約ファイルをすべて指定します。`emit` は4枚の図と `world.json` を新しい場所に生成します。`--compare` は現在の入力から再計算し、ファイル名、個数、全バイトを比較します。編集済みのディレクトリを上書きしません。`measure figures` は専用の見本で確認者、注記、順序、重複や参照の処理を試します。

内容の確認と過去の判定の維持は区別します。値の変更がなければ確認者や注記を保持し、値が変わった場合は注記だけを引き継ぎ、値の出所を取り直します。以前の版が持つ同じフォルダー内での更新、書き込みロック、複数ファイルの巻き戻しは未移植です。入出力エラーの際に作成途中の新しいディレクトリが残る場合があります。

`advisory_operator` は運営者の門を含む場合に真です。公開されている `common.json` には `operator` の定義がないため、`S33` は専用版が移行の参考として追加で示すものです。元の設定と同じ診断としては数えていません。

## 20件の公開例と67件の変更を比較する

~~~text
bledc measure review examples/notes.bled examples/tickets.bled --out cases.json
bledc measure review examples/notes.bled examples/tickets.bled --compare cases.json
~~~

標準の見本から一時的なコピーを作り、宣言、行数の監査、例外、権限、未到達の段などを変更して検査します。`stock_matches` で従来の公開設定における比較対象規則との一致数を、`with_advisory_matches` で運営者の追加規則を含めた一致数を示します。`operator-mismatch` と `operator-other` の2件だけは標準設定に現れない指摘を期待するため、`stock_identical` は偽です。判定対象は選んだSとFの規則と継承診断であり、表示文の一致や旧版のすべての検査を網羅する試験ではありません。
