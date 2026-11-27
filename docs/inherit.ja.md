# C と Python の code を受け継ぐ

状態: 研究。† は作り手自身の数えで、調整役はまだ流し直していません。† の無い物は、調整役が流し直した物です (2026-11-27)。

道: C の source → 既に在る compiler → WebAssembly → Bled の binary。Bled は C を読みません。既存の compiler が作った WebAssembly の module を取り、命令を 1 つずつ規則で変換します。出来た物は「単位」で、検証器が確かめ、実行系が動かします。source は、そのまま使います (変更 0・SHA-256 を配布元の一覧と照合)。

この道の module は `bled.wasm_entry` です (`lower`・`pack`・`unpack`・`verify`・参照の VM `VM`・`check_profile`)。package の自己検査 31 件は、compiler も WebAssembly の実行系も無い機械で通ります。

## 1. 受ける範囲

下の表の外の module は、変換の前に、理由の code つきで断ります。受ける命令は 188 種で、どれにも変換の規則があります。全部の表は `bled/wasm_entry/PROFILE.md`。要約:

| 機能 | 決め | 断る時の理由の code |
|---|---|---|
| 核の命令 (最初の版の 172) | 受ける | |
| 符号拡張 (5)・飽和の変換 (8)・`memory.copy`・`memory.fill` (2) | 受ける | |
| 型つき select (数の型)・複数の結果・custom section | 受ける | |
| `memory.init`・`data.drop`・passive segment・table の命令 | 断る | `op.unsupported`・`segment.passive` |
| 参照型 | 断る | `ext.reference_types` |
| 例外の処理 | 断る (まだ実装していない) | `ext.exceptions` |
| thread・vector 命令・管理された object・末尾呼び・64 bit の memory | 断る | `ext.threads`・`ext.simd`・`ext.gc`・`op.unsupported`・`ext.memory64` |
| memory が 2 つ以上か 0 個・start section・知らない section | 断る | `ext.multi_memory`・`memory.none`・`section.start`・`section.unknown` |
| 関数以外の import・port の表に無い関数の import | 断る | `import.kind`・`import.undeclared`・`import.signature` |
| 浮動小数の global・別の global で初期化する global | 断る | `global.kind` |
| 壊れた入力 | 断る | `malformed.*` |

外への呼びは、宣言した port だけです: `clock_time_get`・`fd_close`・`fd_fdstat_get`・`fd_read`・`fd_seek`・`fd_write`・`proc_exit` (`wasi_snapshot_preview1` の物)。埋め込む側が許さない port は、実行が止まります。結果: 受ける範囲の外の WebAssembly 19 個を、変換の前に理由つきで断り、表に無い外への呼びを持つ module 3 個を断りました。

## 2. 検証と参照の実行

`verify` は、単位を動かす前に確かめます (型の検査 4 種ほか)。測った結果: 壊した単位 66 個を全部断る・検査を 1 つ外した版 13 個を全部見つける。単位は 1 つの binary の file で、file だけから検証と実行 (参照の VM) をします: 記録 1,200 個が WebAssembly の実行系と不一致 0。C の標準の library の単位は、手続き 142・175,812 byte。広げた形の検証は、127 手続き (82,586 byte) を 0.035 秒・壊した単位 51 個を全部断る・検査を 1 つ外した版 8 / 8 を見つける・深さ 100,000 の再帰は決まった code で止まる。

## 3. 変換した物

| source | 大きさ | 規則で変換 | WebAssembly の実行系との一致 |
|---|---|---|---|
| 暗号の library (1 回目) | 関数 26 個 | 26 / 26 | SHA-256・HMAC・定数時間の比べの各 104 入力で不一致 0・誤った規則の版 5 / 5 を捕まえる |
| C の標準の library (2 回目) | 関数 95 個・命令 20,714 個・種類 137 | 全部 (最初の版の 172 の命令の全部に規則) | 浮動小数の命令 66 個を特別な値 22,513 組で不一致 0・並べ替え・浮動小数の書式・文字列から数・memory の割り当て・再帰 (800 入力) で 0・誤った規則の版 14 / 14 を捕まえる。変換した命令の列は元の 1.66 倍 |
| Python 3.12.10 (source の変更 0) | module 5,237,727 byte・関数 5,773 個・命令 1,114,737 個 | **5,773 / 5,773 (100%)** | 式 45 個: 標準出力 3,342 byte が、WebAssembly の実行系と完全に同じ |

機械に入れた Python との比べでは、式 45 個のうち 41 個が同じです。違う 4 個のうち 3 個は構成の差 (32 / 64 bit・OS の名前)、1 個は C の library の文言です。

## 4. 機械語

単位は、規則だけで x86-64 の機械語にでき、機械語の実行系 (Windows x64) で動きます。

- Python 3.12.10 の本体 (手続き 5,773・単位の命令 1,247,919 個): 式 45 個が **0.145 秒**で、出力は WebAssembly の実行系と同じ (参照の VM は約 51 秒で、約 350 倍)。機械が混んでいる時は 0.19〜0.23 秒。本体を機械語にするのに約 11 秒 (変換が Python)。同じ本体は、1 つの実行 file としても動きます (5 節)。
- 機械語の中で、計算の為に Python を呼ぶ物は 0 になりました: 前は参照の関数を呼んでいた 22 種の命令を、機械語の template に移しました。188 種を 1 種ずつ、29,461 組で、参照の VM と不一致 0†。
- template を 1 つ誤らせた版 11 個を、11 個とも落とす。範囲の外の番地・0 での割り算・命令の数の上限・深すぎる再帰は、決まった終了 code 102・106・101・110 で止まり、process は落ちません。命令の数の上限と、値の stack の溢れは、機械語の側で止めます。取っておいた機械語は hash を確かめ、合わなければ作り直します (変えた 7 個は全部作り直した)。

## 5. 実行の時に Python の居ない実行 file

- **C の標準の library** (6 本): **611,328 byte** の実行 file 1 つで、Python 無しで動きます: OS の library 1 つの関数 5 個を読み込み、process の中に Python の module は無く、出力は WebAssembly の実行系と同じです。
- **Python 3.12.10 の本体**: **40.7 MB** の実行 file 1 つ (機械語 22.2 MB・外への口 0.07 MB・標準の library の file 679 個を、組む時に読んだ読むだけの絵 13.6 MB)。Python を介さずに作ります。式 45 個の標準出力 3,342 byte が、WebAssembly の実行系と完全に同じで、起こしてから終わるまで約 0.2 秒。読み込むのは OS の library の関数だけ (process の中に Python の module 無し)。違う番地に載せても同じ出力です。範囲の外の path (上へ出る・絶対 path・別の drive など 8 個) は、口が拒みます。範囲の外の番地・0 での割り算・命令の数の上限・深すぎる再帰は、決まった終了 code で止まります。汎用の入口の自己検査 34 件は、参照・機械語・実行 file の 3 つで同じです。
- **その後の直し** (表で飛ぶ命令を足し、隣り合う値の出し入れを消した。検査は外していない): 式 45 個が 0.078 秒 (前 0.145 秒)・外への口 38 個が全部機械語・一番遅い行は 7.22 秒から 2.74 秒† (wasm の実行系 0.82 秒・元 0.26 秒)。Linux (WSL) で、C の標準の library と Python の本体の出力が同じ (作り手の数†)。

## まだ実装していない所

| 何が | 原因 | 次の線 |
|---|---|---|
| 例外の命令は変換していない | 確かめた記録に書いていない | 未設定 |
| 比べが通った命令の割合は 81.1% | 書いていない | 85% (線) |
| Python の本体の実行 file: 実行の時に OS の file を開く口 (今は組む時に取った絵)・値を register に置く形 | 書いていない | 未設定 |
| Linux の実行 file (作り手の数†) | 書いていない | 未設定 |
| 163 行の library での比べ: 元と同じ結果は 78 行† (手で足す道は 14 行) | まだ受け継いでいない、機械語の拡張を持つ library が 69 行 (画像 31・XML 10・暗号 7・TLS 7・数値 6・ほか)・結果が違う 8 行 (OS の差 2・誤りの番号 1・版の差 1・set の並び 4)・比べの道具の直しが要る 8 行 | 未設定 |

機械語と WebAssembly の実行系の食い違いは、159 行 (入力 4,427 個) で 0 です†。
