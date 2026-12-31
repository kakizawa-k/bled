# 模擬リクエストの頻度を制限する

[English](rate.md) · [模擬実行](compatibility.ja.md) · [出典と変更点](../NOTICE)

単体版の展開先で以下を試せます。`bledc-one` は Windows では `.\bin\bledc-one.exe`、Linux では `./bin/bledc-one` を指します。小型版では `bledc-direct` に読み替えます。実際の時計、通信、外部のデータベースは使いません。

~~~sh
bledc-one http rate tests/rate-plan.json
bledc-one http rate tests/rate-plan.json --out decisions.json
bledc-one http rate tests/rate-plan.json --compare decisions.json
bledc-one http events examples/notes.bled --events tests/http-events.json --rate tests/rate.json
~~~

最初の3例は同じ7回の要求を調べます。`--out` は新規作成、`--compare` は既存ファイルとの全バイト照合です。4例目は2つの模擬接続で上限を共有します。結果は 404、429、408 の順です。`--rate` を外すと 404、200、408 になります。

## 設定と単位

`rate` は `{"tokens":3,"period_ms":1000,"burst":2}` のように書きます。満杯の2個から始まり、1,000ミリ秒で3個の割合で連続的に回復します。計算には分数を使い、待ち時間だけをミリ秒単位で切り上げます。`burst` は最大量です。`tokens` と `burst` はそれぞれ0〜1,000,000、`period_ms` は1〜86,400,000の整数です。`tokens` が0なら最初の分を使い切った後は回復しません。制限を外す設定は `{"unlimited":true}` の1項目だけです。

`http rate` に渡すファイルは `rate` と `requests` の2項目です。`requests` は1〜4,096件の配列で、各要素に時刻 `at`（0〜9,223,372,036,854,775,807ミリ秒）を指定します。任意の `key` は独立した枠の番号で0〜255、既定値は0です。`weight` は要求の重みで0〜1,000,000、既定値は1です。すべて整数です。

- `allowed` は許可です。重み0なら残量と時刻は変化しません。
- `denied` は残量不足です。`base_ms` は入力時刻と同じ枠の直近の消費時刻のうち遅い方です。`retry_after_ms` は、その時点を基準に他の消費がない場合の待ち時間です。
- `exceeds_burst` は容量を超える場合と、回復しない枠で残量が足りない場合です。待ち時間は `null` です。どちらの拒否も残量と記録時刻を更新しません。

## HTTP の応答

`http events` の `--rate` は設定のオブジェクトだけを読みます。接続を開き直しても同じ実行中は1枠を共有します。時刻は全体で単調非減少の1日以内です。形式が正しく、最後の断片まで届いた時点で重み1を使います。経路を選ぶ前に判定するため404も消費します。形式エラーや時間切れでは消費しません。拒否した場合は命令の実行も模擬DB呼出しも行わず、429 と `Cache-Control: no-store` を返します。待ち時間が有限なら `Retry-After` を秒単位で切り上げ、HEADなら本文を省略します。応答の記録は `bled.http-events/2` で `rate.allowed` と `rate.limited` を含みます。設定を省略すると従来の `bled.http-events/1` です。

この設定はファイルによる模擬試験用です。実際のサービスでの同時実行の制御、予約、設定変更、ネットワークの防御は扱いません。