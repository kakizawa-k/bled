# Bled

**Bled は、AI の model が code を書く web の backend の、作り方です。**
model の code は、書いた仕様より多くの事が出来ません。
仕様は *契約* として書きます: 1 つの操作に 1 つの JSON の file で、何を受け、何を確かめ、何を呼び、何を返すか。
道具が、契約ごとに、小さな program (*口* と呼ぶ) を作ります。
道具は、どの口も、契約から出る物と同じである事を確かめ、それから、組の全体に署名します。
server は、署名の在る組だけを起こします。
口が誤っていても、契約に無い事は、DB の中の決まりが断ります。

版 0.0.1・研究の段階 (2026-11-27)・本番に使わない・Apache License 2.0・Python 3.12・依存なし。

紹介の頁 (日本語 / English / 中文): https://kakizawa-k.github.io/bled/ (source は [`docs/index.html`](docs/index.html))。English README: [`README.md`](README.md)。

## 試す (約 2 秒・DB は要らない)

この repository の根で:

```
python -m bled demo --no-db
```

実測: Windows 11 x64 の機械 1 台で 1.7 秒。見本の 6 操作を検査し、binary にして署名し、1 byte を変えた束が断られる事 (終了 code 33) を見せ、偽の DB で 18 要求を流します: 契約との食い違い 0。作業 dir の path を出して、残します (`--clean` で消す)。

PostgreSQL 16 が在れば (`initdb`・`pg_ctl`・`psql` が `PATH` に在るか、`--pg-bin <dir>`)、一時の DB で、DB の側の守りまで流す版:

```
python -m bled demo
```

道具が無ければ、DB なしの版に切り替わります。`python -m bled doctor` は機械を確かめ、`python -m bled new <dir>` は始めの project を書きます。

![契約から動く binary まで、と DB が守る所](docs/figures/chain.svg)

## この頁の語

- **契約** (contract): 1 つの操作を書く JSON。入力とその確かめ・分かれ・呼ぶ DB の式とその順・応答。
- **流れ** (flow): 1 つの操作の段を、図 (JSON) にした物。
- **口** (mouth): 1 つの操作を動かす小さな binary。SQL を送れない。契約に在る式を、番号で呼ぶだけ。
- **封** (seal): 検査を通った binary の組の全体への、Ed25519 の署名。実行系は、何かを読む前に、これを確かめる。
- **守り** / **網** (guard / net): PostgreSQL の中の決まり (表の権利の無い役・署名した券・行の policy・確定の時の検査)。「網を外す」= その決まりを抜いた写し。攻めが本物である事を見せる為に使う。
- **調整役** (coordinator): 仕事を割り振り、部品を作った側 (作り手) とは別に、全部の数を流し直す agent (作り手が見ていない乱数の種で)。
- **†**: 作り手だけが出した数で、調整役が流し直していない物。† の無い数は、調整役が流し直した物。

## 何が確かめて在って、何がまだか

調整役が、2026-11-29 の夕方に、この木の commit を 1 つずつ書き出して、そこで流し直した数 (行に別の日付が在る物と、† を除く)。

| 何 | 結果 |
|---|---|
| binary が、契約と流れから出る物と同じ | 23 操作の、契約と流れの全部の値の書き換え 35,429 件を、1 件ずつ**元の** binary と一緒に入れて: **通った 0**。この検査を外すと 1,991 件が通る。これは、binary を据え置いて元を変えた物の測り。元を変えて binary を出し直した物は、次の行 |
| 同じ事を 2 か所で言う所が、食い違わない | 同じ書き換えを、書き換えた物から binary を出し直して (開発者がする事)、鎖と、判を押す前に流れる全体の図の検査に通す (`repro/consistent_rewrites.py`)。2026-11-29 まで、**食い違いが 8 種、判まで通っていた**: 入口の関門・書く式・その文の中の役 / 宣言した応答の形と、成功の end が返す値 (閉じた形の応答が、利用者の email を返せた) / select の名前・`cols`・流れが読む列 / 書く式の結果から読む名前 / 文として成り立たない SQL / `built` / 門の枝の監査 / 式の番号。どれも今は断る (`tests/test_role_consistency.py`・`tests/test_contract_figure_consistency.py`・SQL は守りの DB の確かめ)。35,429 件のうち 2,499 件が今も通る。形ごとに読むと、1 か所だけに書く値・並びの入れ替え・広げる方の変更・どこも読まない札・DB の確かめが断る SQL と、開いている所 1 つ (下の `after`)。**これは決まりを足して閉じた物で、構造で閉じた物ではない**: 下の「開いている所」を見る |
| 契約と図が、同じ事を言っている | 操作の契約と、世界の契約 1 枚から、全体の図 4 種を出し直して、置かれた図と丁度同じでなければ、束も封も作らない。見本 2 つの、図の値の書き換え 971 件・1,206 件のうち、封まで通るのは、注記 (56 件・66 件) と、並びだけが違う物 (15 件・20 件) だけ: **それ以外 0** (この検査の前は、153 件・172 件が通った)。図を変えずに、世界の契約 2 つを書き換えた 361 件: 断った 351・出し直した図が元と同じに成る並びの入れ替え 10・図が違うのに通った 0 |
| 核の周りの破り | 契約の複製の攻め 300 件・重なる経路の攻め 255 件: 違う口に届いた / 封まで通った 0。契約に書いた役の確かめを、式を呼ぶ手前に出し手が出す: binary 236 個で 944 回流して、契約に無い役で呼ばれた 0 |
| package の自己検査 (`python -m bled selftest`) | PASS 17・FAIL 0 (任意の `cryptography` の有る形と無い形の両方)。登録した関門 21 個の、どれにも、その関門だけが止める誤りが在り、1 つを見えなくすると、自己検査が赤に成る。DB の要らない試験 170 本が通る (30 本は飛ばす)。PostgreSQL 16 に当てる守りの試験 23 本が通る |
| DB の側の守り (まっさらの PostgreSQL 16) | 攻め 267 種を、続けて 2 回: **通った 0**・崩れ 0。守りの権限の網を外すと 84 が通る。誤りを入れた版 32 個を 32 個とも見つける (ここまでは 2026-11-29 朝・commit b6d31f6d。守りの SQL は同じ)。確かめは、全部の式を組み立ててみて、成り立たない物も断るように成った。DB つきの見本: notes は攻め 248 で通った 0。tickets は要求 60 本 (成功 14 / 14・拒否 29 / 29)・ほかの組の行に届いた 0 |
| 流れを Python で読み、戻す (`python -m bled.decompile`) | 見本の流れ 20 個: 流れ → Python → 同じ流れ。`run` は、出し手と参照の実行系を通る (2 つ目の解釈系は無い)。[64ケースの再現試験](docs/decompile_forms.ja.md)では64件を読み戻し、生成した55件を実行。`bled emit` で同じ55件をファイルに書き出せた |
| 既に在る code を使う (C と CPython 3.12.10 の本体を、WebAssembly 経由で) | 命令 188 種の全部を、端の値 294,908 組で比べて、食い違い 0 (`repro/wasm_entry_ops.py` が、この repository だけで流す)。本体が、実行の時に Python の居ない 1 つの実行 file で動き、式 45 個の出力 3,342 byte が、WebAssembly の実行系と同じ。library の試験 163 行のうち、元と同じ結果 125 行。一番遅い行は、元の CPython の **約 5 倍遅い** (1.3 秒 対 0.26 秒) |

### 分かっている、開いている所 (隠さない)

- **信頼が、まだ code に寄り掛かっている。** 判に至る判定は、手で書いた決まり (契約の検査 42・流れの検査 33) で決まり、出し手・参照の実行系・守りの SQL が正しい事に寄り掛かる。2026-11-29 に見付けた食い違い 8 種は、決まりの書き漏れで、決まりを足して閉じた。これは設計の形ではない: 信頼の根は契約と図だけで、機械の側は固定で小さい、が本来の形。作り直している: (1) どの値も 1 か所にだけ書き、残りはそこから出す (食い違いを書けなくする) (2) 判定 = 契約と図から全部を出し直して byte で比べる (3) その小さな核を、別々に 2 回書き、両方が合う事を要る (4) binary を、出し手と code を分けた読み手で、契約と流れに読み戻して比べる。
- **呼ぶ順 (`after`)。** 契約から `after` を 1 つ消しても通り、DB の網だけが弱まる (壊れた口が、書く前の読みを飛ばせる)。順は、枝の `must` と流れも言っている。
- **機械語の出し手。** この版は、出し手の版 28 (2026-11-29 に合流) を含む。その速さと受け入れの流しは作り手の数†で、調整役はこの書き出しで流し直していない (上の命令の比べ 294,908 組は、流し直した)。
- **破りの試み。** 別々に頼んだ agent による破りの試みを 4 回当てて、38 件が見つかった。1 件ずつでなく、根の原因で閉じている途中。全部の一覧と数を載せた技術報告を、準備している。
- **契約と図。** 図は、どの塊がどの表を読む / 書くかを言い、どの式が、とは言わない: 操作の契約の、図に写る欄の書き換え 158 件のうち、断った 115・通った 43 (出し直した図が同じ物。どれも、1 つの式から表を消したが、同じ塊のほかの式が、その表に触っている)。世界の契約の置き場は仮 (`figures/world.json`) で、形の定義の file と専用の誤りの code が、まだ無い。`bled figures emit` の命令も、まだ無い。
- **DB の側の守り。** 管理者の側の変更 (設定・付与・組み込みの関数の差し替え) は、見付けて入口を閉じるが、防ぎはしない。監査の行の、自由な欄の key は、まだ縛っていない。詳しくと、手で書いた一覧の残りは [`docs/guard.ja.md`](docs/guard.ja.md)。
- 登録した関門 21 個のうち 10 個は、まだ、出し直しとの比べでなく、形や一覧の照合。
- 券の役の欄が null・数・真偽の時は、403 でなく 500 で終わる (式は呼ばれない)。
- 機械語の実行系と 1 つの実行 file は、**Windows x64 だけ**。Linux の実行 file は、作り手の数†。
- **CI: 最初の流し (2026-11-28・手で起こした) は赤**で、本物の不具合を 1 つ見付けた (直した): 任意の `cryptography` の package が無いと、封の道具が、空の署名の鍵を受けていた。[2 回目の CI](https://github.com/kakizawa-k/bled/actions/runs/46024884691) では Windows と Linux が通った。macOS では package の自己検査のうち実行可能な項目が通り、測定ツールが子プロセスを識別する検査で失敗した。後続の単体テストは未実行。詳しくは [`docs/status.ja.md`](docs/status.ja.md)。
- source の注記の一部は日本語です。利用者に出る文は、`BLED_LANG` で英語 / 日本語を選べます。
- 例外の命令の変換は、まだ無い。thread は、共通の入口が、まだ受けない。

日付つきの全部: [`docs/status.ja.md`](docs/status.ja.md)。問いと答え: [`docs/faq.ja.md`](docs/faq.ja.md)。数を出し直す: [`docs/reproduce.ja.md`](docs/reproduce.ja.md) と `repro/`。

## 今どこまで出来ていて、どこを手伝ってほしいか

土台は動きます: 契約と図を正本にする事・正本から出し直して丁度同じ binary だけを通す事・封をした置き場・DB の側の守り・既に在る C の code (CPython を含む) を、決まった規則の変換で使う事。出来ていないのは、主に、最適化と、広さです。そこを、手伝ってほしいです。

- **速さ。** 変換した CPython は、一番遅い試験の行で、約 0.7 秒掛かります (元は 0.26 秒)。機械語の出し手の版 28 が、この木に入りました (2026-11-29・Windows x64 の 1 台で測った)。その出し手の受け入れの検査は、2 つが開いています ([`docs/status.ja.md`](docs/status.ja.md) を見る)。
- **既に在る backend の全体。** 変換した code は、まだ、thread・process・socket を持ちません。Rust で書かれた拡張は、一部しか通りません。
- **出し手**が拒否したのは公開した64ケースのうち9件です。[形式別の対応表](docs/decompile_forms.ja.md)に入力と結果があります。
- **ほかの機械。** 性能値は Windows x64 の 1 台で測りました。Linux と macOS で同条件の性能測定が残っています。
- **破る事。** 今までに見付かった破れを、全部、数と一緒に載せた技術報告を、準備しています。出るまでは、[`docs/status.ja.md`](docs/status.ja.md) に、開いている所を書いて在ります。新しい破れが、一番役に立つ貢献です。報せ方は [`SECURITY.md`](SECURITY.md) に。
- **比べる相手と、人。** 契約と図が、code より確かめやすいかを、まだ誰も測っていません。同じ操作を、普通の言語で書いて、同じ守りの後ろに置いた物との比べも、まだです。

最初に読む物: [`docs/status.ja.md`](docs/status.ja.md) (開いている所と、その原因) と [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## 目指す所

Bled は backend の言語として始めましたが、考え方は backend に限りません。契約と図で書ける program なら、どれも同じ形で確かめ・訳し・速くできます。ほかの言語で既に書かれた code も、WebAssembly を通して乗り移れます。目指すのは、今の Python と同じ広さに届く 1 つの言語です: server の backend・基盤・機器と通信の規格・AI の処理まで。Python と同じく、そこへは主に、C・Rust・Python に既に在る library を書き直さずに引き継いで届きます。Python と違って、どの program も同じ確かめの下に置かれ、置き換える code より速く動く事を目指します。

これは方向で、この repository の説明ではありません。今在る物とこれからを、表に分けます。

| 領域 | 今 (この repository) | これから |
|---|---|---|
| Web の backend (PostgreSQL の上の HTTP の操作) | 契約・流れ・出し手・判を押した store・DB の側の守り・見本 2 つ | 実の製品 1 つを、全部の操作と定期実行ごと、端から端まで移す |
| 既に在る code を使う | C と CPython 3.12 を WebAssembly 経由で (命令 188 種を 294,908 組で比べて食い違い 0)。82 の形式の小さな関数を読んで動かす (層 1〜3) | native の部品を持つ外の Python の package (研究の build で、その製品が使う module の大半が、もう import できる)。訳した code の thread・socket・DB の driver |
| 言語の間で訳す | Rust と C の関数を、単独で動く Python と JavaScript に出し、元と比べる (層 4 の見本) | module 全体を、状態と誤りごと |
| 速さ | Windows x64 の機械語。一番遅い試験の行は 約 0.7 秒 (CPython は 0.26 秒)。実の Rust の app は、最適化した Rust の 2〜3 倍遅い | 置き換える物より速く: まず CPython の 2 倍、次に Rust や Go と並ぶ |
| 動く所 | 機械語は Windows x64。参照の実行系は Python 3.12 が動く所ならどこでも | Linux x86-64 と ARM の機械語 |
| 基盤・機器・通信の規格 | まだ無い | OS の service・通信の規格・microcontroller。どれも、時間・memory・故障の契約つきで |
| AI の処理 | この repository には無い | model と、その入出力を、同じ契約と判の下に |

### 一段ずつ、言う前に確かめる事

- **信頼。** 判を押すかが、手で書いた確かめの決まりに寄り掛からない事。作り直している途中です: どの値も 1 か所に書いて残りはそこから出す・判定は全部を出し直して byte で比べる・その小さな核を別々に 2 回書く。「分かっている、開いている所」を見てください。
- **実の製品で同じ振る舞い。** 移した製品を、元と同じく触ると、記録した要求の全部で同じ結果に成る事。
- **速さ。** 置き換える code と同じ入力で、Linux と Windows で測ってから言う事。
- **外からの見直し。** 本番で使えると言う前に、独立した監査か、破りへの公開の報奨を通す事。
- **書く手間。** 契約を書いて見直すのに掛かる時間を、同じ変更の code の review と比べて測る事。
- **新しい領域ごとに。** その領域の故障 (実時間・memory の上限・機器の故障) を、code より先に契約として書く事。

## どの命令が、どこで動くか

| 命令 | Windows x64 | Linux x86-64 | macOS |
|---|---|---|---|
| `contract`・`flow`・`emit`・`conform`・`chain`・`seal`・`run`・`decompile`・`demo --no-db` (参照の実行系・Python) | 動く | CI の package 自己検査が通った (機械語の 1 項目は対象外) | CI の package 自己検査が通った (同じ 1 項目は対象外)。単体テストは未実行 |
| 機械語の実行系・`runtime build`・1 つの実行 file | 動く | 動かない (作り手の Linux の実行 file†) | 動かない |
| `guard`・DB つきの `demo` | 動く (PostgreSQL 16) | 流し直していない | 試していない |

## Bled とは

1. **正本は、code でなく、契約と図。** 識別子は機械が振る。`docs/concept.ja.md`。
2. **操作の本体は、model が書く口。** 契約が宣言した式しか呼べない。`docs/architecture.ja.md`。
3. **誤った・悪い口を止めるのは DB**: 口の役に表の権利が無い・署名した券を DB の中で確かめる・組の境は行の policy・確定の時に、状態の変化を監査の記録と比べる。`docs/guard.ja.md`。
4. **契約と図に合う binary だけが動く**: 検査の鎖の終わりに封が在り、実行系が機械語で確かめる。`docs/guarantee.ja.md`。
5. **翻訳と逆コンパイル**で、既に在る code を渡す。写しは、同じ入力で同じに動く時だけ受ける。`docs/translate.ja.md`・`docs/inherit.ja.md`・`docs/decompile.ja.md`。
6. **測り方の決まり**: 線を結果の前に決める・作り手の確かめを信じない・検査に、わざと誤りを入れて確かめる。`docs/measurement_rules.ja.md`。

## 置き場

| file | 中身 |
|---|---|
| `docs/install.ja.md`・`docs/quickstart.ja.md`・`docs/tutorial.ja.md` | 今日流せる物を、1 段ずつ |
| `docs/concept.ja.md`・`docs/architecture.ja.md`・`docs/guarantee.ja.md`・`docs/guard.ja.md` | 作り |
| `docs/translate.ja.md`・`docs/inherit.ja.md`・`docs/decompile.ja.md`・`docs/whole_figures.ja.md`・`docs/gpu.ja.md` | ほかの道具と測り |
| [元の言語の取り込みと実行結果](docs/layer1-inputs.ja.md) | 82件の入力例、元の処理系とBledの比較結果、再現手順 |
| [レイヤー3の分野別変換表](docs/layer3-matrix.ja.md) | 82入力×82出力の生成と独立した処理系での観測結果 |
| [レイヤー2の任意最適化](docs/layer2-native.ja.md) | 規則の採否と、元処理系・従来版・採用版の82件の実行時間 |
| `docs/reference_*.ja.md` | 欄・段・規則の番号・終了 code・命令の全部 |
| `docs/measurement_rules.ja.md`・`docs/playbook.ja.md`・`docs/for_agents.ja.md` | 数の出し方と確かめ方 |
| `docs/status.ja.md`・`docs/faq.ja.md`・`docs/reproduce.ja.md` | 状態・問い・出し直し |
| `examples/notes/`・`examples/tickets/` | 6 操作と 14 操作の見本 |
| `repro/` | 出し直せる数ごとに 1 本の脚本 |

主な文書には、日本語の対 (`*.ja.md`) が在ります。英語が正本です。`CONTRIBUTING.md`・`SECURITY.md`・`examples/` の下の README・`bled/wasm_entry/PROFILE.md` は、英語だけです。

## 引き方と credit

- **この software を使う・配る時** (そのまま、または変えて。商用も含む): Apache License 2.0 の下で、してよい。私たちにとって大事な条件は 1 つ: **私たちの物から来ている、と書く事**。写しと、そこから作った物の全部に、`LICENSE` と `NOTICE` を付けて配ってください。`NOTICE` に「Based on Bled by Blendix Inc. M&K」の 1 行が在り、license の 4 節 (d) が、その帰属の表示を、一緒に運ぶ事 (NOTICE の file・文書・または、作った物が第三者の表示を出す所) を求めています。file の中の著作権と帰属の表示を残し (消さない)、変えた file には、変えた事を書いてください。
- **論文や記事で触れる時**: この repository を引いてください (形は [`CITATION.cff`](CITATION.cff))。技術報告 (Shunichi Matsuda・Keigo Kakizawa、"Admitting Only Re-Emittable Binaries: Contracts and Whole-System Diagrams as the Source of Truth for Model-Written Backends, and What Three Adversarial Rounds Found") は準備中です。出た時に、`CITATION.cff` が、それを指す様にします。
- **技術報告** は、出た時に、software とは別の license、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) にします (credit を書けば、再利用できます)。

## 作り方

Bled は、言語模型を使って作りました。構想・目標・受け入れの基準は著者が決め、設計の案は、1 つずつ、著者が採るか退けるかを決めました。実装・実験と測り・敵対の読み・この文書の最初の下書きは、言語模型の agent が、役ごとに別の文脈で行いました: 数字を流し直す調整役は Claude Fable 5.2、作り手・攻め手・読み手は Claude Opus 5.5 と Claude Sonnet 5.5 の agent です (Anthropic の模型)。これらの役の全部が、同じ系統の模型です。これは、証拠の限りです (準備中の技術報告に、その事と、やり方を書きます)。内容の責任は、著者が負います。

## license と連絡先

Apache License 2.0: [`LICENSE`](LICENSE) と [`NOTICE`](NOTICE) を見てください。穴の報せ: [`SECURITY.md`](SECURITY.md)。連絡先: info@blendix.net。repository: https://github.com/kakizawa-k/bled。貢献した人: [`CONTRIBUTORS.md`](CONTRIBUTORS.md)。

作った者: Blendix Inc. M&K。会社: https://blendix.net 。GitHub: https://github.com/kakizawa-k ・ https://github.com/msblendix 。
