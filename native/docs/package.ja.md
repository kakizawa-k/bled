# Bled で配布用 ZIP を作る

[English](package.md) · [コンパイラーと値処理](words.ja.md) · [目次](../README.ja.md) · [変更と出典](../NOTICE)

`package` は配布するファイルを列挙し、固定した順番で無圧縮 ZIP を作ります。作成、検査、照合とも Bled の実装です。Python、外部の ZIP 作成ツール、ネットワーク接続は不要です。例は Windows の `Bled-words` フォルダーで実行します。Linux では `.\bin\bledc-words.exe` を `./bin/bledc-words`、`win64` を `linux64` に置き換えてください。スラッシュ区切りの相対パスを両OSで使えます。

## サービスを渡す

~~~powershell
.\bin\bledc-words.exe package service examples/notes.bled --list
.\bin\bledc-words.exe package service examples/notes.bled --out notes.zip
.\bin\bledc-words.exe package check notes.zip
.\bin\bledc-words.exe package service examples/notes.bled --compare notes.zip
~~~

`--list` は格納名、サイズ、位置、実行権と合計バイト数を JSON にして表示します。サービスは通常のコンパイルと同じ検査を通したうえで `Bled-service/service.bled` と4点の利用条件を入れます。入力はサービスファイルまたはプロジェクトのディレクトリです。周辺の模擬DBや要求ファイルを集めません。定義内のSQL、説明、例示データも公開可能か中身を確認してください。

`--out` は新しい `.zip` ファイルを作り、読み直して同一性を確かめます。`--compare` は現在の入力から全バイトを作り直して比べます。入力が変わっていれば比較は失敗します。どちらも成功すると `matched` が真になります。既存ファイルは上書きしません。

## アプリを渡す

~~~powershell
.\bin\bledc-words.exe package app win64 mock examples/tickets.bled --kit . --out tickets.zip
.\bin\bledc-words.exe package app win64 mock examples/tickets.bled --kit . --compare tickets.zip
.\bin\bledc-words.exe package app linux64 tool src/core.bled tests/language.bled --out tool.zip
~~~

`Bled-app` に対象OSのオブジェクト、`project.json`、CMake の構築手順と4点の利用条件を入れます。`--kit` はその対象OS用の信頼する配布フォルダーを指定し、静的ライブラリも加えます。省略すると受け手が[リンク用ライブラリ](words.ja.md)を用意します。`tool` には複数のファイルまたは `--source-dir src` を指定できます。`mock` は模擬応答用です。

信頼できる配布元と確認できた場合だけ、展開した `Bled-app` に移って結合してください。Windows で付属のライブラリを使う手順です。

~~~powershell
$lib = (Resolve-Path -LiteralPath .\lib\BledValues-1-words.lib).Path
cmake -S . -B out -A x64 "-DBLED_VALUES_ARCHIVE=$lib"
cmake --build out --config Release
.\out\Release\bled-app.exe --method GET --path /unknown
~~~

Linux用のライブラリを含む模擬アプリでは、次の手順を使います。

~~~sh
cmake -S . -B out -DCMAKE_BUILD_TYPE=Release "-DBLED_VALUES_ARCHIVE=$PWD/lib/libbledvalues1_words.a"
cmake --build out
./out/bled-app --method GET --path /unknown
~~~

上の tickets では存在しない経路への応答が404になります。付属の例にある追加試験を使う場合は、実行時に `--cases` で JSON ファイルのパスを指定します。

## コンパイラーとソースをまとめる

~~~powershell
.\bin\bledc-words.exe package compiler win64 . --list
.\bin\bledc-words.exe package compiler win64 . --out compiler.zip
.\bin\bledc-words.exe package check compiler.zip
.\bin\bledc-words.exe package compiler win64 . --compare compiler.zip
.\bin\bledc-words.exe package source ../Bled-source --out source.zip
.\bin\bledc-words.exe package source ../Bled-source --compare source.zip
~~~

`compiler` は同じ版の `Bled-words` または `Bled-words-linux`、もしくは [Release でインストールした構成](words.ja.md)を使います。対象OSに一致するコンパイラー、静的ライブラリ、再構築用ソース、スキーマ、公開例、テスト、英語と日本語の説明書や通知を含めます。Windowsの実行ファイルは `bin/bledc-words.exe`、Linux は `bin/bledc-words` です。

`source` には `native`、`bled`、`examples`、`LICENSE`、`NOTICE` のある公開のソースルートを指定します。初回用のC17ソース、C++版、Bledソース、構築手順、試験、文法やスキーマ、公開例を含みます。公開例の `dev.db.json` はテスト用データです。実行ファイルと Python ソースは含みません。初回の手順は [words](words.ja.md) を参照してください。

格納する名前は [許可するパスの一覧](../src/package_paths.bled)にあります。`--list` でも確認できます。指定したフォルダー内にある個人用の追加ファイルを再帰的に探しません。入力は正規の公開ツリーを使い、実行中にファイルやディレクトリを差し替えないでください。名前が同じでも内容の公開可否は別途確認が必要です。

### 一覧を維持する

保守時は [Bledの開発コマンド](development.ja.md) の `dev catalog --root 公開ソース --out names.bled` で一覧を出力します。通常の配布処理は確認済み一覧だけを読みます。差分を確認し、`native/src/package_paths.bled` を更新したら `dev bootstrap` と `bled-dev check` で再構築と試験を行います。標準版のBTO1で同じ一覧を作る場合は次の互換手順を使えます。

~~~sh
bledc build-tool native/src/core.bled native/src/source_path.bled native/src/package_catalog.bled native/tools/package-list.bled --out names.bto
bledvm names.bto . reviewed.bled
~~~

## 静的ライブラリ

Release のインストール用には Bled がライブラリの目次を作り直します。Windows は2つの目次の一致、Linux は1つの目次と実際の格納位置、双方で23の呼出し名を確認します。格納名、所有者、時刻を固定し、対応する MSVC の Release 形式では CodeView のオブジェクト名に含まれるビルド場所を `entry.obj` に変えます。開発ツールのデバッグ用ライブラリはビルドフォルダーに留めます。

~~~powershell
.\bin\bledc-words.exe runtime archive win64 lib/BledValues-1-words.lib --out next.lib
.\bin\bledc-words.exe runtime archive win64 next.lib --compare lib/BledValues-1-words.lib
~~~

値処理だけを今の Bled ソースから作り直すには、次のように指定します。入手元を信頼する同版のライブラリを使います。OS接続部の変更は反映しません。付属のソースのままなら2番目の照合が通ります。`values/src` を変更した場合は `--compare` で `next-values.lib` を指定し、同じ結果をもう一度生成できることを調べます。

~~~powershell
.\bin\bledc-words.exe runtime rebuild win64 lib/BledValues-1-words.lib values/src --out next-values.lib
.\bin\bledc-words.exe runtime rebuild win64 lib/BledValues-1-words.lib values/src --compare lib/BledValues-1-words.lib
~~~

Linux では `runtime archive linux64 lib/libbledvalues1_words.a --out next.a` の形式です。対応はこの版の構築手順で作った静的ライブラリに限定しています。OS の接続部をコンパイルしたツールや作業場所によってオブジェクトの長さ、時刻欄や補助情報に違いが残る場合があります。実行ファイルの出所を保証したり、あらゆる私的情報を検出したりする機能はありません。

## 検査の範囲

- `package check` は展開も実行もしません。Bled用の固定形式に対して、2つのファイルヘッダー、CRC-32、ファイル名、権限、順序、オフセット、末尾、必要なファイルと同じ版の通知を確認します。OSに対応する実行ファイルやオブジェクトの先頭、同梱ライブラリの形式も確認します。各公開名について、目次が指定したオブジェクトが実際に定義を持つことを、シンボル表と文字列表から調べます。MSVC の共通データも含みます。個々の命令の動作は検査の対象外です。
- 構造が一致しても内容を信頼できるとは限りません。CRCを再計算した変更を検出するには、信頼できるソースとコンパイラーで `--compare` を使います。これらの手順で署名や利用承認は行いません。`approved` は常に偽です。
- 無圧縮、1〜2,048ファイル、1件16 MiB以下、全体32 MiB以下、1980年1月1日、アルファベット順のASCIIパスという形式です。一般のZIP、圧縮済みの配布物、暗号付き、ZIP64、シンボリックリンクは対象外です。実行権を維持できる展開ツールを使ってください。
- [ZIP の仕様](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)、[PE と COFF](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#archive-library-file-format)、[CodeView](https://github.com/microsoft/microsoft-pdb/blob/master/include/cvinfo.h#L3068)、[GNU ar](https://sourceware.org/binutils/docs/binutils/ar.html)、[ELF のシンボル表](https://gabi.xinuos.com/elf/05-symtab.html)を参照しています。Blood から利用した処理を [NOTICE](../NOTICE) に、MIT の全文を [ライセンス](../licenses/Blood-MIT.txt)に収録しています。
