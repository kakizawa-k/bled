# Bledのツール用関数に試験を書く

[English](tool-tests.md) · [静的な検査](lint.ja.md) · [操作単位の編集](parts.ja.md) · [目次](../README.ja.md)

`bledc bto test` は、コンパイラーの実装にも使うツール用のBledソースを読みます。`test_` で始まる引数なしの関数が試験です。`main` の有無にかかわらず、試験を始めるために `main` を呼ぶことはありません。サービスの入力を試す場合には `bledc test` や `bledc replay` を使います。

次の内容を `cost.bled` に保存します。

~~~text
fn cost(count,price) {
    require(count>=0,"negative count");
    return count*price;
}
fn test_total() {
    require(cost(4,125)==500,"total");
    require(cost(0,125)==0,"empty");
}
fn test_invalid() {
    let r=attempt cost(-1,125);
    require(!r["ok"] && r["error"]=="negative count","expected a refusal");
}
~~~

~~~text
bledc bto test cost.bled --list
bledc bto test cost.bled --out summary.json
bledc bto test cost.bled --compare summary.json
bledc bto test cost.bled --only test_total
~~~

一覧だけのときは試験数2、実行0です。全件実行では2件とも合格し、直接の `require` が3回成功します。`--only` は完全な関数名を一つ受け取ります。複数のファイルを順に指定するか、`--source-dir DIR` で直下の `.bled` を名前順に読みます。ファイル名と順番が報告に含まれるため、同じ書き方で比較してください。

## ファイルを使う試験

`inputs.json` の例です。

~~~json
{"items/name":"bread","number.bin":{"hex":"0001"}}
~~~

次の関数を `files.bled` に保存して `bledc bto test files.bled --files inputs.json` を実行します。

~~~text
fn test_create() {
    require(read("items/name")=="bread","wrong input");
    write("result","done");
    require(read("result")=="done","missing result");
}
fn test_fresh() {
    require(!exists("result"),"other test leaked a file");
    require(unpack(read("number.bin"),0,2)==256,"little endian");
}
~~~

試験ごとに入力を新しい仮想ファイル領域へ展開します。試験関数の `read`、`write` やパスの操作はその領域で完結します。試験が作ったファイルや標準出力の中身は報告に残りません。失敗メッセージは報告に含むため、機密情報は書かないでください。ホストのコンパイラーは指定されたソースと入力を読み、`--out` では新しいJSONを作成します。命令数の上限はOSによる資源の隔離を保証するものではありません。信頼できる小さな試験を対象にしてください。

## 結果と上限

`bled.tool-tests/1` の `details` で試験名、宣言行、状態と失敗理由を確認できます。

| 状態 | 意味 |
|---|---|
| listed | 一覧だけを表示。成功した試験には数えない |
| passed | 試験関数自身が検査に成功し、正常に終了 |
| failed | `require`、`fail`、戻り値、直接の検査の不足のいずれかで失敗 |
| invalid | 試験の中に結果を使わない `attempt`、検査前に終わりうる経路、真偽値を直書きした検査のいずれかがある |
| error | 仮想ファイルの不足や命令上限など、評価器が捕捉した失敗 |
| exhausted | 全体の命令上限に達して未実行 |

- 試験は空の戻り値、`null`、整数の0のいずれかで終えます。直接の `require` を少なくとも一つ実行します。補助関数内の検査は `assertions` に含めません。`TL04`、`TL05`、`TL06` を試験本体に適用します。あらゆる式の真偽を静的に証明する機能ではありません。
- 試験は1〜1,024件、入力ソースは4,096ファイルまで、合計8 MiB以内です。`--files` は2 MiB以内、仮想ファイルの総量は8 MiB以内です。
- `--fuel` は試験ごとに1〜1,000,000命令を指定できます。初期値は100,000、全体の上限は10,000,000命令です。`--list` に `--files` や `--fuel` は併用できません。
- 全件成功または一覧表示で終了コード0、試験に失敗すると1です。オプション、比較、入力、コンパイルの誤りなどは2です。処理系の異常終了が起これば報告を作れないことがあります。`--compare` は末尾の改行を含むバイト列を検査します。
