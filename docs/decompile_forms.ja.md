# Python表現のどの形式をBledのバイナリで実行できるか

Windows x64・CPython 3.12.13で、**64/64件**が元と同じフローに読み戻せました。内部の出し手は**53件**のBLEXバイナリを生成し、**53件すべて**が参照VMで期待した応答を返しました。公開コマンド `bled emit` も同じ**53件**を書き出し、それぞれ実行したバイナリとバイト単位で一致しました。

測定日は2026-11-28、公開コミット `9369965` に手続き内の値なし `return` をCLIで受け付ける修正を加えて測定しました。過去の23/64と52/64は、出し手の拡張前と拡張後の記録です。当時の64入力の全一覧は特定できなかったため、今回は追試できる64ケースを新たに固定しました。結果は以下の入力と文脈での実測です。旧集計との行単位の対応は未確認です。

公開コミット `9369965` のクリーンなコピーに修正と検証ケースを適用した独立の追試でも、全64行の判定が一致しました。追加の分岐テスト（種 `68427921`）では、`bled emit` が書き出したファイルを読み直して実行しました。同じ手続きが、入力32では値なしの早期 `return` でJSONの `null` を返し、入力33では整数33を返しました。

## 再現方法

リポジトリのルートで次のコマンドを実行します。Python標準ライブラリだけで動きます。

```sh
python -X utf8 -B repro/decompile_forms.py --check-docs
python -X utf8 -B repro/decompile_forms.py --json
```

1行目は全ケースを再実行し、日英両方の表と照合します。2行目は、各ケースの期待値・判定・拒否理由をJSONで出力します。[全ケースの入力と期待値](../repro/_decompile_forms.py)と[検証スクリプト](../repro/decompile_forms.py)を同梱しています。

| 列 | `yes` とする条件 |
|---|---|
| 読み戻し | 見本のフローのヘッダーを使ってPython表現を読み、フローを再びPython表現にして読み直したとき、正規化したJSONが一致する。真偽値・整数・小数を区別し、生のフローを埋め込む代替表現は使わない。 |
| 内部生成 | 読み戻したフローから出し手がBLEXバイナリを生成する。 |
| CLI | `bled emit` が契約とフローの検査を通し、「内部生成」と同一のバイト列をファイルに書く。 |
| 実行 | 参照VMが生成物を検証して正常終了し、HTTP 200、型を含めて期待したJSON本文、期待したDB呼び出しを返す。 |

`no` はその段階での拒否、ハイフンは生成物がなく実行に進めなかったことを示します。各ケースは見本の `GET /notes` 契約に使用するライブラリ部品を宣言し、偽DBから固定の1行を受け取ります。応答にはその行と、ケースごとに事前指定した期待値の両方を含めます。コンテキスト取得の次にテナント `t1` を引数に `list_notes` を1回呼ぶことも検査します。対象はコンパイラと参照VMです。署名、ネイティブ実行、実DBは別の検査です。

## 形式別の結果

| # | 形式ID | 検証したPython表現の抜粋 | 読み戻し | 内部生成 | CLI | 実行 |
|---:|---|---|---|---|---|---|
| 1 | `const.none` | `value = None` | yes | yes | yes | yes |
| 2 | `const.bool` | `value = False` | yes | yes | yes | yes |
| 3 | `const.int` | `value = 17` | yes | yes | yes | yes |
| 4 | `const.text` | `value = 'notes'` | yes | yes | yes | yes |
| 5 | `const.float` | `value = 1.5` | yes | no | no | - |
| 6 | `const.list` | `value = flow.c([3, 1])` | yes | no | no | - |
| 7 | `local` | `x = 11`<br>`value = x` | yes | yes | yes | yes |
| 8 | `attribute` | `value = user.tenant_id` | yes | yes | yes | yes |
| 9 | `subscript` | `value = ['a', 'b'][1]` | yes | yes | yes | yes |
| 10 | `list` | `value = [2, 'x']` | yes | yes | yes | yes |
| 11 | `dict` | `value = {'n': 4}` | yes | yes | yes | yes |
| 12 | `setitem` | `value = {'n': 1}`<br>`value['n'] = 3` | yes | yes | yes | yes |
| 13 | `cmp.eq` | `value = 2 == 2` | yes | yes | yes | yes |
| 14 | `cmp.ne` | `value = 2 != 2` | yes | yes | yes | yes |
| 15 | `cmp.lt` | `value = 3 < 2` | yes | yes | yes | yes |
| 16 | `cmp.le` | `value = 3 <= 3` | yes | yes | yes | yes |
| 17 | `cmp.gt` | `value = 3 > 2` | yes | yes | yes | yes |
| 18 | `cmp.ge` | `value = 2 >= 3` | yes | yes | yes | yes |
| 19 | `cmp.in` | `value = 'a' in ['b', 'a']` | yes | yes | yes | yes |
| 20 | `cmp.not_in` | `value = 'a' not in ['a']` | yes | yes | yes | yes |
| 21 | `identity.none` | `value = user is None` | yes | yes | yes | yes |
| 22 | `identity.not_none` | `value = user is not None` | yes | yes | yes | yes |
| 23 | `identity.object` | `xs = [1]`<br>`value = xs is xs` | yes | no | no | - |
| 24 | `identity.not_object` | `xs = [1]`<br>`ys = [1]`<br>`value = xs is not ys` | yes | no | no | - |
| 25 | `bool.and` | `value = 'left' and 'right'` | yes | yes | yes | yes |
| 26 | `bool.or` | `value = '' or 'right'` | yes | yes | yes | yes |
| 27 | `bool.not` | `value = not (3 == 3)` | yes | yes | yes | yes |
| 28 | `conditional` | `value = 'yes' if 1 < 3 else 'no'` | yes | yes | yes | yes |
| 29 | `if.truthy` | `if [1]:`<br>`value = 'yes'`<br>`else:`<br>`value = 'no'` | yes | yes | yes | yes |
| 30 | `if.compare` | `if 3 < 2:`<br>`value = 'yes'`<br>`else:`<br>`value = 'no'` | yes | yes | yes | yes |
| 31 | `method.lower` | `value = 'Ab'.lower()` | yes | yes | yes | yes |
| 32 | `method.strip` | `value = ' ab '.strip()` | yes | yes | yes | yes |
| 33 | `method.split` | `value = 'a:b'.split(':')` | yes | yes | yes | yes |
| 34 | `method.replace` | `value = 'aba'.replace('a', 'x')` | yes | yes | yes | yes |
| 35 | `method.startswith` | `value = 'abc'.startswith('ab')` | yes | no | no | - |
| 36 | `method.endswith` | `value = 'abc'.endswith('bc')` | yes | yes | yes | yes |
| 37 | `method.count` | `value = 'ababa'.count('a')` | yes | yes | yes | yes |
| 38 | `method.removesuffix` | `value = 'abc'.removesuffix('bc')` | yes | yes | yes | yes |
| 39 | `method.get` | `value = {'a': 4}.get('a')` | yes | yes | yes | yes |
| 40 | `method.items_value` | `value = list({'a': 4}.items())` | yes | no | no | - |
| 41 | `method.pop` | `xs = [2, 7]`<br>`last = xs.pop()`<br>`value = [last, xs]` | yes | yes | yes | yes |
| 42 | `method.clear` | `xs = [2]`<br>`r = xs.clear()`<br>`value = [xs, r]` | yes | yes | yes | yes |
| 43 | `method.setdefault` | `d = {'a': 4}`<br>`x = d.setdefault('b', 7)`<br>`value = [x, d]` | yes | yes | yes | yes |
| 44 | `method.append` | `xs = [2]`<br>`r = xs.append(7)`<br>`value = [xs, r]` | yes | yes | yes | yes |
| 45 | `builtin.len` | `value = len(['a', 'b'])` | yes | yes | yes | yes |
| 46 | `builtin.int` | `value = int('17')` | yes | yes | yes | yes |
| 47 | `builtin.bool` | `value = bool('')` | yes | yes | yes | yes |
| 48 | `builtin.sorted` | `value = sorted([3, 1, 2])` | yes | yes | yes | yes |
| 49 | `builtin.sum` | `value = sum([2, 5])` | yes | yes | yes | yes |
| 50 | `builtin.sum_start` | `value = sum([2, 5], 4)` | yes | no | no | - |
| 51 | `for.name` | `value = 0`<br>`for x in [2, 7]:`<br>`value = x` | yes | yes | yes | yes |
| 52 | `for.items` | `value = []`<br>`for pair in {'a': 3}.items():`<br>`value = [pair[0], pair[1]]` | yes | yes | yes | yes |
| 53 | `for.unpack` | `value = 0`<br>`for a, b in [[2, 7]]:`<br>`value = b` | yes | no | no | - |
| 54 | `try.except` | `try:`<br>`value = {'a': 3}['missing']`<br>`except (KeyError,):`<br>`value = 'caught'` | yes | no | no | - |
| 55 | `main.return` | `return {'items': [rows, 7]}` | yes | no | no | - |
| 56 | `proc.call` | `value = fns.echo('ok')`<br>`def echo(x):`<br>`return x` | yes | yes | yes | yes |
| 57 | `proc.return_bare` | `value = fns.empty()`<br>`def empty():`<br>`return` | yes | yes | yes | yes |
| 58 | `commit` | `flow.commit()`<br>`value = 'after'` | yes | no | no | - |
| 59 | `ctx` | `value = flow.ctx().tenant_id` | yes | yes | yes | yes |
| 60 | `rows` | `value = db.rows('list_notes', [user.tenant_id], ['text', 'text'])` | yes | yes | yes | yes |
| 61 | `builtin.min` | `value = min([7, 2])` | yes | yes | yes | yes |
| 62 | `builtin.max` | `value = max([2, 7])` | yes | yes | yes | yes |
| 63 | `builtin.abs` | `value = abs(flow.c(-3))` | yes | yes | yes | yes |
| 64 | `builtin.all` | `value = all([True, False])` | yes | yes | yes | yes |

## 結果の読み方

- **手続きからの復帰（56–57行目）。** 値を指定した `return` と省略した `return` は、どちらも `bled emit` で書き出せます。省略すると呼び出し元に `null` を返します。`main` の成功経路は引き続き `flow.end` で終了します（55行目）。
- **内部の出し手が拒否したのは11件です。** 小数とリストの定数（5–6）、どちらのオペランドも `None` でない同一性比較（23–24）、`str.startswith`（35）、`dict.items()` を値として使う式（40）、開始値付きの `sum`（50）、ループ変数へのタプルの展開（53）、`try`（54）、`main` 内の `return`（55）、明示的な `flow.commit()` 式（58）です。
- **同じ名前でも書き方で結果が変わります。** リストの構築（10）、`None` との同一性比較（21–22）、ループ変数を1つにして `items()` を反復する書き方（52）は実行できました。54行目は読み手が受け付ける `except (KeyError,):` を使っています。別途試した短い `except KeyError:` は読み戻しの段階で拒否されました。
