# 他言語の断片をBledで読む

[English](grammars.md) · [使い方](../README.ja.md) · [移行した文法](../library/fragments.blg) · [追加した文法](../library/surface.blg)

```powershell
.\bin\bledc.exe ingest list
.\bin\bledc.exe ingest read javascript tests\fee.js.txt --out unit.json
.\bin\bledc.exe ingest verify javascript tests\fee.js.txt unit.json
.\bin\bledc.exe grammar check library\fragments.blg
.\bin\bledc.exe grammar parse library\surface.blg javascript tests\fee.js.txt
.\bin\bledc.exe grammar compile library\surface.blg --out rules.json
```

`ingest read` は言語名、処理方式、木を持つ `bled.source/1` を出力します。`verify` は入力を再解析し、JSONの値を比較します。終了コードは一致0、不一致1、読取りエラー2です。`ingest batch FILE.json` には `language` と `source` を持つ配列を渡します。各項目に `unit` があれば比較結果、なければ読取り結果を返します。512件かつ合計1 MiBが上限です。

[別の言語への出力](translation.ja.md) には `translate` を使います。54言語で追加99書式を優先して調べ、一致した場合は `bled-pattern` の木を生成します。

## 対応範囲

- 旧 Bled の公開版の `ingest/profiles.py` と参照先16ファイルから31種類の断片文法を移しました。元の規則に対して字句クラスと省略の扱いをBled向けに変換しました。
- 48種類は新しく書いた部分文法です。例えば JavaScript の特定の関数・矢印関数と比較式を読みます。各言語全体の構文、型検査、実行環境の一致は対象外です。この79種類で生成する `bled-fragment` の木は元の Tree-sitter や Lark の木と異なる場合があります。
- Ladder と XSLT は制限付き XML として扱います。要素名、属性名、名前空間の接頭辞に日本語など XML 1.0 の名前に使える文字を受け付けます。外部実体や DTD は読みません。Python は Bled の流れを表記する限られた形式です。どの入力も外部の処理系には渡しません。
- 入力はUTF-8、1件256 KiBまでです。断片は終端まで照合します。曖昧な場合は同じ終端位置に最初に達した規則を採ります。解析段数64、状態数256、1回の解析の計算予算100,000です。G-code は空行を除き1,024ブロックまでです。

## 入力を変えて値を比べる

```powershell
.\bin\bledc.exe observe javascript tests\fee.js.txt --inputs tests\amounts.json
.\bin\bledc.exe observe --batch tests\observations.inputs.json
```

最初の例は金額 `[0,99,100,101]` に対して `[false,false,true,true]` を返します。ソースから比較対象としきい値を読み取ります。`--inputs` を省略すると、値の計算をせずに処理の種別と引数を確認できます。`--batch` では `language`、`source`、`inputs` というキーを持つ配列を読みます。1回256件、2 MiBまでです。1件あたりの入力は2,048個、結果は1 MiBまでです。

`observe` の対象は `ingest` が読めるものの一部です。完全な文の形、変数、演算、範囲を照合してから、[規則](../library/observations.json) と専用の変換器で基本33種類と追加10種類の処理に分けます。整数の比較、金額の桁数と丸め、行の選択、波形、配列の一部分の更新などをBledで計算します。外部機器の制御、実DB操作、他言語の汎用的な実行は行いません。[試験入力](../tests/observations.inputs.json) と [期待結果](../tests/observations.expected.json) は旧版の公開データから移したもので、コンパイラには埋め込みません。

## 自分の文法を書く

```text
profile threshold
start: "check"i NAME (">=" | ">") INT ";"?
```

`check amount >= 120;` を読める例です。`profile 名前` と、その下に1行1規則を書きます。`start` が必須です。`#` で始まる行はコメントです。引用符内は JSON 文字列、末尾の `i` は ASCII の大小を無視、`|` は選択、`(...)` はまとめ、`?` は直前の省略を表します。未定義名、循環、空になる規則、過大な展開を拒否します。規則内のグループは16段、選択肢128個、1列256要素までです。

`NAME`、`INT`、`SIGNED_INT`、`SIGNED_NUMBER` は組込みです。その他は `@CURRENCY` のように書きます。[字句クラスの実装](../src/terminals.bled) と同梱文法が一覧です。大文字だけの規則名は1個の終端を包むときに使います。`grammar compile` のJSONには展開後の規則が入ります。`grammar parse` はテキスト文法を直接コンパイルして解析します。

## 流れを読みやすい形式と交換する

```powershell
.\bin\bledc.exe view export examples\notes\op_0000000a01.flow.json --out review
.\bin\bledc.exe view import review\flow.py.txt --meta review\meta.json --out again.json
```

`flow.py.txt` はレビュー用です。`meta.json` も一緒に保持してください。正本はプロジェクトの契約、流れ、全体図と式番号です。書き戻した内容を採用するときは、別の作業コピー上でその契約と一緒に検査します。
