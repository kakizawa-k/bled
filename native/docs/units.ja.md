# 文字や整数を扱う関数と入力の結果表

[English](units.md) · [定義](../library/units.blib) · [手続きの書き方](library.ja.md) · [出典](../NOTICE)

配布フォルダーから実行します。`units.blib` は別のライブラリです。通常のサービスの共有手続きや BLEX の命令に変更はありません。出力には新しい名前を指定します。

```powershell
.\bin\bledc.exe lib check library\units.blib
.\bin\bledc.exe lib run library\units.blib utf16_high 55357
.\bin\bledc.exe lib run library\units.blib utf8_second 240 159
.\bin\bledc.exe lib run library\units.blib month_days 2 1
.\bin\bledc.exe lib table library\units.blib byte_equal_fold --bits 8,8 --out fold.bin
```

3つの `run` の結果は順に `[1]`、`[1]`、`[29]` です。真偽値は 0 または 1 で表します。`month_days 13 0` は月の範囲外なので `[0]` を返します。

## 指定した範囲を全て調べる

`lib table` の `--bits` に各引数のビット数を指定します。1〜8引数、各幅は正の整数、合計16ビット以内です。結果は1〜8個の符号なし32ビット値で、引数の組ごとに順番に書き込みます。先頭引数が上位ビットに対応し、最後の引数から先に値を変えます。ファイルは見出しを持たず、各値は4バイトのリトルエンディアンです。

`8,8` のときは65,536行です。`byte_equal_fold(65,97)` の結果は、先頭を0バイト目として `4 × (65 × 256 + 97)` バイト目からの4バイトです。標準出力には行数、出力数、合計命令数、ファイルの大きさと SHA-256 が出ます。`--bits 8,1` は512行、`--bits 16` は65,536行です。

- 選んだ関数とその呼び出し先は、整数演算、局所値、分岐、手続きの呼び出しと復帰だけを使用できます。メモリーの読書きや外部操作を含む関数は対象外です。
- コンパイラーは、領域に収まる行数ごとに BLEX のループを生成してから通常の命令検査を行います。先頭、中央、末尾、区切り付近を別の単体呼び出しで再確認します。`--fuel` の既定かつ最大はその再確認も含めて30,000,000命令です。検査の失敗、命令数の超過や異常停止では表を保存しません。
- 次の「試す幅」はこの版の自己試験です。合計16ビット以下の行ではその幅で全列挙します。32ビットの行では境界値と固定した種による入力を使います。`wide_matches_upper` の2入力は元は16ビットずつであり、表で全列挙するのは各8ビットの範囲です。`divide_255` は32ビットの入力のうち下位16ビットを全列挙します。

| 関数 | 試す幅 | 動作・入力条件 |
|---|---|---|
| `utf16_high` | 16 | UTF-16 の上位サロゲート |
| `utf16_low` | 16 | UTF-16 の下位サロゲート |
| `utf16_printable` | 16 | C0、DEL、C1 を除いた UTF-16 の符号単位。サロゲートの半分も入力に含む |
| `wide_separator` | 16 | UTF-16 のスラッシュと逆スラッシュ |
| `wide_ascii_letter` | 16 | UTF-16 の中の ASCII 英字 |
| `wide_matches_upper` | 8 + 8 | 第2引数を ASCII 大文字に限定した大小無視比較 |
| `byte_equal_fold` | 8 + 8 | バイト2個の ASCII 大小無視比較 |
| `drive_pair` | 8 + 8 | ドライブ文字と区切り。コロンと縦棒を認める |
| `json_delimiter` | 8 + 8 | JSON 文書内で区切りを判定 |
| `json_leaf_end` | 8 + 8 | JSON の単一値の終端。別経路で同じ区切りを判定 |
| `utf8_second` | 8 + 8 | UTF-8 先頭と第2バイトの制約。先頭が C2〜F4 以外のときは偽 |
| `utf8_c1_pair` | 8 + 8 | UTF-8 の C1 制御符号2バイト |
| `month_days` | 8 + 8 | 月と閏年フラグから日数。月1〜12かつフラグ0〜1を外れる場合は0 |
| `json_scalar_end` | 8 + 1 | JSON の最上位と入れ子で異なる区切り |
| `label_byte` | 8 + 1 | ラベルで使える ASCII とピリオドの許可 |
| `receipt_byte` | 8 + 1 | 小文字、数字、記号3種に大文字を選択追加 |
| `vowel_lower` | 8 + 1 | 小文字の母音。Y は条件付き |
| `literal_digit` | 8 + 1 | 十進数字と16進数字の切替 |
| `path_separator` | 1 + 8 | Windows の逐語パスでは逆スラッシュに限定 |
| `utf8_width_limit` | 8 | UTF-8 のバイト数別の上限。幅1〜4以外は0 |
| `utf8_width` | 32 | Unicode スカラーの UTF-8 幅。無効な入力は0 |
| `unicode_scalar` | 32 | Unicode スカラーの範囲 |
| `unicode_noncharacter` | 32 | 非文字の判定。Unicode の範囲外は偽 |
| `entity_scalar` | 32 | 文字参照に使う0を除くスカラー値 |
| `lower_ascii` | 32 | ASCII 大文字を小文字にする32ビット版 |
| `xml_character` | 32 | XML 1.0 で使える文字 |
| `saturating_sub` | 32 + 32 | 引きすぎた差を0にする符号なし減算 |
| `power_of_two` | 32 | 非ゼロかつ立ったビットが1個の値 |
| `divide_255` | 16 | 8ビット同士の積を255で割った四捨五入。最大65025を越えると0 |
| `skin_tone_modifier` | 32 | 肌の色の修飾文字5種類 |
| `terminal_hazard` | 32 | 端末表示で注意する制御符号、行区切りと双方向制御 |

Blood の参照箇所は各関数の直前に記録しています。入力条件は Bled 側で明記し、呼び出し元の前提に外れる場合の結果を一部で追加しました。結果表はこのライブラリを使った BLEX の出力で、Blood の処理系を使った比較は含みません。
