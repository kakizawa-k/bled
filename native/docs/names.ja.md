# 外部に出す名前の確認

[English](names.md) · [コマンド一覧](../README.ja.md)

`names` は公開識別子の衝突を、固定した候補表とBledの表記規則で検査します。サービスの定義、実行形式、公開先のファイルには手を加えません。対象は `bled`（ツール言語）、`c`、`cpp`、`swift`、`wgsl`、`hlsl`、`metal` の7つです。

```powershell
.\bin\bledc.exe names check c int size_t item
.\bin\bledc.exe names check bled count index1
.\bin\bledc.exe names project swift examples\notes --out notes.names.json
.\bin\bledc.exe names project swift examples\notes --compare notes.names.json
.\bin\bledc.exe names tool bled src --out compiler.names.json
```

最初の例では `int`、`size_t` に別の名前が必要です。`names check` は JSON を表示して、変更案があれば終了コード3、なければ0を返します。構文や入力の誤りは2です。`project` は検査済みの各操作のID、入力名、式、ゲート、分岐を1つの公開先にまとめて点検します。`origin` で元の操作と種類が分かります。実際に別々のスコープに分ける場合は、同名でも衝突しないものがあります。`tool` はツール言語のソースを読み、関数名を点検します。開始関数は `main(args)` です。

## 指定した一覧の改名案を作る

次の例を UTF-8 の `names.json` として保存します。

```json
{"target":"c","names":["int","bled_int","order-id","order_id","order_id"],"occupied":["bled_order_id"]}
```

```powershell
.\bin\bledc.exe names plan names.json --out proposal.json
.\bin\bledc.exe names plan names.json --compare proposal.json
```

`occupied` は有効な使用済み名の配列です。省略できます。入力名と使用済み名は各8,192個まで、名前はUTF-8で1,024バイトまでです。NULを含む名前は扱いません。出力名は英字で始め、英数字と単一のアンダースコアで128バイト以内にします。大文字と小文字は区別します。

最初に使える元の名前をすべて確保します。名前の重複時は先の出現を優先します。その後、空欄、長さ、予約語、文字、重複などに対し、元の入力順で `bled_` と必要な番号を付けます。上の例の結果は `bled_int_2`、`bled_int`、`bled_order_id_2`、`order_id`、`bled_order_id_3` です。各行の `given` が入力、`symbol` が候補で、`reason` が空なら変更なしです。

`plan`、`project`、`tool` は改名案を作れれば終了コード0です。オプションを省略すると全体を表示します。`--out` の出力先は新しい `.json` に限ります。`--compare` は名前をもう一度抽出して結果を全バイト比較します。

## 範囲

[参照した表](../src/name_sets.bled)はBloodの `pkg/abi` にある10個の関数から適用しました。C の標準ヘッダーの名前、Swift の型と列挙用のメンバー、一部のシェーダー型も含みます。HLSL には1〜4、Metal には2〜4の幅と行列を対象言語の表に従って追加します。Bledは組込み操作と予約語に加えて `attempt`、`embed`、`assets` を予防的に避けます。候補表は保守的で、特定の他社コンパイラーや将来の仕様で有効と保証するものではありません。利用する処理系と公開先の文脈で確認してください。
