# CSVとTSVの読み書き

ヘッダー付きのCSVを、列順を保ったJSONに変換します。値はすべて文字列です。`001` や大きな整数を数値に変換しません。

```text
bledc text csv prices.csv --header --out prices.json
bledc text csv prices.csv --header --compare prices.json
bledc text csv-write prices.json --header --tsv --out prices.tsv
bledc text csv prices.tsv --header --tsv --compare prices.json
```

たとえば入力が次の場合を考えます。

```csv
id,name,note
001,りんご,"赤,青"
002,みかん,"直径は約3""です"
```

`prices.json` には見出しを含む行の配列が入ります。

```json
[["id","name","note"],["001","りんご","赤,青"],["002","みかん","直径は約3\"です"]]
```

- `--header` は先頭行に空の名前や同名の列がないか、全行が同じ列数かを調べます。省略すると行ごとの列数が違っても構いません。
- 区切りはカンマで、`--tsv` の場合はタブです。改行はCR、LF、CRLFに対応し、引用符内ではそのまま保持します。内部の二重引用符は2つ重ねます。空の行は `[]`、空欄1つは `[""]` です。先頭のUTF-8 BOMは1回だけ読み飛ばします。値自体がBOMで始まる場合、先頭の欄を引用します。
- 出力はLFで改行します。`--compare` は出力予定のバイト列と照合するため、元のファイルの任意の改行・引用方法を復元する機能はありません。出力先は新規ファイルに限ります。JSONからCSV・TSVを作る場合は、列を文字列とした行の配列を渡してください。
- 入力はUTF-8で最大16 MiB、出力は32 MiB、復号後の1欄は1 MiB。最大65,536行、各4,096欄、合計524,288欄です。CSVの診断では行とファイル先頭からのバイト位置を共に1から数えます。出力が16 MiBを超える場合、再入力には分割が必要です。

変換はファイル内の値を評価しません。表計算ソフトに渡す場合は文字列として読み込み、ソフト側で式と解釈される値に注意してください。

[Bloodから移した範囲](../NOTICE) · [位置の調べ方](text-locations.ja.md) · [目次](../README.ja.md)