# BSL1 の内容と公開署名を照合する

[English](public.md) · [Bled の配布方法](../README.ja.md) · [実行用の表](guard.ja.md)

ここで扱うのは、従来の Bled が署名の対象にするデータの再生成と、公開済みの Ed25519 署名の検査です。秘密鍵の取扱い、鍵の生成、署名の発行、保管先全体の検査、実行の承認には対応していません。すべての結果に `approved: false` と `store_checked: false` を含めています。

## 内容を生成して比較する

```powershell
.\bin\bledc.exe compile examples\notes --out notes-build
.\bin\bledc.exe seal payload examples\notes --candidate notes-build --version 12 --floor 8 --out review.bsl1
.\bin\bledc.exe seal inspect review.bsl1
.\bin\bledc.exe seal compare examples\notes review.bsl1 --candidate notes-build --version 12 --floor 8 --minimum 10
```

`payload` は 120バイトの未署名データを新しいファイルに書きます。入力は、検査して再コンパイルしたプロジェクトです。`--candidate` を付けると、指定した未署名の出力フォルダーを再生成した内容と照合します。`compare` は指定した版番号・最低版を含め、再生成した120バイト全体を比較します。

- `--version` と `--floor` は0から18,446,744,073,709,551,615までの10進数で、先頭の余分な0は省きます。最低版が版番号を超えると拒否します。JSONには桁落ちを避けるため文字列として出力します。
- `--minimum` は比較する側が指定する版番号の下限です。省略すると0です。下限の設定と署名の正当性は別々に検査する必要があります。
- `inspect` は120バイトのデータまたは184バイトの BSL1 レコードの構造を読みます。後ろの64バイトが存在すると `has_signature_field` が真になります。署名の有効性は検査しないため、`signature_checked` は偽です。これらを承認の根拠にはできません。

| 先頭からの位置 | 長さ | 内容 |
|---:|---:|---|
| 0 | 4 | BSL1 |
| 4 | 8 | 版番号 |
| 12 | 8 | 最低版 |
| 20 | 32 | 配布用の束の SHA-256 |
| 52 | 32 | 共有ライブラリの SHA-256 |
| 84 | 32 | 式の SQL と引数名の SHA-256 |
| 116 | 4 | 操作の数 |

整数は上位バイトから並べます。式の指紋では操作番号、式のキーの順に走査し、元の文字列配列と引数名を使って従来版の JSON の空白も再現します。

## 本文と分離した署名だけを検査する

```powershell
.\bin\bledc.exe seal signature public.bin message.bin signature.bin
```

指定された公開情報だけを読みます。公開鍵32バイト、メッセージ0〜1,048,576バイト、署名64バイトをそのままのバイト列で与えます。対象は Ed25519 です。PEM、16進文字列、Ed25519ctx、Ed25519ph には対応していません。署名とメッセージが一致すれば終了コード0、一致しなければ1、ファイルや引数の誤りは2です。公開鍵の出所・信頼性やファイル群の整合性は別途確認が必要です。

既存の `seal/ed25519_ref.py` の検証部分を移した研究実装です。[RFC 8032 §5.1.7](https://www.rfc-editor.org/rfc/rfc8032#section-5.1.7) に基づき、公開鍵には単位元を除く主部分群の条件も課しています。ハッシュの処理は [FIPS 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) の SHA-512 に従います。[公開試験例](../tests/public-vectors.json) は [RFC 8032 §7.1](https://www.rfc-editor.org/rfc/rfc8032#section-7.1) の公開鍵・本文・署名だけです。内部処理は入力によって実行時間が異なるため、秘密情報を入力しないでください。第三者の監査は未実施です。従来の独立した検査と配布工程を維持してください。
