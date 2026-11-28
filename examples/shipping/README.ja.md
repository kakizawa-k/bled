# Rustの送料計算をPythonに移す

注文が5,000円未満なら送料600円、5,000円以上なら無料です。この計算を定義した [shipping.rs](shipping.rs) を2通りにコンパイルします。一方はネイティブのRustとして実行します。もう一方はWebAssemblyからBledのバイナリに変換し、検証した命令列をフローの手続きに変換して、既存のPython書き出しに渡します。生成した関数は通常のCPythonで実行できます。

## 手元で比較する

Rust 1.94.1とPython 3.12を用意し、リポジトリのルートで実行します。

```sh
rustup target add wasm32-unknown-unknown
python -X utf8 -B repro/rust_shipping.py
```

| 注文額 | 元のRust | BledのVM | 生成したPython |
|---:|---:|---:|---:|
| 4,999円 | 600円 | 600円 | 600円 |
| 5,000円 | 0円 | 0円 | 0円 |
| 5,001円 | 0円 | 0円 | 0円 |

0円、境界の前後、`u32` の最大値、再現できる乱数64件など、計74件で3つの実装と送料の期待値を照合します。生成したファイルを手元に残して読むには次を実行します。

```sh
rustc --edition=2021 --crate-type=cdylib --target wasm32-unknown-unknown -C opt-level=s -C panic=abort examples/shipping/shipping.rs -o shipping.wasm
python -m bled wasm translate shipping.wasm -o shipping.unit
python -m bled wasm to-python shipping.unit --entry shipping_fee -o shipping.py
python -c "from shipping import shipping_fee; print(shipping_fee(4999))"
```

## 自動変換の範囲

変換器は、指定された関数の定数・引数・比較・分岐先を検証済みの命令から読み取ります。既存のPython書き出しは、出力を読み戻すと元と同じフローになることを検査します。Rust 1.94.1では比較が `4999 < arg0` に最適化されるため、生成したPythonでもこの形になります。

入力はRustの `u32` の範囲（0〜4,294,967,295）のPython整数です。対象の関数名と、値を符号なし整数として扱うことは利用者が指定・確認します。対応するのは、引数が1つで、対応した整数比較の結果に応じて2つの値から1つを返す命令列です。比較や戻り値には引数と定数を使えます。算術・ループ・関数呼び出し・メモリアクセス・別の命令列に最適化された関数は変換時に拒否します。元の変数名やコメントを復元する情報はこの命令列に含まれません。

[English](README.md)
