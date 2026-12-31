# HTTP のファイルでサービスを試す

[English](http.md) · [配布版](../README.ja.md) · [サービスの作成](services.ja.md) · [直接生成](direct.ja.md) · [リクエストの頻度制限](rate.ja.md)

リクエストを HTTP/1 形式のファイルとして渡し、模擬DBを使って応答を再現します。ポートを開いたり、外部へ問い合わせたりする処理はありません。架空の入力だけを使ってください。本文やヘッダーの値は出力ファイルに残ることがあります。

## 1件だけ実行する

Windows 配布版の直下で実行します。付属の `tests/http-get.json` は `GET /notes` の入力です。

```powershell
.\bin\bledc-direct.exe http encode tests\http-get.json --out get.http
.\bin\bledc-direct.exe http run examples\notes.bled --request get.http
.\bin\bledc-direct.exe http run examples\notes.bled --request get.http --out reply.http
.\bin\bledc-direct.exe http run examples\notes.bled --request get.http --compare reply.http
.\bin\bledc-direct.exe direct mock examples\notes.bled --out app
.\app\bled-app.exe --http get.http
```

- `encode` は `method`、`path`、`ticket`、`body`、`headers` を含む JSON から HTTP/1.1 の1件を組み立てます。入力にないチケットは模擬値 `ticket` です。`null` の場合は省略します。指定できるヘッダーは `Content-Type`、`X-Forwarded-For`、`X-Bled-Idem` とその別名 `Idempotency-Key` です。名前の大文字小文字を区別しません。送信先名には `bled.test` を使い、通信はしません。
- `run` は1件を読みます。複数の要求や末尾の余分なバイトは受け付けません。`--db mock.json` で[模擬DBの応答](mock.ja.md)を指定できます。省略すると空の設定で既定の模擬応答を使います。`--fuel N` が指定でき、0〜30,000,000命令までです。
- `--out` は新規ファイルにバイト列を書きます。`--compare` は指定した既存ファイルとの全バイト一致を確認します。引数なしの表示では JSON の `response` に HTTP の応答を格納します。UTF-8 以外は `response_hex` です。
- 作成済みの模擬アプリでは `--http` を最初に指定します。入力経路は生成されたツールのソース、BTO1 版、C++20 版と Windows 直接生成版に共通です。模擬アプリから応答ファイルを直接書く機能はありません。

## 公開例を細かく分割して照合する

```powershell
.\bin\bledc.exe http replay examples\notes.bled --cases tests\notes.cases.json --chunk 1
.\bin\bledc.exe http replay examples\tickets.bled --cases tests\tickets.cases.json --chunk 7
```

ケースごとの要求を組み立て、指定した長さまでの断片で読み直し、要求から処理を選びます。元の JSON と同じ操作、返答、停止条件、模擬DBの呼出し番号列と各引数、命令数になったかを検査します。引数の内容を出力しません。`--chunk` は1〜270,336バイトで、既定は16,384バイトです。合計8 MiB、131,072断片、4,096ケースまでです。

## 受信の順番と期限を試す

```powershell
.\bin\bledc.exe http events examples\notes.bled --events tests\http-events.json
```

`at` は開始からのミリ秒です。ファイルの順に非減少で、1日以内です。実際の時計は読みません。各事象の直前にすでに期限となった接続を処理します。

| kind | 同時に指定する欄 | 動作 |
|---|---|---|
| open | at, slot | 0〜63の未使用番号に独立した入力領域を用意 |
| data | at, slot, text または hex | 1〜65,536バイトを受け取る。ヘッダーと本文がそろうごとに応答 |
| end | at, slot | 入力終了。途中の要求は400、待機中ならそのまま終了 |
| tick | at | すべての接続の期限を進める |

要求の先頭バイトから3秒で未完了なら408で閉じ、次の要求を10秒待った場合は応答せずに閉じます。1つの断片に連続する要求がある場合、処理した分だけを取り除きます。閉じた後の残りは次の接続に持ち越しません。`--db`、`--fuel`、`--out` と `--compare` も使えます。入力は合計2 MiB、4,096事象、応答数256件、応答の合計3 MiB、実行の合計3,000万命令までです。

## 対応範囲

HTTP/1.0 と HTTP/1.1 のローカルな再現用です。メソッドは大文字1〜15文字、対象は `/` から始まる ASCII のパスと任意のクエリーで2,048バイトまで。ヘッダーは空行までで8,192バイト、64行まで。本文は `Content-Length` で最大262,144バイトです。ヘッダーの重複や長さの扱いにはこの版独自の制限があります。HTTP/1.1 ではホスト名が必要です。ホスト名は英数字とハイフンを使ったラベルと任意のポート番号に限定しています。

要求のチャンク転送、アップグレード、認証、TLS、ストリーミングと実際の待受けには対応していません。従来の実行系の既定値と Blood のヘッダー処理の一部を取り込みました。`Host`、重複、長さの扱いなどが異なるため、従来版のサーバーとの全面互換やHTTP仕様全体への準拠は確認していません。[HTTP/1.1 のメッセージ形式](https://datatracker.ietf.org/doc/html/rfc9112)と[ステータスごとの本文の規則](https://datatracker.ietf.org/doc/html/rfc9110)を参照しています。

終了コード0は再現処理の完了です。入力経路が正常ならアプリが返す404や500も含みます。コマンド用の入力違反や照合失敗は2、単一要求の形式不正、模擬機械の異常停止は3です。`events` は HTTP レベルの失敗も結果として保持します。
