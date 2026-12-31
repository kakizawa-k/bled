# ソースの文字コードと改行を点検する

[English](source-text.md) · [専用コンパイラー](../README.ja.md)

Windows 版の `Bled-x64` で、読みたいファイルを明示して使います。

```powershell
.\bin\bledc.exe text inspect tests\invoice.blib src\tool.bled
.\bin\bledc.exe text check tests\invoice.blib
.\bin\bledc.exe text normalize tests\invoice.blib --out copy.blib
.\bin\bledc.exe text normalize tests\invoice.blib --compare copy.blib
```

`inspect` は各ファイルの状態を JSON にまとめます。入力の本文は表示しません。`check` は同じ内容を返し、問題のあるファイルがあれば終了コードを3にします。正しく読める UTF-8 で、BOM、CR、C1 制御文字、タブ・LF 以外の ASCII 制御文字がなければ `clean` が真になります。ファイルの指定などの誤りは2です。

`normalize` は先頭の UTF-8 BOM を取り除き、CRLF と CR を LF にそろえます。改行以外の空白、タブ、末尾改行の有無、Unicode の合成形式は維持します。UTF-8 が壊れている場合、途中の BOM や許容しない制御文字がある場合は書き込みません。`--out` は新規ファイルだけを作ります。`--compare` は計算した結果を既存のファイルとバイト単位で比べます。

| 出力 | 意味 |
|---|---|
| `bytes`、`bom`、`inner_bom` | 元のバイト数、先頭記号の有無、途中に出現した回数 |
| `valid_scalars` | 最初のBOMと不正な並びを除いたUnicodeスカラー数。CRLFは2個 |
| `invalid_sequences`、`invalid_bytes` | 不正な並びの数と該当バイトの合計。途中で切れた末尾も数える |
| `examples` | 先頭16件までの異常の位置。バイト位置は先頭から0始まり。行と列は1始まり |
| `lines`、`lf`、`crlf`、`cr` | 物理行と改行の数。空のファイルは0行。末尾の改行の後に空行を足さない |
| `max_line_bytes`、`trailing_lines`、`trailing_bytes` | 改行を除いた最長行、行末にタブか空白がある行数とそのバイト数 |
| `nul`、`ascii_controls`、`c1` | NUL は ASCII 制御文字に含む。TAB、CR、LF は除く |
| `unicode_separators` | U+2028 と U+2029 の合計。改行に置き換えない |

列はタブ・Unicodeスカラー・不正な並びをそれぞれ1個と数えます。画面上の幅とは異なることがあります。最初のBOMは列に含めません。ツール言語のコンパイルでも最初に見つけた UTF-8 の異常を同じ座標で示します。

明示した通常ファイルを1回に256件、個々に1 MiB、合計4 MiBまで扱います。`normalize` は1件ずつです。ファイル内容の機密性やプログラムの動作を保証する機能はありません。
