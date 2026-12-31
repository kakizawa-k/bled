# 1バイト入力の関数

[English](bytes.md)　[ライブラリの文法](library.ja.md)　[定義](../library/bytes.blib)

研究版の配布フォルダーで次を実行できます。`lib run` は Bled で手続きをコンパイルし、外部操作を含まないことを調べ、BLEX の処理系で呼び出します。

```powershell
.\bin\bledc.exe lib run library\bytes.blib byte_ascii_upper 97
.\bin\bledc.exe lib run library\bytes.blib byte_reverse_bits 13
.\bin\bledc.exe lib run library\bytes.blib byte_is_json_space 12
.\bin\bledc.exe lib build library\bytes.blib --out local-bytes.blex
```

先頭3件の `values` は順に `[65]`、`[176]`、`[0]` です。ライブラリ番号は51000。入力は呼び出し側で **0から255の整数1個** に制限します。BLEX の引数幅は32ビットで、この上限は自動では検査されません。返り値は1個、判定は真が1、偽が0です。このライブラリは明示して使うもので、標準のアプリと独立してコンパイルされます。

| 公開名 | 内容 |
|---|---|
| `byte_is_ascii_digit`、`byte_is_ascii_upper`、`byte_is_ascii_lower` | 10進数字、英大文字、英小文字 |
| `byte_is_ascii_alpha`、`byte_is_ascii_alnum` | 英字、英数字 |
| `byte_is_ascii_hexdigit`、`byte_is_lower_hex` | 16進数字の判定。後者は数字と a〜f だけ |
| `byte_ascii_lower`、`byte_ascii_upper` | 英字の大小変換。対象外は入力を維持 |
| `byte_reverse_bits` | 8ビットの順序を反転 |
| `byte_is_json_escape` | 引用符、逆斜線、斜線、b、f、n、r、t のいずれか。`u` は別処理 |
| `byte_needs_json_escape` | 32未満、引用符、逆斜線 |
| `byte_is_utf8_continuation` | 128〜191。UTF-8 全体の妥当性は判定しない |

空白の取り違えは受理する文書を変えます。見た目の似た3関数を分けています。

| 公開名 | 真になる10進値 |
|---|---|
| `byte_is_json_space` | 9、10、13、32 |
| `byte_is_ascii_space` | 9、10、12、13、32 |
| `byte_is_space` | 9、10、11、12、13、32 |

## 出典と再現

[NOTICE](../NOTICE) に示した Blood の6ファイルから、元の式を Bled 用に書き換えました。各手続きの直前にパスと行、先頭に MIT の全文があります。`bytes.blib` を複製する際もこの記載を残してください。

ソース版の `tools/blood-byte.bled` は信頼済みの固定したソースと位置表を照合する調査用のツールです。研究フォルダー内の `inventory/byte-inputs.json` と `inventory/byte-names.json` が必要です。これらと Blood は配布 ZIP には入っていません。CMake の構築済みフォルダーが `build` のときは次で別ディレクトリに再生成できます。

```powershell
cmake --build build --config Release --target bled-byte
.\build\Release\bled-byte.exe inventory\byte-inputs.json --root blood --out study-new --library inventory\byte-names.json
```

対象は引数が `u8` 1個、返り値が `u8` または `bool` の小さな式です。ハッシュ、範囲、型、定数と依存先を検査し、条件、限定した `match`、局所変数、関数呼び出しと整数演算を扱います。選択した入力では256通りの結果を試験用の別実装と照合し、単体版と仮想マシン版の BLEX でも試しました。Blood の実機での比較、全般的な型・名前解決、由来や利用権の自動保証はしていません。ソースの版、位置表、利用条件が変わる場合は再確認が必要です。
