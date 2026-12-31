# 見本を自分用に複製する

[English](samples.md) ・ [サービスを編集する](services.ja.md)

展開した配布フォルダーで次を実行します。ソースのルートや配布フォルダーが他の場所なら `--root そのフォルダー` を付けます。見本の場所を環境変数やホームディレクトリから探索することはありません。

```powershell
.\bin\bledc.exe sample list
.\bin\bledc.exe sample cases tickets
.\bin\bledc.exe sample run tickets --case 1
.\bin\bledc.exe new my-notes.bled --example notes --run
.\bin\bledc.exe new helpdesk --example tickets
.\bin\bledc.exe run helpdesk --request helpdesk\request.json
.\bin\bledc.exe replay helpdesk --cases helpdesk\sample-cases.json
```

`notes` は6操作と18要求、`tickets` は14操作と56要求です。`sample cases` の番号は1から始まります。失敗応答を確認する要求も含みます。`sample run` の既定は、通常の経路で呼べる最初の成功例です。開発用の模擬データだけで動作し、本物の DB は使用しません。

- 1ファイルの `.bled` は契約、流れ、式番号、全体契約と図を持ちます。作成時の `--run` は複製元の見本データで試します。模擬要求と DB データはソースに埋め込みません。
- フォルダーには最初の要求 `request.json`、そのための `dev.db.json`、全要求と個別の応答データ `sample-cases.json` も書き出します。元のファイルとは別に編集できます。
- 複製の前に、ライブラリ・各操作・束と模擬要求の記録を確認します。配布元の証明や署名の確認には使えません。既存の出力先は使いません。
