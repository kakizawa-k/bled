# 起動前の設定と監督プロセスの記録を点検する

[English](supervisor.md) · [使い始める](../README.ja.md) · [実行用の表](guard.ja.md)

`bledc runtime` は設定とファイルを手元で調べるためのコマンドです。プロセスを起動・停止したり、待ち受けやポートの空き調査を行ったりしません。実機での稼働状態も判定しません。処理対象のログと設定は明示したファイルだけです。

## 1. 起動設定を調べる

配布先の `Bled-x64` で、次を UTF-8 の `settings.json` に保存します。

```json
{"tag":"demo","platform":"linux","machine":"x86_64","bits":64,"workers":2,"ports":"8800-8804","port":8800,"db_port":6475,"busy":[8801]}
```

```powershell
.\bin\bledc.exe runtime plan examples\notes --config settings.json --out plan.json
.\bin\bledc.exe runtime plan examples\notes --config settings.json --compare plan.json
```

コンパイラーはプロジェクトを読み直し、操作のバイナリとまとめた配布候補、経路、式の対応、模擬実行向けの再構成を照合します。結果には起動に必要な相対ファイル名の案、経路数や命令数が含まれます。プロセス、信頼ルート、鍵、承認済みの保管先は使いません。計画は実行許可を与えません。

| 設定 | 省略時 | 受け取る値 |
|---|---|---|
| `platform`、`machine`、`bits` | `windows`、`x86_64`、64 | `linux` または `windows`。64ビットの `x86_64` または `AMD64` |
| `tag` | `main` | 1〜64字の英数字、`_`、`-`、先頭以外の `.` |
| `workers` | 2 | 1〜64 |
| `ports`、`port` | `8720-8724`、8720 | 1024〜65535の範囲で最大100個。`[下限,上限]` または `"下限-上限"`。HTTP の番号をこの範囲内に指定 |
| `db_port` | 6475 | 1〜65535。HTTP とは別の番号 |
| `busy` | 空の配列 | 使用中とみなすポート番号の配列。HTTP の番号を含めると停止 |

`--config` は省略できます。現在の OS と環境変数から設定を推定しません。`ports` の文字列に使えるのは10進数で、先頭に不要な0や符号は付けられません。

## 2. 架空の起動・終了記録を作る

`events.json` に次を保存します。

```json
[
  {"event":"spawn","slot":0,"pid":121},
  {"event":"spawn","slot":1,"pid":122},
  {"event":"exit","slot":0,"pid":121,"wait_status":7936},
  {"event":"spawn","slot":0,"pid":123},
  {"event":"exit","slot":1,"pid":122,"wait_status":9},
  {"event":"failed","slot":1,"pid":0}
]
```

```powershell
.\bin\bledc.exe runtime events events.json --config settings.json --out trial.log
.\bin\bledc.exe runtime events events.json --config settings.json --compare trial.log
.\bin\bledc.exe runtime log trial.log --config settings.json --strict --out summary.json
.\bin\bledc.exe runtime log trial.log --config settings.json --compare summary.json
```

`slot` は0から始まります。`spawn` は起動、`exit` は終了、`failed` は起動失敗です。`exit` には `code` を指定するか、Linux の終了記録に限って `wait_status` を指定できます。上の例では終了コード31と137、再起動1回、起動失敗1回になります。Windows では `{"event":"job","error":87}` と `{"event":"assignment","error":5}` の形式も使えます。

## 3. 集計結果を読む

- `last_started` は各枠で最後に起動した PID です。従来の集計と同様に、終了記録が続いても残ります。`without_exit` は対応する終了が記録されていない枠を示します。どちらもプロセスが実際に存在する証拠にはなりません。
- `exit_codes` は終了コードを数値順に並べ、`exit_counts` は各コードの回数を示します。封印の確認と Linux の隔離処理に対応する既存の番号も別々に数えます。
- `S`、`X`、`F` と Windows の `J63`、`A62` を読み取ります。`F` の番号の後ろには直前の PID または0が書かれる場合があります。既存実装と比較したのは定義された形式のログです。壊れた行を緩く解釈する動作は引き継いでいません。
- `--strict` を使うと、読めない行、対応しない終了、同一枠の起動の重複、設定範囲外などに対して、報告を出したうえで終了コード1を返します。記録された起動失敗や異常終了だけでは記録の形式不正と扱いません。ファイルの形式違いや比較の不一致は終了コード2です。
- ログは1 MiB、32,768行、異なる終了コード4,096個までです。診断と Windows の Job 記録は先頭32件ずつを返します。診断には行番号と理由だけを収録し、不明な行の本文を転記しません。`--out` は新規ファイルだけを作ります。

終了コード表は設定の対象OSに合わせて選択します。両OSで31、33〜36を封印の検査に関連する終了と数えます。Linuxではさらに41〜47をサンドボックス準備に関連する終了と数えます。Windowsではこの7件を通常の終了として記録します。`dev test --only platform` では両方の判定と、4件のELFコンソールプログラムのヘッダー、領域の権限、作業領域の容量をメモリ上で検査します。サービスを起動しません。

## 保存した起動記録を照合する

`bled-dev run runtime review snapshot.json --out report.json` は親の番号と各スロットの起動・終了を照合します。`--compare report.json` なら再実行して結果を比較し、`runtime review --self` では公開例の判定を確認します。ファイルに保存した観測だけを使い、稼働中のプロセスの検索、停止、PIDファイルの変更は行いません。

~~~json
{"platform":"windows","tag":"dev","root":"example dir","parent":412,
 "log":"S1 422\nX2 422 0\nS1 423\nX1 423 0\n",
 "observations":{"412":{"alive":false},"422":{"alive":true,"line":"example dir/bin/bled_rt_dev.exe"}}}
~~~

`initial` は任意の `[スロット, PID]` の配列です。起動と同じスロット・番号の終了だけを取り除き、再利用された番号を再度調べます。Linuxで生存する記録にはコマンド名のほか `same_file` が真であることを要求します。生存する親の取り違えがあればその時点で停止します。記録が一致すれば終了値0、別の実行なら1、入力や結果照合の誤りは2です。記録を信頼するための認証や、実プロセスの操作を許す仕組みではありません。
