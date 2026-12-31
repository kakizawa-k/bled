# 日英の変換表を作成し、既存の文書を検査する

[変換方向と追加の入力例](alternates.ja.md) · [追加記録の試算](receipts.ja.md) · [English](table.md)

展開したキットのルートで実行します。Windowsでは `bin/bledc.exe` です。新しいファイル名を指定してください。

~~~sh
bin/bledc measure table tests --lang ja --out matrix-ja.md
bin/bledc measure table tests --lang ja --check matrix-ja.md
bin/bledc measure table tests --lang ja --compare matrix-ja.md
bin/bledc measure table tests --lang en --out matrix-en.md
~~~

各言語の82入力を縦に、82出力を13分野に分けて横に並べます。`✓` は基本の例、`✓+` は分野別の出力先、`✓²` は追加した初期の入力、`✓³` は書式別の出力、`✓⁴` は文書または接点の例、`✓⁵` は別の入力プログラムで一致を確認した方向です。複数の例で確認した方向も1回だけ数えます。一致を確認した処理の一覧は `measure directions tests --all --from javascript --to sql` のように指定して確認できます。判定は手元の実行記録の範囲です。

## 比較する範囲

- `--out` は新しいMarkdownを生成し、自分で全表を読み直します。
- `--check` は指定された文書の13表を読み直し、見出し、列と行の順序、形式名、上付きの記号を含め全6,724セルを照合します。表の外の解説は自由です。既存の `docs/layer3-matrix.ja.md` と `docs/layer3-matrix.md` を調べるときも使えます。これらは旧版リポジトリの文書で、通常の配布物には不要です。
- `--compare` は解説を含む出力全体がバイト単位で一致することを求めます。`table_match` と `whole_document_match` で2種類の一致を区別します。検査対象はUTF-8の1 MiB以下の文書で、表のセルの間には空白と縦棒を使います。`--check` はLFとCRLFのどちらでも読み取ります。
- `--receipts FILE.json` も指定したときは、追加の控除記録を仮に採用した試算です。`✓⁶` は別に指定した入力・出力の記録で確認できる控除処理にだけ付きます。試算は記録元の確認や公開の承認をしません。

失敗時は終了値2で停止します。比較対象の文書が見つからない場合も新規ファイルは作りません。`--lang` を省くと英語です。
