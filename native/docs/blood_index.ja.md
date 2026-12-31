# Blood の候補を調べる任意のツール

[English](blood_index.md) · [コンパイラー](../README.ja.md) · [出典](../NOTICE)

ソース配布物を展開し、`native` の親ディレクトリで実行します。Windows では `bled-index` を `.\build\Release\bled-index.exe` に、Linux では `./build/bled-index` に読み替えます。`paths.json` は、作業ディレクトリから読める UTF-8 の `.blood` ファイルのパスを256件以下で並べた JSON 配列です。例は `["sample.blood"]` です。

~~~sh
cmake -S native -B build
cmake --build build --config Release --target bled-index
bled-index paths.json --out files.jsonl
bled-index paths.json --functions --out functions.jsonl
~~~

1ファイルにつき1行の JSON を書きます。通常は名前空間、宣言、テスト、参照の表記、注意事項、呼出しの集計を、`--functions` では関数単位の位置と参照を調べます。指定したソースを実行しません。

以下は研究用の内部形式を受け取ります。ファイルパスだけの配列は渡せません。

- `--signatures` と `--references` は位置を照合した宣言と型の表を使います。
- `--receivers` では名前空間、変数と仮引数、構造体と列挙型、未確定の呼出し位置を抽出します。`--receiver-types` では型と宣言を対応付けます。形式は `tools/blood-receivers.bled` を参照してください。
- `bled-index registry.json --call-sites batch.json --out results.jsonl` では宣言の表と呼出しの表を突き合わせます。1回に32,768関数、250,000箇所までです。形式は `tools/blood-dispatch.bled` にあります。

外側の研究用スクリプトが、固定版の出典照合、番号割当、分割、集計を担当します。これらの入力表と Blood のソースはコンパイラーの配布に含めていません。候補は型の先頭、明示された引数の数、名前の見える範囲などによる推定です。分岐での束縛、型変数、実装やサービスの選択は確定できません。元の未解決印を残し、内容を確認する手がかりとして使います。通常の Bled の翻訳や実行にこのツールは不要です。