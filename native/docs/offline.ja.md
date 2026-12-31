# 運用設定と公開記録を手元で照合する

[English](offline.md) · [案内](../README.ja.md) · [未署名のサービス](store.ja.md) · [公開署名の照合](public.ja.md)

ここで説明するコマンドは研究用です。接続、権限の変更、サービスの起動、署名、承認は行いません。設定ファイルは用意した例を使い、認証情報を渡さないでください。

## DB に接続せずにロール名を比較する

例えば `roles.json` を次のように作ります。

~~~json
{"port":"app_port","entry":"app_in","split":true,"suffix":"test","bled_schema":"service_core"}
~~~

~~~sh
bledc guard names examples/notes.bled --config roles.json --out roles-plan.json
bledc guard names examples/notes.bled --config roles.json --compare roles-plan.json
~~~

- `owner`、`exec_`、`port`、`entry`、`bled_schema`、`api_schema` は所有ロール、実行ロール、窓口ロール、接続ロール、2つのスキーマを表します。`port` はロール名です。`split` が真のときは接続と窓口を分け、`suffix` が空でなければそれぞれに付けます。例では接続に `app_in_test`、実行時の窓口に `app_port_test` を使う計画です。
- この機能は旧版の `guard/pg.py` が行う名前の置換を、契約から生成した規則と固定のセッション開始文に適用し、サイズ・SHA-256・出現回数を報告します。任意の SQL を入力したり実行したりする機能はありません。文字列内部にも旧版の置換規則を適用する場合があり、SQL の意味を解析する機能はありません。
- 記号は先頭が小文字の英字か下線、その後に数字も許す形式に限定します。重複、`pg_` で始まる名前、既定の名前との衝突、接尾辞を付けて63バイトを超える名前は拒否します。全ての予約語や実際のクラスタの状態は検査しません。[PostgreSQL 識別子の仕様](https://www.postgresql.org/docs/current/sql-syntax-lexical.html)

## Linux 用の制限を検討する

~~~sh
bledc runtime profile --abi 6 --out linux-plan.json
bledc runtime profile --abi 6 --compare linux-plan.json
~~~

ABI は調べたい Landlock の値を指定します。[起動計画の設定](supervisor.ja.md)と同じ `--config` を任意で与えます。ここでの対象は Linux x86-64 です。OS への問い合わせは行わず、旧版の `runtime/lxsb.py` が想定する構成を ABI 6 相当まで報告します。表の終了値は指定した前提で必要機能を揃えられるかの目安です。

| ABI | 計画に含める機能 | 終了値 |
|---|---|---:|
| 0 | 使用不可と仮定 | 43 |
| 1～3 | ファイルに関する各段階のみ。必要な TCP 制限がない | 47 |
| 4 | TCP の bind と connect に関する制限 | 0 |
| 5 | 上記に加えデバイスの ioctl | 0 |
| 6 以上 | 上記に加えシグナルと抽象 UNIX ソケットの範囲 | 0 |

`applied` と `live` は常に偽です。実行時の有効性は別途確認が必要です。特に TCP の規則はポートの指定です。接続先ホストを制限したことにはなりません。[Landlock の仕様](https://docs.kernel.org/userspace-api/landlock.html) ・ [システムコールのフィルター](https://docs.kernel.org/userspace-api/seccomp_filter.html) ・ [新規権限の制限](https://docs.kernel.org/userspace-api/no_new_privs.html) ・ [資源の上限](https://man7.org/linux/man-pages/man2/getrlimit.2.html)

## 既存の公開記録を照合する

~~~sh
bledc seal review examples/notes.bled record.bin --public public.bin --minimum 7 --build reviewed
~~~

この例には別に入手した184バイトの BSL1 署名付き記録、32バイトの公開鍵、最低版が必要です。`--build` は省略可能で、付けた場合は `build` が作った11ファイルの一致も求めます。記録自体から公開鍵や最低版を読み込む仕組みはありません。

記録の形を31、公開署名の不一致を34、版が低い場合を35、束またはライブラリの不一致を33、式・操作数・指定した候補の違いを36で報告します。入力の読取りや引数、コンパイルの失敗は2です。0は与えた公開データとの一致を表します。鍵を信頼できるか、個別のファイルを承認したか、旧版ストアの全検査に合格したかは判定しません。署名検査単体の正常系には公開例を使用しました。実際のサービスと有効な署名付き記録を組み合わせた正常系は未試験です。正式な署名や検証には既存の独立した手順を維持してください。
