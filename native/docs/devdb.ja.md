# 模擬データベースの返答を確かめる

[English](devdb.md) · [実行方法](../README.ja.md) · [検査条件と経路](guard.ja.md)

配布フォルダーから、公開例や自作の合成データを使って実行します。

```powershell
.\bin\bledc.exe devdb check examples\notes --db examples\notes\dev.db.json
.\bin\bledc.exe devdb replay examples\tickets --cases tests\tickets.cases.json --out test.json
.\bin\bledc.exe devdb replay examples\tickets --cases tests\tickets.cases.json --compare test.json
```

`check` は名前と式番号を操作ごとに解決します。同じ式番号を別の操作に使えます。一つの操作の同じ返答を名前と番号で二重に指定すると拒否します。あらかじめ用意した返答ごとに、宣言どおりの個数の空の引数で模擬用のデータ形式に変換し、読み戻します。`ctx` の既定の応答も対象です。入力例は次のような JSON です。

```json
{"ctx":{"cols":["","u1","t1","[\"admin\"]"]},"audit_perm":{"status":1}}
```

`replay` は `replay PROJECT --cases` と同じ試験データを読みます。まず BLEX を模擬データで動かし、試験に書かれた条件を確認します。次にその呼出しごとにメモリ上で模擬用の要求と返答を作成し、読み戻した返答で BLEX をもう一度動かします。応答、停止番号、命令数、呼出しの順と引数を比べます。空の列リストは空文字の1列、17列目以降は省略、0以外の状態番号は一つのエラーにまとまります。変換で動作が変わる場合は終了値1と `difference` の位置で知らせます。書式や条件、`--compare` の記録が違えば終了値2です。

これは公開版の偽 DB の応答に対する互換試験です。実際の認証、SQL の評価、接続や待受、トランザクションの保証は含みません。引数には試験用の4欄を使い、両端に開始とロールバック相当の合成メッセージを付けます。`exchanges` は呼出し数に各試験の4往復を加えた数です。`size` は合成した両方向の合計バイト数です。最大4,096試験、各2 MiB、全体8 MiB。`--fuel` は1実行あたり1〜30,000,000命令です。

`--out` は未使用のファイルに操作番号、合計、変換の違い、SHA-256 などを記録します。個々の引数や本文は出力しません。試験記録はプロジェクトと同じ扱いで保管し、実際の券、利用者データ、接続情報を入れないでください。

## 経路から応答までをまとめて試す

```powershell
.\bin\bledc.exe dev trial examples\notes --cases tests\notes.cases.json --out trial.json
.\bin\bledc.exe dev trial examples\notes.bled --cases tests\notes.cases.json --compare trial.json
.\bin\bledc.exe dev trial examples\tickets --cases tests\tickets.cases.json --config plan.json
```

`dev trial` は同一プロセス内で、元の契約と処理から作ったプロジェクト、単独の模擬プログラムと同じ材料から再構成したプロジェクト、模擬応答を通信形式にして戻した場合を比べます。経路の2通りの並び、式番号、権限検査の対象も照合します。既定では各例に付けた `db` を使います。`--db FILE.json` を指定するとその値を共通設定に使い、各例の同名の応答は例の方を優先します。

`plan.json` には、仮の設定と既に埋まっているポート番号を指定します。省略した場合の範囲は8720から8724、HTTP は8720、DB は8723、実行枠は1です。実行枠は1から64、範囲は1024から65535の中で最大100ポートです。

```json
{"range":[10700,10799],"port":10700,"db_port":10799,"workers":7,"busy":[10702]}
```

試験を順に枠へ割り当て、枠ごとの数を `slots` に記録します。実際には1プロセス内の順次試験です。`forced` は、明示した操作IDで通常の経路選択を上書きした試験の件数です。`differences` は模擬応答の変換により結果が変わった件数です。差があれば終了値1、入力の不備・検査失敗は2です。`--out` と `--compare` は一度に一方を使います。実サーバー起動、署名、鍵生成、ポート使用、PID の保存やプロセスの操作は行いません。
