# 未署名のサービスを構築して照合する

[English](store.md) · [案内](../README.ja.md) · [公開署名の読取り](public.ja.md)

`build` はソースから1つのサービスを再構築し、操作と契約の対応を手元で調べるコマンドです。作成には新しいフォルダーを使います。入力は `service 1;` で始まる Bled ソースまたは契約・流れと全体図があるフォルダーです。標準版の例を示します。小型版では `bledc` を `bledc-direct` に置き換えます。

~~~sh
bledc new catalog.bled --resource catalog
bledc build catalog.bled --out reviewed
bledc build catalog.bled --compare reviewed
bledc source import catalog.bled --out editable
bledc build editable --compare reviewed
~~~

`--compare` は入力から11ファイルを再生成し、ファイル名、長さ、全バイトを確認します。差異や不足があるとき、または余分なファイルがあるときは失敗します。ファイルが増減しないローカル環境で実行してください。出力途中で書込みが失敗した場合はその一式を使わず、新しい出力先で再実行します。`candidate.json` を最後に書き込み、出力後にも照合します。

| 出力 | 含まれるもの |
|---|---|
| `store.pack.json` | 操作番号の昇順に並べた契約、処理の流れ、式番号、BLEX の16進表現、共有の名前表1組 |
| `lib.blex` | 共有ライブラリ |
| `allow.bin` | 操作ごとの式番号と引数数の許可表。末尾の番兵は `bundle.bin` のみに含める |
| `figures/{org,relation,correlation,dependency}.json` | 要素を種類と識別子の順に並べ直した4枚の図 |
| `figures/world.json` | 全体契約。フォルダーからは元のバイト列を保持し、Bled 入力では `source import` と同じ書式で出力 |
| `bundle.bin` | 経路、実行する操作、許可表を収めた束 |
| `manifest.json` | 未適用の経路・式番号・検査結果 |
| `candidate.json` | 操作数と他10ファイルのサイズ・SHA-256。承認・署名を表す値は常に偽 |

## 公開旧版とデータだけを突き合わせる

~~~sh
bledc build editable --against previous
~~~

ローカルの `previous` に従来の `bled build` が作った一式があるときに使います。上の表の最初の5行に当たる8ファイルだけを読みます。他のファイルは照合範囲外です。`data_only` が真、`files_checked` が8であることを確認してください。`world.json` は空白・改行も比較するため、作成に使った元の入力フォルダーを指定します。

`build` は BLEX の再生成と経路の比較を行い、操作の内容と束のバイト列、許可表を突き合わせます。経路の比較ではループを0回と1回で扱います。全入力の正しさを証明するものではありません。従来の独立した検査一式、承認情報、キャッシュ用の印、署名は作りません。`checker_run` は従来の独立した検査の実行を表し、このコマンドでは常に偽です。承認済みのストアに転用できません。

操作ごとの `.blex` を取り出す用途には従来どおり `compile` と `compare` を使います。`--candidate` を取る他のコマンドが受け付けるのはその形式です。
