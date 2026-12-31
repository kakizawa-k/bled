# 公開例で診断番号を確かめる

[English](rules.md) · [移行前の診断](migration-review.ja.md) · [目次](../README.ja.md)

`bledc measure rules` は公開例の複製を一つずつ変え、どの検査で何番の指摘が出たかを記録します。公開版の notes と tickets をこの順に指定します。6操作と14操作の両方を読み込み、操作の集合と notes の図を組み立て直した値のハッシュを照合します。手元で変更したプロジェクトの点検には通常の `check` や `flow review` を使ってください。

~~~text
bledc measure rules examples/notes.bled examples/tickets.bled --out summary.json
bledc measure rules examples/notes.bled examples/tickets.bled --compare summary.json
bledc measure rules examples/notes.bled examples/tickets.bled --corpus inputs.json
~~~

ソースから使う場合は `examples/notes` と `examples/tickets` のように、実際に展開した場所を指定してください。出力先には未使用のファイル名を使います。オプションは一度に1個までです。`--compare` は改行を含め報告のバイト列を調べます。`--corpus` は109件の変更後のデータを新しいJSONに書き、報告にそのハッシュを追加します。公開例の内容を含むため、共有時は利用条件も確認してください。

## 結果を読む

`bled.rule-exercises/1` の `details` は診断一覧の全132項目です。`planned` は図24、契約35、フロー32、継承16、形式1、共有手続きの名前1の計109件です。名前の照合では名前表の末尾を取り除き、通常の照合関数に渡します。各試験は対象の検査関数を呼びます。独立したコマンドの起動回数ではありません。

| status | 件数 | 確かめたこと |
|---|---:|---|
| primary | 106 | 最初の指摘が狙った番号に一致。`matched` はこの数です。 |
| component | 3 | N03、N05、N12はそれぞれ先にF32、S18、S11で止まります。先行する拒否を確かめ、継承検査だけでも番号を確認します。 |
| advisory | 22 | 87件の移行診断で指摘が出ます。通常の強制検査としては数えません。 |
| supplemental | 1 | S33は試験用の運営権限定義を加えた場合だけです。 |

予定通りなら終了コード0です。内訳が変わると `different` などを記録し、1を返します。入力、比較、オプションの誤りは2です。`satisfied` はこの試験の想定との一致だけを表します。サービスを動かすことも、署名・承認を発行することもありません。旧版との一致や未知の入力への対応は別に検証してください。
