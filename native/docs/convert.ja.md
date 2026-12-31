# COBOLの整数計算をBledで検証する

この例では割引後の金額と配送地域から送料を求めます。元のCOBOLを編集可能なJSONにし、Bledの試験とアプリ、処理図、オフラインのWebページを生成します。自作の見本の比較元はGnuCOBOL 3.1.2で実行した結果です。実行のたびにCOBOLコンパイラーを起動する必要はありません。

## 見本を動かす

信頼する開発キットの `bin` が見える場所で作業します。以下の `bled-dev` はWindowsでは `.\bin\bled-dev.exe`、Linuxでは `./bin/bled-dev` に置き換えます。引数に `--out` を使う場合は未使用の名前を指定します。既存の成果物は `--compare` で再生成して比較できます。

~~~text
bled-dev run convert sample --out Orders
bled-dev run convert sample --compare Orders
bled-dev run convert cobol Orders/shipcalc.cob --out plan.json
bled-dev run convert run plan.json --inputs Orders/inputs.txt --against Orders/reference.txt --out check.json
bled-dev run convert emit plan.json --out back.cob
bled-dev run convert cobol back.cob --compare plan.json
bled-dev run convert build plan.json --inputs Orders/inputs.txt --against Orders/reference.txt --source Orders/shipcalc.cob --variant Orders/variant.json --out Shipping
bled-dev convert-check Shipping NativeRun
~~~

`Shipping/index.html` をWebAssembly対応のブラウザーで開きます。最初の例は注文額5,999円、割引額1,000円、地域1です。割引後4,999円に基本送料600円と地域加算250円がかかります。入力例の「5,000円」を選ぶと、基本送料が0円になり、地域加算250円が残ります。判定を選ぶと該当行まで戻れます。入力例にない注文は比較元なしと表示されます。

画面内の「変更後」に切り替えると基準額が5,500円になります。「照合結果」の「差分のみ」から18件の違いを確認できます。元の条件に戻し「1円の差を試す」を押すと、ブラウザー内の比較元1行だけを変更できます。「比較元を戻す」で解除します。結果の表示と保存にはページ内のJavaScript、計算にはBledで生成したWebAssemblyを使用します。ページの実行にはローカルのブラウザーだけを使い、外部サービスは必要ありません。

## 計算条件を変更する

`plan.json` を別名で保存して条件や代入を編集します。共通表現 `bled.integer-flow/1` の `fields` は項目名と桁数、`inputs` と `outputs` は表示順です。`body` の `set` は代入、`if` の `test` は左辺・比較記号・右辺の配列で、分岐先は `then` と `else` です。読込時は未宣言・代入前の参照を拒否します。

次の2件は終了1を期待します。変更した条件と比較元を組み合わせた場合は18件、比較元だけを1円変えた場合は11行目の1件に違いが出ます。最後は変更後のCOBOLで得た比較元を使い、終了0になります。入力や書式が不正なときやビルド前の照合に失敗すると終了2です。

~~~text
bled-dev run convert run Orders/variant.json --inputs Orders/inputs.txt --against Orders/reference.txt --out differences.json
bled-dev run convert run plan.json --inputs Orders/inputs.txt --against Orders/one-yen.txt --out one-yen.json
bled-dev run convert run Orders/variant.json --inputs Orders/inputs.txt --against Orders/variant.txt --out edited.json
~~~

`convert build` は、全件が一致した場合に生成します。任意の `--source` は計画と同一の処理に限り、指定時は元のソースも配布物とページに入ります。省略時は共通表現から書き戻したCOBOLが表示されます。任意の `--variant` は入出力と項目定義を維持する別の計画です。ページ内で切り替えられるのは事前に生成した版です。入力や原文には配布してよいデータだけを使ってください。

## Windows、Linux、ブラウザーを照合する

両OSで同じ入力から上記の手順を実行します。`convert-check` は作成した配布物の全項目を再生成してから、別の新規フォルダーで、そのOS用に生成したアプリを実行します。末尾の行を壊した場合は途中出力がないことも確認します。入力と出力は開発キット直下の別々のフォルダーです。検査中に別の処理がファイルを書き換えない、手元の管理された作業場所を使用します。

初期条件・未変更の状態で「照合結果」の「結果を保存」を使って `browser-results.json` を取得します。両OSの `NativeRun` をそれぞれ `WinRun` と `LinuxRun` として同じ開発キットに集めて、次を実行します。

~~~text
bled-dev run convert compare Shipping WinRun LinuxRun browser-results.json
~~~

比較器はファイルと入出力の一致を調べます。記録を作成した環境の認証、署名、第三者検証は行いません。ブラウザーを使わない開発用試験は `bled-dev test --only data` で実行できます。

## 入出力と対応範囲

1行が1注文です。入力は固定幅の半角数字を空白1個で区切り、最後の行も改行します。出力はコロン区切りです。単独の生成アプリでは `bled-app 005999 001000 1` で `00:004999:0850` が得られます。割引超過は11、対象外の地域は12で、両方なら11を優先します。

- 自由形式の1プログラムで、識別部、データ部、作業記憶節、手続き部を順に記述します。対応する項目はレベル01の符号なし `PIC 9` を1～8桁です。
- 先頭の `ACCEPT`、`MOVE`、`ADD`、`SUBTRACT`、`COMPUTE` の二項の加減算、`IF` と `ELSE` と `END-IF`、末尾の数値の `DISPLAY` と `STOP RUN` に限ります。代入時は絶対値の下位桁を残します。
- 入出力は各1～6項目、最大14項目、64文、条件24件、入れ子6段、256行の入力です。入力ファイルはそれぞれ64 KiBまでです。ビルド時の仮想実行も既存の実行予算の範囲で行います。
- 固定形式、小数、符号付き項目、外部ファイル、SQL、COPY、反復、外部呼び出しを扱いません。一般のCOBOL処理系や任意のプログラムの意味の一致を保証しません。新しいプログラムでは、元の環境で同じ入力を使って比較元を別途用意します。
