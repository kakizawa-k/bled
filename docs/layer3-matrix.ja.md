# レイヤー3の82入力×82出力の検証

[English](layer3-matrix.md)

6,724方向のすべてで、元の例とオペランドを1か所変えた例の両方を書き出す試験を行いました。5,929方向で結果が一致し、そのうち77方向は同一形式への書き戻しです。

各方向を最初に一致した例で数えると、5,044方向は共通の整数しきい値判定です。それ以外の観測で一致したのは合計885方向です。

すべての例を見ると、1,304方向で共通の整数しきい値判定以外の処理が少なくとも1つ一致しました。共通判定でも一致した方向を含みます。

異なる形式間の6,642方向のうち5,852方向で一致しました。他形式へ変換して一致した入力は77/82、他形式から変換して一致した出力は77/82です。全6,724方向のうち、実行一致を確認できていないのは795方向です。

元の処理系で観測できた77形式のうち、77形式でPython・JavaScriptの両方への一致例があります。生成先ごとに試した例が異なる場合があります。

元の処理系で実測できた77形式の間では、5,929/5,929方向で少なくとも1つの限定した例が一致しました。残りの795方向は、元コードの実測を待つ形式が片側または両側にある組み合わせです。これは形式の組み合わせ数であり、個々の判定は各セルに示します。

RPG・PL/I・Apex・VBA・SASは、元コードを独立した処理系で実行できる環境を引き続き待っています。

## 固定小数点の桁数とデータ行の抽出

RPGとPL/Iの例は小数部2桁の金額を宣言します。生成したRubyとPHPで、金額を正確に表せるか調べました。全体が7桁なら−99,999.99は収まり、100,000.00は桁あふれです。8桁なら両方とも収まります。0.001はどちらも小数部の桁数を超えます。

SASの例は金額を条件に行全体を抽出します。生成したPowerShellでは、しきい値が7ならA（金額7）とC（金額8）が残り、8ならCだけが残りました。空の入力、重複行、追加列、行の順序も検査しました。この5方向では、生成先の単体実行とBledが期待値に一致しました。三者一致の確認には元の処理系での実測が必要です。

## RPG・PL/I・SASの差引額の計算

RPGとPL/Iの関数は整数の金額から定額手数料を引きます。SASのDATAステップは数値の金額を1行読み、差引額を出力します。金額7に対し、手数料7なら0、手数料8なら−1です。入力は−1、0、6、7、8の5件です。

元の例ごとに手数料を変えた2つの版をBledで実行し、82形式すべてへの書き出しを試しました。両方の生成物が実測済みのコードとバイト単位で一致し、入力と期待値も同じ場合に、生成先を実行済みと数えました。

| 入力 | 元コードの実行環境 | 実行済みの生成先数 |
| --- | --- | --- |
| RPG | 実測待ち | 41 |
| PL/I | 実測待ち | 41 |
| SAS | 実測待ち | 41 |

3入力すべてで生成先の実測がそろった形式は、JavaScript、TypeScript、Python、Java、C#、PHP、Ruby、Go、C、C++、Rust、x86 assembly、Arm assembly、RISC-V assembly、Swift、Kotlin、Object Pascal (Delphi)、Scala、OCaml、Fortran、R、Julia、MATLAB、SQL、PL/SQL、T-SQL、PL/pgSQL、Power Query M、Verilog、SystemVerilog、VHDL、Structured Text、G-code、Modelica、Bash、Perl、AWK、CMake、Nix、XSLT、XPathです。

ingest追加パッケージを入れた環境で次のコマンドを実行すると、記録との照合に加え、3入力の各2版から生成したPythonとSQLiteをその場で実行します。

```sh
python -X utf8 -B repro/layer3.py
```

## 差引額をRPG・PL/I・SASへ書き出す

各入力から、手数料7と8を引く2つのプログラムを書き出しました。それぞれの生成物が出力先の参照例とバイト単位で一致することを確かめ、Bledに読み戻して減算命令と手数料の値を検査しました。入力7の結果は0と−1でした。生成先での独立実行の有無は表に示します。

| 生成先 | 生成物 | 生成先での実行環境 | 元の処理系を実測済みの入力数 | 元の処理系も実測待ちの入力数 |
| --- | --- | --- | --- | --- |
| RPG | IBM i ILE RPG。引数と戻り値は符号付きのINT(10) | 実測待ち | 22 | 3 |
| PL/I | Enterprise PL/I。引数と戻り値はFIXED BINARY(31) | 実測待ち | 22 | 3 |
| SAS | WORK.ORDERSの数値AMOUNTを1行読み、WORK.NET_ORDERSにNET列だけを残すDATAステップ | 実測待ち | 22 | 3 |

### SAS環境で差引額を実測する

Python 3.12、ingest追加パッケージ、ライセンス付きのSASバッチ実行環境を用意し、sasコマンドが使える状態でリポジトリ直下から実行します。1つ目のコマンドは元のSASコードと生成したSASコードを別のセッションで動かし、処理系の版と結果を記録します。2つ目のコマンドはその記録を照合して日英の表を更新します。

```sh
python -X utf8 -B repro/layer3_sas_net_runtime.py --out repro/layer3-net-runtime/sas.json
python -X utf8 -B repro/layer3.py --write
```

生成したJSONと日英の表を一緒にレビュー対象とします。CIでは記録を元コード・生成物・境界入力・変換相手の実測と照合します。✓⁶は差引額で三者一致した方向です。SASの基本例である行抽出には別の実測が必要です。

## 3種類の回路記述言語から符号付きの減算を変換

符号付きの入力から7または8を引く組み合わせ回路です。−1、0、6、7、8を入力し、負の結果とゼロをまたぐ変化を確認しました。たとえば入力が7のとき、7を引く版では0、8を引く版では−1です。元の回路はIcarus VerilogとGHDLでシミュレーションしました。各生成先について、両方の生成コードが同じ入力で実行済みのコードとバイト単位で一致し、結果も一致した方向を数えました。

| 入力の回路 | 一致した出力先 | 新規方向（✓⁵） | 新たに一致した出力形式 |
| --- | --- | --- | --- |
| Verilog | 41 | 36 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Object Pascal (Delphi), Scala, OCaml, Fortran, R, Julia, MATLAB, SQL, PL/SQL, T-SQL, PL/pgSQL, Power Query M, Structured Text, G-code, Modelica, Bash, Perl, AWK, CMake, Nix, XSLT, XPath |
| SystemVerilog | 41 | 36 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Object Pascal (Delphi), Scala, OCaml, Fortran, R, Julia, MATLAB, SQL, PL/SQL, T-SQL, PL/pgSQL, Power Query M, Structured Text, G-code, Modelica, Bash, Perl, AWK, CMake, Nix, XSLT, XPath |
| VHDL | 41 | 36 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Object Pascal (Delphi), Scala, OCaml, Fortran, R, Julia, MATLAB, SQL, PL/SQL, T-SQL, PL/pgSQL, Power Query M, Structured Text, G-code, Modelica, Bash, Perl, AWK, CMake, Nix, XSLT, XPath |

```sh
python repro/layer3_hdl_inputs.py --out hdl-inputs.json
python repro/layer3.py --hdl-input-evidence hdl-inputs.json
```

[回路の入力例と実行手順](../repro/layer3_hdl_inputs.py)・[元の処理系の実測値](../repro/layer3-hdl-input-evidence.json)

## 基幹業務・問い合わせ・CPU命令・GPUでの減算

SQLite・Neo4j・RDFLibでは、金額をパラメーターで渡して差引額を求めました。CUDAとMetalでは同じ減算をバッファの各要素に適用し、RTX 4090とmacOSのMetalデバイスで実行しました。入力が−1なら、7を引く版が−8、8を引く版が−9になります。GPUでは複数ブロックでの実行とバッファ前後の保護領域を、データベースでは各入力に対して整数が1件返ることを確認しました。

COBOLでは符号付きのバイナリ項目に差引額を格納しました。x86-32、AArch64、RV32Iの元命令をLLVM MCでアセンブルし、Unicornで実行して結果レジスタを読みました。OpenCL CとWGSLはPoCLとWebGPUで実行し、空入力・複数ワークグループ・バッファ前後の保護領域も検証しました。各行で同じ符号付き入力と2通りのソースを使っています。

XPath・XQuery・XSLTでは、外部XMLに記録した請求額から控除額を引きます。控除額を7と8に変えて比較しました。

CSSではキーフレームで要素の重なり順を下げ、アニメーション適用後のz-indexをChromiumから読み取りました。

| 入力 | 一致した出力先 | 新規方向（✓⁵） |
| --- | --- | --- |
| SQL | 41 | 34 |
| Cypher | 41 | 34 |
| SPARQL | 41 | 34 |
| G-code | 41 | 38 |
| CSS | 41 | 0 |
| XPath | 41 | 0 |
| XQuery | 41 | 0 |
| XSLT | 41 | 35 |
| Metal Shading Language | 41 | 39 |
| OpenCL C | 41 | 0 |
| WGSL | 41 | 0 |
| x86 assembly | 41 | 0 |
| Arm assembly | 41 | 0 |
| RISC-V assembly | 41 | 0 |
| COBOL | 41 | 0 |
| CUDA C++ | 41 | 0 |

```sh
python repro/layer3_query_inputs.py --targets sql sparql --out queries.json
python repro/layer3_query_inputs.py --targets cypher --out cypher.json
python repro/layer3_compute_inputs.py --targets opencl --out opencl-source.json
python repro/layer3_compute_inputs.py --targets wgsl --out wgsl-source.json
python repro/layer3_cobol_inputs.py --out cobol-source.json
python repro/layer3_isa_inputs.py --out isa-sources.json
python repro/layer3_gpu_inputs.py --targets cuda --out cuda-source.json
python repro/layer3.py --query-input-evidence queries.json cypher.json --cuda-input-evidence cuda-source.json --compute-input-evidence opencl-source.json wgsl-source.json --cobol-input-evidence cobol-source.json --isa-input-evidence isa-sources.json
```

[データベースの元処理系の実測値](../repro/layer3-query-input-evidence.json)・[CUDA入力の実測値](../repro/layer3-cuda-input-evidence.json)

## 分野ごとの追加の入力例

同じ整数比較でも、GLSL・HLSLでは描画したピクセル、WGSLではバッファに書いた値、HTMLでは数値入力欄の妥当性を観測します。Bash・AWK・CMakeには10進の金額を、Terraform・Nix・Makeには設定値を渡しました。共通の比較範囲は0から2,147,483,647です。

x86・AArch64・RV32Iの符号付き比較をアセンブルして実行しました。OpenQASMでは外部整数に応じて1量子ビットを反転して測定します。Alloyの32ビット検証は値を与えた整数式の評価で、関係のモデル探索は別途5ビットで検証しています。Gコードはpygcodeの仮想マシンでミリ単位の相対移動後のX座標を測り、Y・Z・送り速度も検査しました。Verilog-AMSでは整数の1刻みを2⁻³⁰ボルトに対応させました。入力点と切替電圧を重ねるとngspiceで等号を誤判定したため、隣り合う入力点の中間を切替電圧にすると、試した範囲で等号の有無を区別できました。

新しい比較例でも、同じ6入力としきい値7・8を使います。入力が7なら、しきい値7で真、しきい値8で偽です。回路の出力ビット、型付きのデータベースの結果、Excelデータモデルの値、GPUバッファ、Gコードの変数、ラダー図の出力を、それぞれ元の処理系から取得します。

| 入力 | 比較した振る舞い | 元の処理系 | 一致 | 新たに一致した生成先 |
| --- | --- | --- | --- | --- |
| Modelica | Modelicaの2端子素子。両端の電流の大きさが等しく、符号が逆になることを測定。 | OpenModelica 1.27.2 | 28 | Verilog-AMS |
| HTML | スタイルを含むHTML文書。クラスに合う要素の余白と、インライン指定による上書きを観測。 | jsdom 26.1.0 | 3 | CSS |
| Rust | Rustの水平移動。Xが−7のとき相対指定7なら0、絶対指定7なら7。Y座標と送り速度も保持。 | rustc 1.75.0 (82e1608df 2023-12-21) (built from a source tarball) | 3 |  |
| C | Cの符号付き5ビット項目。Alloy述語とコンパイルしたCで共通入力の結果が一致。Cの追加検査では表現可能な32個の値をすべて確認。 | x86_64-linux-gnu-gcc-13 (Ubuntu 13.2.0-23ubuntu4) 13.2.0 | 42 |  |
| JavaScript | JavaScriptの回路が7個または8個の量子ビットをゼロ状態で準備します。添字7の測定は7個のときは範囲外、8個のときは0です。生成先は別のOpenQASMシミュレーターで照合しました。 | Node v24.18.0 / quantum-circuit 0.9.252 | 3 |  |
| OpenQASM | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | amazon-braket-default-simulator 1.32.0 (local state vector) | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean |
| Verilog-AMS | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | OpenVAF-reloaded unknown / ngspice-45.2 : Circuit level simulation program | 77 | Ada, x86 assembly, Arm assembly, RISC-V assembly, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, PL/SQL, PL/pgSQL, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Ladder diagram, Structured Text, G-code, Bash, PowerShell, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| x86 assembly | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Arm assembly | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| RISC-V assembly | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| G-code | Gコードの仮想マシンでX軸を正方向に相対移動し、Y座標とZ座標も確認しました。 | pygcode 0.2.1 | 40 | LaTeX |
| SQL | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | SQLite 3.50.4 | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| SPARQL | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | rdflib 7.1.4 | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| XPath | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | libxml2 2.11.9 | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, TLA+, Alloy, Prolog, Lean, OpenQASM |
| XQuery | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | BaseX 9.7.2 | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, TLA+, Alloy, Prolog, Lean, OpenQASM |
| CSS | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | Chromium 158.0.8127.36 (headless) | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| HCL | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | Terraform 1.15.8 | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, AWK, Make, CMake, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Nix | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | nix-instantiate (Nix) 2.18.1 | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, AWK, Make, CMake, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Make | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | GNU Make 4.3 | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, AWK, CMake, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| GLSL | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.2 | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| HLSL | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.2 / Glslang Version: 11:15.1.0 | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| WGSL | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | wgpu 0.24.0 / llvmpipe (LLVM 20.1.2, 256 bits) | 77 | Ada, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, OCaml, Wolfram Language, PL/SQL, PL/pgSQL, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, G-code, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Bash | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, PowerShell, AWK, CMake, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| AWK | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Make, CMake, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| CMake | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | cmake version 3.28.3 | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, AWK, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Lua | 金額条件に合う注文IDを並べ替え、同じIDが複数あればその個数を保持します。 | Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio | 10 |  |
| Ruby | 金額条件に合う注文IDを並べ替え、同じIDが複数あればその個数を保持します。 | ruby 3.2.3 (2024-01-18 revision 52bb2ac0a6) [x86_64-linux-gnu] | 10 |  |
| PHP | 金額条件に合う注文IDを並べ替え、同じIDが複数あればその個数を保持します。 | PHP 8.3.6 (cli) (built: Apr 15 2024 19:21:47) (NTS) | 10 |  |
| HTML | 外部XMLから条件を満たす注文を文書順にHTMLのリストに表示し、jsdomで各項目を読み取りました。 | jsdom 26.1.0 | 7 | PHP, Ruby, XSLT, XPath, XQuery |
| HTML | 整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。 | jsdom 26.1.0 | 77 | TypeScript, Java, C#, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, LaTeX, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Alloy | 整数を渡し、自由変数のない式をKodkodの32ビット整数演算で評価します。 | alloy-6.2.0.jar sha256 6037cbeee0e8423c / Kodkod 32-bit closed integer evaluator | 77 | Ada, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, OCaml, Wolfram Language, PL/SQL, PL/pgSQL, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, PowerShell, Make, HCL, LaTeX, XQuery, TLA+, Prolog, Lean, OpenQASM |
| Verilog | 符号なし31ビットの入力ポートを比較し、安定後の出力ビットを読み取ります。 | Icarus Verilog version 12.0 (stable) () | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| SystemVerilog | 符号なし31ビットの入力ポートを比較し、安定後の出力ビットを読み取ります。 | Icarus Verilog version 12.0 (stable) () | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| VHDL | 符号なし31ビットの入力ポートを比較し、安定後の出力ビットを読み取ります。 | GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2) [Dunoon edition] | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| COBOL | COBOLのプログラムに外部の金額を渡し、出力された10進数の0または1を読み取ります。 | cobc (GnuCOBOL) 3.1.2.0 | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Modelica | Modelicaの関数に整数を渡し、返された真偽値を読み取ります。 | OpenModelica 1.27.2 | 77 | Ada, x86 assembly, Arm assembly, RISC-V assembly, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, PL/SQL, PL/pgSQL, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Ladder diagram, Structured Text, G-code, Bash, PowerShell, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| LaTeX | TeXの整数マクロで入力を渡し、比較結果を読み取ります。 | pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, PL/SQL, PL/pgSQL, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| G-code | LinuxCNCの単体rs274処理系で、名前付き変数の0または1を読み取ります。 | LinuxCNC rs274 2.9.0~pre1+git20230208.f1270d6ed7-1+deb12u2 (standalone) | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Ladder diagram | PLCopenのラダー図で配線したDINT型の比較をコンパイルし、真偽値の出力を読み取ります。 | Beremiz 1.5.1 + MatIEC dd35fae5004b | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| PL/SQL | データベースに整数を渡し、真偽値または0・1で表した同等の結果を取得します。 | Oracle AI Database 26ai Free Release 23.26.4.0.0 | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| PL/pgSQL | データベースに整数を渡し、真偽値または0・1で表した同等の結果を取得します。 | PostgreSQL 16.13 | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| T-SQL | データベースに整数を渡し、真偽値または0・1で表した同等の結果を取得します。 | Microsoft SQL Server 2025 (RTM-CU3) (KB5077896) - 17.0.4025.3 (X64) | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Cypher | データベースに整数を渡し、真偽値または0・1で表した同等の結果を取得します。 | Neo4j/5.26.0 | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Power Query M | Mの関数に整数を渡し、logical型の結果を取得します。 | Microsoft PQTest 2.160.2+54db5752901118d15baa25d39ece72018bd397ff | 77 | Ada, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, OCaml, Wolfram Language, PL/SQL, PL/pgSQL, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, G-code, PowerShell, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| XSLT | XSLTの外部パラメーターに整数を渡し、文字列化したXPathの真偽値を取得します。 | libxslt 1.1.39 | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| Metal Shading Language | 計算デバイスで整数の比較カーネルを実行し、結果とバッファ前後の保護領域を検査します。 | Metal / Apple Paravirtual device / 26.7.2 | 77 | Ada, Objective-C, Dart, COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, Wolfram Language, DAX, Cypher, SPARQL, CUDA C++, GLSL, HLSL, WGSL, Lua, GDScript, Verilog-AMS, Ladder diagram, PowerShell, Make, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| OpenCL C | 計算デバイスで整数の比較カーネルを実行し、結果とバッファ前後の保護領域を検査します。 | Portable Computing Language 5.0+debian (CPU) | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, CUDA C++, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| CUDA C++ | 計算デバイスで整数の比較カーネルを実行し、結果とバッファ前後の保護領域を検査します。 | NVIDIA NVRTC 12.9 / NVIDIA GeForce RTX 4090 / CUDA driver API 13030 / CuPy 13.6.0 | 77 | TypeScript, Java, C#, PHP, Ruby, Go, C, C++, Rust, Ada, x86 assembly, Arm assembly, RISC-V assembly, Swift, Kotlin, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Scala, Clojure, Haskell, F#, OCaml, Fortran, R, Julia, MATLAB, Wolfram Language, SQL, PL/SQL, T-SQL, PL/pgSQL, DAX, Power Query M, Cypher, SPARQL, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog, SystemVerilog, VHDL, Verilog-AMS, Ladder diagram, Structured Text, G-code, Modelica, Bash, PowerShell, Perl, AWK, Make, CMake, HCL, Nix, HTML, CSS, LaTeX, XSLT, XPath, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |
| DAX | Excelデータモデルから入力行ごとに真偽値を取得します。 | Excel Data Model DAX 16.0.20625 | 77 | Ada, Objective-C, Dart, Object Pascal (Delphi), COBOL, ABAP, Erlang, Elixir, Clojure, Haskell, F#, OCaml, Wolfram Language, PL/SQL, PL/pgSQL, Cypher, SPARQL, CUDA C++, OpenCL C, GLSL, HLSL, WGSL, Metal Shading Language, Lua, GDScript, Verilog-AMS, Ladder diagram, G-code, PowerShell, HCL, HTML, CSS, LaTeX, XQuery, TLA+, Alloy, Prolog, Lean, OpenQASM |

Oracle PL/SQL・SQL Server T-SQL・Metalの新しい比較例も、それぞれのホストで元コードを独立した処理系で実行しました。

```sh
python repro/layer3_modelica_inputs.py --out modelica-source.json
python repro/layer3_analog_comparison.py --out analog-source.json
python repro/layer3_isa_comparison_inputs.py --out isa-conditions.json
python repro/layer3_query_comparison_inputs.py --out query-conditions.json
python repro/layer3_gcode_increment.py --out gcode-source.json
python repro/layer3_openqasm_comparison.py --out openqasm-source.json
python repro/layer3_css_comparison_inputs.py --out css-source.json
python repro/layer3_config_predicate_inputs.py --out config-conditions.json
python repro/layer3_shell_predicate_inputs.py --out shell-conditions.json
python repro/layer3_shader_comparison_inputs.py --out shader-conditions.json
python repro/layer3_script_record_inputs.py --out script-orders.json
python repro/layer3_xml_amount_inputs.py --out xml-amounts.json
python repro/layer3_html_query_inputs.py --out html-orders.json
python repro/layer3_style_inputs.py --out html-source.json
python repro/layer3_cnc_inputs.py --out rust-cnc.json
python repro/layer3_bitfield_inputs.py --out c-five-bit.json
python repro/layer3_gpu_inputs.py --targets metal --out metal-input.json
python repro/layer3_quantum_inputs.py --out js-quantum.json
```

[元の処理系による測定記録](../repro/layer3-domain-source-evidence.json)

### 新しい比較例をCIの処理系で再現

各CIジョブで用意する処理系と検証用データベースを使います。MetalはmacOS、T-SQLとPower QueryはWindows、それ以外は対応するLinuxジョブで実行します。ホストごとに対象を選び、別々のファイルに実測値を保存します。

```sh
python repro/layer3_circuit_numeric_inputs.py --targets verilog systemverilog vhdl cobol latex --out circuit-numeric.json
python repro/layer3_circuit_numeric_inputs.py --targets modelica --out modelica-comparison.json
python repro/layer3_native_comparison_inputs.py --targets plsql cypher --out oracle-neo4j-source.json
python repro/layer3_native_comparison_inputs.py --targets plpgsql --out postgres-source.json
python repro/layer3_native_comparison_inputs.py --targets tsql powerquery --out windows-source.json
python repro/layer3_native_comparison_inputs.py --targets xslt --out xslt-comparison.json
python repro/layer3_kernel_flag_inputs.py --targets opencl --out opencl-comparison.json
python repro/layer3_kernel_flag_inputs.py --targets metal --out metal-comparison.json
python repro/layer3_alloy_scalar_input.py --out alloy-source.json
python repro/layer3_gcode_flag.py --out rs274-source.json
python repro/layer3_ladder_comparison.py --out ladder-comparison-source.json
```

上の既存例も含めたホスト実測ファイル一式を、layer3.py --domain-source-evidenceに渡します。オプションを指定せずにlayer3.pyを実行すると、公開済みの実測記録を再照合します。

### CUDAとDAXの元コードを実機で再現

CUDAはCUDA実行環境のあるNVIDIA搭載機、DAXはExcelデータモデルを使えるWindows実機で実行します。CIの集約ジョブで、保存した元コードのハッシュと実測値を現在の例に照合します。

```sh
python repro/layer3_kernel_flag_inputs.py --targets cuda --out cuda-comparison.json
python repro/layer3_native_comparison_inputs.py --targets dax --out dax-comparison.json
python repro/layer3.py --workstation-source-evidence cuda-comparison.json dax-comparison.json
```

[実機での元コードの測定記録](../repro/layer3-workstation-source-evidence.json)・[各CIジョブの設定](../.github/workflows/ci.yml)

## XSLTの表をHTMLに書き出す

ルートテンプレートが1行1セルの表を生成する例です。セルがまたぐ列数を7から8に変えると、libxslt・Bled・生成したHTMLを読み込んだjsdomで、先頭セルの列数が7から8に変わり、文字列はいずれもTotalでした。存在しない行や列の結果も一致しました。Python・JavaScriptでも同じ座標を確認しました。XSLT→HTMLが新規の1方向（✓⁴）で、ほかの2方向は以前の例と重複します。

```sh
python repro/layer3_examples.py --documents --out literal-table.json
python repro/layer3.py --document-evidence literal-table.json
```

[入力と期待値](../repro/layer3-document-examples.json)・[処理系ごとの実測値と生成物のハッシュ](../repro/layer3-document-evidence.json)

## Cで選んだ接点をPLCのラダー図に書き出す

C17の関数がStartとEnableのどちらの接点を読むかを切り替えました。Startだけがオンのとき、Startを読む版ではMotorがオンになり、Enableを読む版ではオフになりました。連続して同じ値を入力する場合を含む7回のスキャンで、コンパイルしたC、Bled、BeremizとMatIECでコンパイルしたラダー図、Structured Text、Python、JavaScriptの結果が一致しました。対象は接点1つとコイル1つです。

```sh
python repro/layer3_examples.py --contacts --out contacts.json
python repro/layer3.py --contact-evidence contacts.json
```

[入力と期待値](../repro/layer3-contact-examples.json)・[処理系ごとの実測値とハッシュ](../repro/layer3-contact-evidence.json)

## 同じ処理を共有する変換方向

銀行・基幹業務の追加時点（fb4e242）は1,592方向で一致していました。共通の生成コードにより、その後の元コード例の追加分に先立って1867方向で一致しました。各方向は1回だけ数えます。

| 処理と生成先 | 生成 | 実行一致 | 新規一致 | 元の実行環境不足 |
| --- | --- | --- | --- | --- |
| RubyとPHPで固定小数点の桁数と小数位数を検査 | 4 | 0 | 0 | 4 |
| PowerShellで元の順序を保って行を抽出 | 1 | 0 | 0 | 1 |
| BeremizとMatIECでコンパイルしたPLCopenラダー図でDINT型の整数を比較 | 41 | 39 | 39 | 2 |
| LinuxCNCの単体rs274処理系で整数比較のフラグを観測 | 41 | 39 | 39 | 2 |
| OpenQASM 3で外部の整数に応じて1量子ビットを反転し、測定 | 40 | 38 | 38 | 2 |
| 隣り合う整数を表す電圧を与え、OpenVAFとngspiceで比較器の出力電圧を測定 | 41 | 39 | 39 | 2 |
| 具体的な整数を渡した述語をAlloy Analyzerで変換し、Kodkodの32ビット演算で評価 | 40 | 38 | 38 | 2 |
| 相対移動後の仮想X座標をミリ単位で観測 | 4 | 4 | 4 | 0 |
| CSSに整数のカスタムプロパティを渡し、ブラウザーで要素の不透明度を取得 | 41 | 39 | 39 | 2 |
| 数値入力欄に金額を設定し、HTMLの入力制約を満たすかをDOMから取得 | 41 | 39 | 39 | 2 |
| SwiftとTypeScriptでの整数・真偽値・浮動小数点の結果 | 20 | 20 | 20 | 0 |
| BashとCMakeでの符号付き整数の計算と比較 | 16 | 16 | 16 | 0 |
| OpenModelicaで実行した整数と真偽値を返す関数 | 48 | 46 | 46 | 2 |
| GNU Makeでの金額比較・料金・条件付き変数の値 | 43 | 41 | 41 | 2 |
| Luaのテーブルで順序付き抽出・RDFの束縛・絞り込み・ビルド依存関係を処理 | 7 | 6 | 6 | 1 |
| RubyのREXMLとPHPのDOMでXMLの要素とテキストを抽出 | 6 | 6 | 6 | 0 |
| LINT型とBOOL型の結果を返す産業用Structured Textの関数 | 8 | 8 | 8 | 0 |
| 3種の回路記述言語による符号付き64ビットの組み合わせ回路と1ビットの真偽出力 | 24 | 24 | 24 | 0 |
| Ruby・PHP・Perlで設定値を文字列・整数の型を保って取得 | 9 | 9 | 9 | 0 |
| Nixでの行抽出、射影、集合演算 | 7 | 6 | 6 | 1 |
| Nixでの整数計算と真偽値を返す関数 | 8 | 8 | 8 | 0 |
| macOSのMetalデバイスで判定カーネルを実行 | 40 | 38 | 38 | 2 |
| NVRTCでコンパイルした判定カーネルをNVIDIA GPUで実行 | 40 | 38 | 38 | 2 |
| ExcelデータモデルのDAXで真偽値を取得 | 40 | 38 | 38 | 2 |
| Fortran・C#での型付きスカラー関数 | 20 | 20 | 14 | 0 |
| SQL Serverでのパラメーター付きスカラー計算 | 7 | 7 | 7 | 0 |
| Power Queryでのスカラー関数 | 8 | 8 | 8 | 0 |
| GnuCOBOLでの整数比較 | 40 | 38 | 37 | 2 |
| Nixで整数を真偽値へ変換する関数 | 40 | 38 | 38 | 2 |
| Terraformでの行抽出、集合の問い合わせ、ビルド条件 | 7 | 6 | 6 | 1 |
| TerraformのHCLモジュールで整数を比較 | 40 | 38 | 38 | 2 |
| SQL Serverのbit型とPower Queryのlogical型の比較結果 | 80 | 76 | 76 | 4 |
| Perlでの列の射影、RDFの重複除去、条件付きリスト | 7 | 6 | 6 | 1 |
| RとJuliaでの整数、真偽値、物理量の計算 | 20 | 20 | 20 | 0 |
| GNU Octaveで実行したMATLABのスカラー関数 | 10 | 10 | 10 | 0 |
| Verilog-AMSの2端子の電流をOpenModelicaでシミュレーション | 1 | 1 | 1 | 0 |
| Java・Kotlin・Scalaの整数、真偽値、倍精度実数のメソッド | 30 | 30 | 30 | 0 |
| Ruby・PHPでの行抽出、RDFの射影、条件付きリスト | 14 | 12 | 12 | 2 |
| グラフの検索結果と条件に合うデータ行をSQLiteで取得 | 3 | 2 | 2 | 1 |
| CMakeの変数宣言をGNU Makeで読み出す | 1 | 1 | 1 | 0 |
| 整数金額、実行数、真偽値をXSLT 1.0で計算 | 48 | 46 | 44 | 2 |
| Ruby・PHP・Perlの関数で整数、真偽値、浮動小数点数を計算 | 30 | 30 | 30 | 0 |
| XPathとGNU awkで符号付き整数と浮動小数点数の演算を実行 | 12 | 12 | 12 | 0 |
| SQLite、XPath、GNU awkで料金、実行数、5ビット整数の比較を実行 | 12 | 12 | 12 | 0 |
| 整数をセッション内のPL/pgSQL関数に渡して真偽値を取得 | 40 | 38 | 38 | 2 |
| 整数をOracleのPL/SQLブロックとNeo4jのCypherクエリに渡して判定 | 80 | 76 | 76 | 4 |
| OpenCL Cのカーネルで整数バッファを比較 | 40 | 38 | 38 | 2 |
| WGSLの計算シェーダーで整数バッファを比較 | 40 | 38 | 38 | 2 |
| Bash、CMakeスクリプト、LaTeXで整数を判定 | 120 | 114 | 114 | 6 |
| Verilog・SystemVerilog・VHDLの組み合わせ回路で整数を比較 | 120 | 114 | 114 | 6 |
| XML要素列と先頭の文字列値をPythonとJavaScriptで取得 | 6 | 6 | 6 | 0 |
| GLSLとHLSLによる整数比較の結果をOpenGLの画素から取得 | 80 | 76 | 76 | 4 |
| 料金、GPUのバッファ書き込み、十進数の表現可能範囲をPythonとJavaScriptで実行 | 12 | 8 | 8 | 4 |
| 丸めを伴う十進数代入と量子レジスタの測定添字をJavaScriptで観測 | 2 | 2 | 2 | 0 |
| 非負整数の比較をSQLite、XPath、GNU awkで実行 | 120 | 114 | 105 | 6 |
| 外部から渡した整数をXQueryとSPARQLのASKで判定 | 80 | 76 | 76 | 4 |
| 非負整数の比較をx86-32、AArch64、RV32Iの機械語で実行 | 120 | 114 | 105 | 6 |
| シェル出力、AWKのフィールド、Makeの更新要否、DOMセル、CSS余白、符号付き5ビットの判定をPythonとJavaScriptで実行 | 12 | 12 | 12 | 0 |
| 符号付き整数の加減算、料金、ワークグループの実行数、5ビット整数の判定を3命令セットで実行 | 24 | 24 | 24 | 0 |
| 頂点位置、RGBA色、シェーダーの実行数をPythonとJavaScriptで観測 | 6 | 6 | 6 | 0 |
| 整数・真偽値・倍精度実数の関数をC17、C++17、Rust、Goでコンパイル | 40 | 40 | 40 | 0 |
| 行の抽出・列の選択・RDFの検索結果をPythonとJavaScriptで単独実行 | 8 | 6 | 6 | 2 |

各入力の変更前後を公開の書き出し機能で変換しました。生成コード・入力値・生成先の処理系が同じ場合は実行記録を共有します。各方向で元の処理系・Bled・生成先が固定した期待値と一致した場合に合格とし、全表では新規一致を✓³で示します。

条件判定では整数1つを渡し、真偽値を比較します。機械語では結果レジスタ全体が0または1かを検査します。問い合わせの例では空の結果、重複、RDFグラフで同一トリプルを1件と数える規則を含めて照合します。SASから生成したコードは動作し、元のSASでの実行にはライセンス付き環境が必要です。

機械語ではEAX・X0・A0に32ビット値を渡し、符号付き金額は2の補数で表現し、X0の上位32ビットは0とします。GLSL・HLSLのスクリプト出力は、float32で正確に表せる定数を持つシェーダーの4成分ベクトルを再現します。WGSLでは指定範囲のディスパッチでの実行数を比較します。

OpenCLとWGSLは8要素単位のワークグループで整数バッファを比較し、各結果が0または1で、前後の保護領域が書き換わらないことを調べました。実測環境はPoCLのCPUデバイスとVulkanのソフトウェア実装です。Oracle・PostgreSQL・Neo4jでは一時的な検証環境で生成コードを実行しました。Bashには10進整数の引数、CMakeには変数、pdfTeXには10進整数のマクロを渡し、厳密な不等号と等号を含む不等号を2,147,483,647でも検証しました。

回路の試験では符号なし31ビットの入力を与え、信号が安定した時点の1ビットの結果を読みます。不定値やハイインピーダンスは不合格です。描画用シェーダーには補間しない整数属性を渡し、符号なし整数の画素から判定結果を読みます。XMLのスクリプトでは文書順、空文字、子孫を含むテキストを保持し、Nodeでの実行にはjsdomのXML DOMを使います。

Gコードの比較はLinuxCNCの単体rs274処理系で実行し、名前付き変数に0または1を書き込みます。PLCopenの比較はBeremizとMatIECでコンパイルしたDINTブロックから真偽値を取得します。両方の生成先で、非負32ビット整数と符号付き5ビット整数について、等号の有無を変えて確認します。

```sh
python repro/layer3_patterns.py --portable --out portable.json
python repro/layer3_patterns.py --families decimal-dynamic record-powershell --out decimal-and-rows.json
python repro/layer3_patterns.py --families predicate-postgres --out postgres.json
python repro/layer3_patterns.py --families predicate-database --out oracle-neo4j.json
python repro/layer3_patterns.py --families predicate-wgsl --out wgsl.json
python repro/layer3_patterns.py --families predicate-graphics --out graphics.json
python repro/layer3_patterns.py --families scalar-jvm --out jvm.json
python repro/layer3_patterns.py --families conductance-modelica scalar-modelica predicate-analog --out conductance.json
python repro/layer3_patterns.py --families predicate-hcl predicate-nix record-hcl record-nix scalar-nix --out hcl-predicates.json
python repro/layer3_patterns.py --families predicate-windows predicate-css --out windows-predicates.json
python repro/layer3_patterns.py --families scalar-r-julia --out scalar-r-julia.json
python repro/layer3_patterns.py --families scalar-matlab --out scalar-matlab.json
python repro/layer3_patterns.py --families predicate-metal --out predicate-metal.json
python repro/layer3_patterns.py --families scalar-tsql scalar-powerquery --out scalar-windows.json
python repro/layer3_patterns.py --families scalar-fortran-csharp scalar-hdl --out fortran-csharp.json
python repro/layer3_patterns.py --families scalar-st --out scalar-st.json
python repro/layer3_patterns.py --families predicate-alloy predicate-openqasm --out formal-patterns.json
python repro/layer3_patterns.py --families scalar-swift-ts --out swift-ts.json
python repro/layer3_patterns.py --families scalar-build make-comparison record-lua xml-dynamic predicate-html gcode-travel --out scripts.json
python repro/layer3_patterns.py --families predicate-gcode --out rs274-patterns.json
python repro/layer3_patterns.py --families ladder-comparison --out ladder-comparison-patterns.json
python repro/layer3.py --pattern-evidence portable.json postgres.json oracle-neo4j.json wgsl.json graphics.json jvm.json conductance.json hcl-predicates.json windows-predicates.json scalar-r-julia.json scalar-matlab.json predicate-metal.json scalar-windows.json fortran-csharp.json scalar-st.json swift-ts.json scripts.json formal-patterns.json rs274-patterns.json ladder-comparison-patterns.json
```

CUDAとExcel DAXはRTX 4090とExcelデータモデルのある実機で測定しました。ホストCIではその実測値と生成コードのハッシュを各入力・Bledと再照合します。Metal、SQL Server、Power Query、GNU Octaveなどホストに処理系がある生成先では、CIで生成コードも再実行します。

```sh
python repro/layer3_patterns.py --families predicate-cuda predicate-dax --out workstation.json
python repro/layer3.py --workstation-evidence workstation.json
```

[実機での生成先の測定結果](../repro/layer3-workstation-pattern-evidence.json)

[生成先の実測記録](../repro/layer3-pattern-evidence.json)・[各処理系とCIの設定](../.github/workflows/ci.yml)

## 銀行・基幹業務からの追加入力

44a90a9で範囲外だった4,975方向のうち、4方向で新たに一致しました。各例の変更前後を82出力すべてに試しました。下記4方向は全対応表で✓²と表示します。

| 入力 | 生成先 | 処理 | 実測値（セント） |
| --- | --- | --- | --- |
| COBOL | ABAP / SQL | 正負の金額に5%または15%を掛け、最も近い整数セントに丸める。ちょうど半分は絶対値が大きい方へ。 | 5%では9・10・11が順に0・1・1。15%では+10が+2、−10が−2。 |
| ABAP | COBOL / SQL | 指定通貨（USDまたはEUR）の金額を合計。同じ明細も件数分を計上。 | USD +125、EUR +90、USD −30の3明細はUSD指定で95、EUR指定で90。空の台帳は0。EURの7セントの返金2件は−14。 |

BledにはCOBOLのCOMPUTE ... ROUNDED文またはABAPの内部テーブルのループを取り込みます。生成した処理は変数宣言・入力の準備・結果の取得を補ったホスト上で単独実行しました。COBOLはGnuCOBOL、ABAPはオープンソースのabaplint変換器と実行環境、SQLはSQLiteで実行しました。SAP純正サーバーでの動作は未検証です。

入力は絶対値1,000万以下の整数セント、率は1～100の整数%、台帳は最大128明細、通貨コードは英大文字3文字です。11通りの金額に2種類の率を適用し、6通りの台帳を2種類の通貨で集計して、元の処理系・Bled・生成先の実測値を固定した期待値と照合しました。為替換算、別の小数桁数、データベースの取引処理、桁あふれは対象外です。

```sh
python repro/layer3_examples.py --banking --out fresh-banking.json
python repro/layer3.py --banking-evidence fresh-banking.json
```

GnuCOBOLとNode、およびCIで版を固定したabaplintの2パッケージを使います。BLED_ABAP_TOOLSにはそのnpmのインストール先を指定します。

[入力と期待値](../repro/layer3-banking-examples.json)・[処理系の版、生成物のハッシュ、実測値](../repro/layer3-banking-evidence.json)

## OS・組み込みからの追加入力

d87ff4eで範囲外だった4,984方向のうち、9方向が新たに一致しました。各例の変更前後を82出力すべてに試し、3例ともx86-32・AArch64・RV32Iの命令列を書き出せました。全対応表では追加した例での一致を✓²で示します。

| 元の処理系 | 比較した振る舞い | 境界での実測結果 |
| --- | --- | --- |
| C17 | 符号なし32ビットのレジスタ値から連続する5ビットを抽出。 | 0x1000の開始位置をビット4にすると0、ビット12にすると1。全ビットが1ならどちらも31。 |
| C++17 | 符号なし加算とマスクで2の累乗長のリングバッファの位置を進める。 | 現在位置7は容量8なら0に戻り、容量16なら8に進む。32ビット符号なし整数の最大値はどちらも0に戻る。 |
| Rust 2021 | 2バイトの符号なしデータから16ビット値を復元。 | [0x34, 0x12]はリトルエンディアンで4660、ビッグエンディアンで13330。[0xff, 0xff]はどちらも65535。 |

元の関数はcc・c++・rustcでコンパイルして実行しました。生成した命令列をLLVM MCでアセンブルし、Unicornで機械語を実行して、命令列の終端でレジスタの値を比較します。入力の32ビット値と結果にはEAX・W0・a0を使います。Rust側は2バイト配列を値で受け取ります。生成先では同じ2バイトを読み取り専用メモリに置き、EAX・X0・a0にそのアドレスを渡します。復元には作業レジスタEDX・W1・t0も使います。奇数アドレスとページ末尾の2バイトで繰り返し、データの読み取りがその2バイト内に収まることも調べます。

生成物は指定レジスタで値を受け渡す直線的な命令列です。エミュレータ上の結果と入力バイトの読み取りを観測しました。実デバイスの入出力、実機での所要時間、割り込み、リングの並行アクセス、OSの関数呼び出し規約は今回の範囲外です。

```sh
python repro/layer3_examples.py --embedded --out fresh-embedded.json
python repro/layer3.py --embedded-evidence fresh-embedded.json
```

[組み込みの入力と期待値](../repro/layer3-embedded-examples.json)・[コンパイラとエミュレータのバージョン、ハッシュ、実測結果](../repro/layer3-embedded-evidence.json)

## 科学計算・統計からの追加入力

ced8732で範囲外だった4,988方向のうち、RとJuliaの入力例で4方向が一致しました。各例でオペランドを変えた2種類を82出力すべてに試しました。全対応表では、追加した例での一致に✓²を付けています。

| 元の形式と処理 | 出力先 | 境界入力での実測結果 |
| --- | --- | --- |
| R · quantile(type = 7) | SQL / GNU awk | 欠損を除いて並べ替え、隣り合う値の間を補間。[8, NA, −4, 0, 4]では25パーセンタイルが−1、75パーセンタイルが5。空列・全欠損は欠損値、観測値1個ならその値。 |
| Julia · diff(diff(x)) ./ h² | SQL / GNU awk | 等間隔格子の各内点で二階差分を取り、間隔の二乗で割る。[0, 1, 4, 9, 16]では間隔2で3点とも0.5、間隔4で3点とも0.125。3点未満は空列、直線状の系列はすべて0。 |

両例の範囲は最大128点、絶対値100万以下の0.25刻みの有限値です。Rでは欠損値も扱います。取り込み可能なパーセンタイルは0・25・50・75・100、格子間隔は1・2・4・8です。表の実測は各例に示した2種類です。選んだ数値と補間の重みは2進数で正確に表現できるため、結果は許容誤差なしで比較しました。一般の浮動小数点誤差、NaNの伝播、不等間隔格子は今回の範囲外です。

元のコードはRscriptとJuliaで実行します。SQLiteにはJSON配列を:samplesに渡します。GNU awkには1回の起動につき1系列を1行1点で与え、欠損はNAと書きます。分位点は数値1個または欠損を、二階差分は内点の値を入力順に返します。生成コードはBledなしで実行できます。

```sh
python repro/layer3_examples.py --science --out fresh-science.json
python repro/layer3.py --science-evidence fresh-science.json
```

[科学計算の入力と期待値](../repro/layer3-science-examples.json)・[処理系のバージョン、ハッシュ、実測結果](../repro/layer3-science-evidence.json)

## Web・モバイル・関数型からの追加入力

前版9d30847で範囲外だった4,994方向のうち、3つの追加入力で6方向が一致しました。各例で元と変更後の2種類を82出力すべてに試しました。全対応表の✓²は追加した例での一致を表し、各言語ペアは1回だけ数えます。

| 分野・元の形式 | 追加した出力先 | 振る舞いと境界 |
| --- | --- | --- |
| Web・JavaScript | SQL / XSLT | デコード済みのクエリから、指定キーの値を出現順に取得。tagとlangを切り替え、キーなし・空文字・大小文字・重複・日本語・文字としての+と%2Bを比較。 |
| モバイル・Swift | SQL / XPath | 固定行高のリストで最初に見える行番号を0始まりで計算。負のスクロール位置は0行目。48ピクセルの位置は行高48なら1行目、行高64なら0行目。符号付き32ビットの両端も比較。 |
| 関数型・OCaml | SQL / XSLT | 数字列を左から畳み込み、97で割った余りをチェックサムとする。係数7では[1,2,3]と逆順の結果は66と65、係数11では49と95。空列は0。 |

クエリの入力はデコード済み文字列のペア列で、生のURLの解析は範囲外です。Swiftは整数ピクセル位置と固定行高から位置を求め、リスト末尾の補正は扱いません。畳み込みは最大128桁です。SQLにはJSON配列または整数を渡します。XMLではentries/pairのkeyとvalue、scroll/@offset、digits/digitを使い、XSLTはitems内のitem列または1つのresult要素を返します。

元のコードはNode.js・Swift・OCamlで実行し、生成したクエリはSQLite・libxml2・libxsltで実行します。結果を元の処理系・Bled・明示した期待値と照合し、3番目のオペランドと未対応な書き換えも別に検査します。再測定にはこれらの元の処理系、CPython 3.12、ingest追加パッケージ、lxml 5.4.0を用意します。

```sh
python repro/layer3_examples.py --out fresh-inputs.json
python repro/layer3.py --input-evidence fresh-inputs.json
```

[元のコード・入力・期待値](../repro/layer3-input-examples.json)・[処理系のバージョン・ハッシュ・実測結果](../repro/layer3-input-evidence.json)

## 前回追加したしきい値判定以外の出力

316a61fで範囲外だった5,062方向のうち、前回の9d30847で68方向が一致になりました。以前の全セルの判定をコミット316a61fと照合しています。全対応表では新規一致に✓+を付けました。

| 分野 | 入力として新規 | 出力として新規 |
| --- | --- | --- |
| Web・サーバー | 0 | 38 |
| OS・組み込み・低レベル | 6 | 0 |
| スマホ・デスクトップ | 0 | 6 |
| 銀行・基幹業務・企業システム | 1 | 0 |
| 通信・分散処理・関数型 | 0 | 6 |
| 科学計算・統計 | 0 | 6 |
| データベース・データ分析 | 18 | 6 |
| GPU・映像・ゲーム | 4 | 2 |
| 半導体・電子回路 | 12 | 0 |
| 工場・工作機械・物理シミュレーション | 11 | 1 |
| 運用・自動化・ビルド | 6 | 0 |
| 文書・画面・データ変換 | 9 | 3 |
| 設計検証・論理・量子計算 | 1 | 0 |

| 入力分野 | 元の形式 | 比較した振る舞い | 新しい出力先 | 一致方向数 |
| --- | --- | --- | --- | --- |
| OS・組み込み・低レベル | x86 assembly, Arm assembly, RISC-V assembly | 組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ | Python, JavaScript | 6 |
| 銀行・基幹業務・企業システム | COBOL | 符号なし金額の四捨五入結果または桁あふれ | Python | 1 |
| データベース・データ分析 | PL/SQL, T-SQL, PL/pgSQL | 手続き型クエリが返した整数または代入した値 | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 18 |
| GPU・映像・ゲーム | Metal Shading Language | Metalのカーネル実行後の共有バッファ全体 | OpenCL C | 1 |
| GPU・映像・ゲーム | CUDA C++ | CUDAの1ブロックを起動した後のバッファ全体 | OpenCL C | 1 |
| GPU・映像・ゲーム | OpenCL C | CPUでOpenCLを1次元実行し、範囲外の要素も含めて確認したバッファ | Python, JavaScript | 2 |
| 半導体・電子回路 | Verilog-AMS | 端子に直流電圧を印加したときの素子電流 | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 6 |
| 半導体・電子回路 | Verilog, SystemVerilog, VHDL | クロック・信号の各変化が落ち着いた時点の出力q | Python, JavaScript | 6 |
| 工場・工作機械・物理シミュレーション | Modelica | 指定した初期状態における時間微分 | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 6 |
| 工場・工作機械・物理シミュレーション | Ladder diagram | 接点の入力を順に切り替えたときのコイル出力 | Python, JavaScript, Structured Text | 3 |
| 工場・工作機械・物理シミュレーション | G-code | 絶対座標・相対座標での移動後のX・Y・送り速度 | Python, JavaScript | 2 |
| 運用・自動化・ビルド | CMake | CMakeの変数名で取得した文字列または未定義 | Python, JavaScript | 2 |
| 運用・自動化・ビルド | HCL, Nix | 属性名から取得した数値と未定義名 | Python, JavaScript | 4 |
| 文書・画面・データ変換 | LaTeX | 指定分を加減した後の節カウンターの値 | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 6 |
| 文書・画面・データ変換 | XPath, XQuery | 選択した要素の文字列値を文書順で取得 | XSLT | 2 |
| 文書・画面・データ変換 | XSLT | ルートテンプレートが出力する文字列 | XPath | 1 |
| 設計検証・論理・量子計算 | OpenQASM | 元のq[0]測定結果と、指定番号の量子ビットを追加で測定した結果 | Python | 1 |

前回はWeb・モバイル・関数型分野の出力側を拡張しました。今回の追加入力3件は上表に掲載しています。科学計算ではFortranへの出力が増えました。元のSASの行抽出は実測待ちです。

CUDAは競合のない1ブロック内の添字、Metalはグリッド全体の添字を使います。生成したOpenCL CはCPUのOpenCL処理系でグループサイズを指定して実行しました。ラダー図から生成したStructured TextはMatIECでコンパイルし、同じ入力を各スキャンで比較しました。電流と初期微分は−2・0・3での観測です。OpenQASMはゼロ初期化したレジスタの測定と添字の境界を扱います。

追加分のPython・JavaScriptはobserve(x)を呼び出します。SQLは:xに値を渡し、スカラー関数の出力はFree Pascal・OCaml・GNU Fortranで実行しました。生成したXSLTは選択したノードごとにitem要素を作り、空文字・順序・重複を保持します。先頭の文字列を取り出す逆向きの変換はXPathで文字列を返します。

| 記号 | 方向数 | 判定 |
| --- | --- | --- |
| ✓ | 5929 | 生成コードを実行し、元の処理系・Bled・生成先・期待値が一致 |
| S | 280 | 生成済み。元の処理系で観測できず |
| T | 220 | 生成済み。出力先の処理系で観測できず |
| B | 13 | 生成済み。元と出力先の両方で観測できず |
| – | 282 | 出力先に実装した観測範囲または固定オペランド条件の対象外 |

一致した方向のうち、同一分野内は501方向、分野をまたぐものは5428方向です。出発点は元のソースを構造化したBledのunitです。機械語からソースを復元する試験は今回の範囲外です。

## 比較の範囲

各形式で表に記載した方言の基本例を使い、C・C++・Rust・JavaScript・Swift・OCaml・R・Julia・COBOL・ABAPでは2つ目の例も使います。2種類の入力をそれぞれ一度Bledに取り込み、同じBledの命令とオペランドから各出力を書き出します。出力形式ごとに扱う振る舞いを定め、分野をまたいでも観測内容と値の受け渡し方が合う組み合わせを試します。3種類のアセンブリでは元の入力レジスタを保持します。

整数の条件判定では、符号付き32ビット整数の非負範囲を共通部分とし、しきい値7と8を入力0・6・7・8・9・2,147,483,647で比較します。クロック付き回路ではクロックやデータが変化するたびにqを観測します。基本例では、SQLは重複を含めて整列したID、XPathは文書順の文字列、XSLTは最初の文字列を観測します。制御装置のスキャン、描画した画素、取得した行には、それぞれ専用の入力と期待値があります。

各出力は固定したフィールドと可変オペランド1つを扱います。整数リテラルは1～9、シェーダー定数は1.0～9.0、信号名や依存先の名前は各例にある候補に限定しました。実測した2値は下表に示します。生成物が言語の断片である場合、テストベンチ・テーブル・クエリホストなどはレイヤー2と同じものを用意します。生成部分はBledなしで動作します。Makeは更新要否の問い合わせに限定しました。速度、実アプリ全体の移行、例の外の振る舞いは今回の測定範囲外です。

生成できた各方向で2種類の生成コードのハッシュ、観測の種類、実行入力のハッシュを照合します。同じ出力コード・同じ処理系・同じ入力なら実行結果を共有します。生成先で得た出力をBledと境界値の期待結果の両方に照合し、変更前後を交換すると少なくとも1つの観測値が異なることも確認します。公開例を使った開発者による測定です。

## 再現手順

CPython 3.12を使用します。リポジトリ直下で次を実行すると、全方向のコードを再生成し、保存した実測記録と日英の表に照合できます。最後の4コマンドはJavaScriptの例をPythonに変換し、実行する手順です。

```sh
python -m pip install ".[ingest]"
python repro/layer3.py
python -c "from pathlib import Path; Path('fee.js').write_text('function free(amount) { return amount >= 7; }')"
python -m bled ingest read javascript fee.js -o unit.json
python -m bled ingest export unit.json --to python -o generated.py
python -I -S -c "import runpy; f = runpy.run_path('generated.py')['free']; print([f(i) for i in (6,7,8)])"
```

しきい値判定以外では、次の例でCOBOLの十進数フィールドをPythonに書き出せます。COBOL側の観測と同じ丸めを伴う代入を行い、結果は順に0.00、0.01、overflowになります。

```sh
python -c "from pathlib import Path; Path('amount.cob').write_text('01 AMOUNT PIC 9(7)V9(2).', encoding='ascii')"
python -m bled ingest read cobol amount.cob -o amount.json
python -m bled ingest export amount.json --to python -o amount.py
python -I -S -c "import runpy; f = runpy.run_path('amount.py')['observe']; print([f(x) for x in ('0.004','0.005','9999999.995')])"
```

処理系から再測定する場合はCIと同じ環境でlayer2.pyの対象スイートを実行し、そのJSONをlayer3_evidence.pyに渡します。6組のCI成果物layer3-*.jsonをlayer3.py --collect DIRで集約できます。公開記録には手元のCUDA・DAXでの生成コード実行と、以前同じソースで記録した元の処理系の観測値も含みます。CIはホスト上で利用可能な処理系を担当します。バージョン、入力とコードのハッシュ、実際の出力は実測記録に収録しています。

追加分は対象の処理系を用意し、repro/layer3_domains.py --out extra.jsonで再実行できます。CIは共通の出力先・OpenCL・Structured Textの3組に分けて実行します。3件のJSONをrepro/layer3.py --domain-evidence FILE1 FILE2 FILE3に渡すと、対象コードを再生成し、変更前後のコード・入力のハッシュと、生成先・Bled・元の処理系・期待値を照合します。

[Domain receipts](../repro/layer3-domain-evidence.json) · [CI](../.github/workflows/ci.yml) · [JSON](../repro/layer3-evidence.json) · [Inputs](../repro/layer2_inputs.py) · [レイヤー1・2](layer1-inputs.ja.md)

## 分野ごとの一致方向数

縦が入力分野、横が出力分野です。各セルは一致した方向数／試した方向数です。

| 入力／出力 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 Web・サーバー | 64/64 | 56/56 | 40/40 | 16/48 | 56/56 | 40/48 | 64/64 | 64/64 | 32/32 | 32/32 | 64/64 | 48/48 | 40/40 |
| 2 OS・組み込み・低レベル | 56/56 | 49/49 | 35/35 | 14/42 | 49/49 | 35/42 | 56/56 | 56/56 | 28/28 | 28/28 | 56/56 | 42/42 | 35/35 |
| 3 スマホ・デスクトップ | 40/40 | 35/35 | 25/25 | 10/30 | 35/35 | 25/30 | 40/40 | 40/40 | 20/20 | 20/20 | 40/40 | 30/30 | 25/25 |
| 4 銀行・基幹業務・企業システム | 16/48 | 14/42 | 10/30 | 4/36 | 14/42 | 10/36 | 16/48 | 16/48 | 8/24 | 8/24 | 16/48 | 12/36 | 10/30 |
| 5 通信・分散処理・関数型 | 56/56 | 49/49 | 35/35 | 14/42 | 49/49 | 35/42 | 56/56 | 56/56 | 28/28 | 28/28 | 56/56 | 42/42 | 35/35 |
| 6 科学計算・統計 | 40/48 | 35/42 | 25/30 | 10/36 | 35/42 | 25/36 | 40/48 | 40/48 | 20/24 | 20/24 | 40/48 | 30/36 | 25/30 |
| 7 データベース・データ分析 | 64/64 | 56/56 | 40/40 | 16/48 | 56/56 | 40/48 | 64/64 | 64/64 | 32/32 | 32/32 | 64/64 | 48/48 | 40/40 |
| 8 GPU・映像・ゲーム | 64/64 | 56/56 | 40/40 | 16/48 | 56/56 | 40/48 | 64/64 | 64/64 | 32/32 | 32/32 | 64/64 | 48/48 | 40/40 |
| 9 半導体・電子回路 | 32/32 | 28/28 | 20/20 | 8/24 | 28/28 | 20/24 | 32/32 | 32/32 | 16/16 | 16/16 | 32/32 | 24/24 | 20/20 |
| 10 工場・工作機械・物理シミュレーション | 32/32 | 28/28 | 20/20 | 8/24 | 28/28 | 20/24 | 32/32 | 32/32 | 16/16 | 16/16 | 32/32 | 24/24 | 20/20 |
| 11 運用・自動化・ビルド | 64/64 | 56/56 | 40/40 | 16/48 | 56/56 | 40/48 | 64/64 | 64/64 | 32/32 | 32/32 | 64/64 | 48/48 | 40/40 |
| 12 文書・画面・データ変換 | 48/48 | 42/42 | 30/30 | 12/36 | 42/42 | 30/36 | 48/48 | 48/48 | 24/24 | 24/24 | 48/48 | 36/36 | 30/30 |
| 13 設計検証・論理・量子計算 | 40/40 | 35/35 | 25/25 | 10/30 | 35/35 | 25/30 | 40/40 | 40/40 | 20/20 | 20/20 | 40/40 | 30/30 | 25/25 |

## 分野ごとに置いた前提

| 分野 | 観測の範囲 |
| --- | --- |
| Web・サーバー | 注文額の条件式とJavaScriptでのクエリ値の取得を観測。ネットワーク入出力は範囲外。 |
| OS・組み込み・低レベル | 条件式と1命令の加算に加え、Cのビット抽出・C++のリング位置・Rustのバイト復元を3命令セットで比較。フラグや作業レジスタは結果比較の範囲外。 |
| スマホ・デスクトップ | メソッドや関数を直接呼び出す。アプリのライフサイクルと画面のイベント処理は範囲外。 |
| 銀行・基幹業務・企業システム | COBOLは代入時の丸めと桁あふれ、RPG・PL/Iは指定桁数で表現できるかを扱う。追加入力例では端数を丸めた金額と通貨別の台帳合計を比較。 |
| 通信・分散処理・関数型 | スカラー述語と、OCamlでの順序付き左畳み込みを扱う。メッセージ順序、ストリームの遅延評価、分散処理の障害は範囲外。 |
| 科学計算・統計 | スカラー述語に加え、Rの分位点とJuliaの内点の二階差分でベクトル入力を観測。SASの行抽出は別の観測項目。 |
| データベース・データ分析 | スキーマを固定。行ID、金額、グラフの一致、RDFの変数束縛を個別に扱い、順序・重複はクエリごとの期待値に従う。 |
| GPU・映像・ゲーム | カーネルのブロック内添字とグリッド全体の添字を区別。頂点・画素・起動数を個別に観測し、ゲームスクリプトの条件式はフレーム全体を扱わない。 |
| 半導体・電子回路 | デジタル回路は安定後の2値クロック波形、アナログ回路は印加電圧での静的な電流。遅延、X/Zの伝播、過渡応答は範囲外。 |
| 工場・工作機械・物理シミュレーション | PLCのスキャン、工作機械の絶対・相対移動、初期状態での時間微分は別々の観測。実機の駆動は範囲外。 |
| 運用・自動化・ビルド | 真偽値・出力行・タイムスタンプによる更新判定・設定値の取得を区別。Makeのレシピ本体の実行は範囲外。 |
| 文書・画面・データ変換 | 表セルの状態、CSSの計算後の余白、TeXカウンター、XMLの結果列をそれぞれの処理系で観測。ページ全体の見た目は範囲外。 |
| 設計検証・論理・量子計算 | 述語ごとの値域を使用し、Alloyは符号付き5ビット整数。OpenQASMはゼロ初期化した量子ビットと添字の境界を確認。一般的な定理や量子回路の等価性は範囲外。 |

## 基本例の観測内容と実行環境

| 形式 | 方言 | 変更前→変更後 | 観測内容 | 処理系または制限 |
| --- | --- | --- | --- | --- |
| JavaScript | ECMAScript | 7 → 8 | 各整数に対する真偽値 | v22.18.0 |
| TypeScript | TypeScript | 7 → 8 | 各整数に対する真偽値 | v22.18.0 |
| Python | CPython 3.12 / Bled flow | 7 → 8 | 各整数に対する真偽値 | Python 3.12.16 |
| Java | Java | 7 → 8 | 各整数に対する真偽値 | openjdk 17.0.21.1 2026-11-17 |
| C# | C# | 7 → 8 | 各整数に対する真偽値 | Mono C# compiler version 6.8.0.105 / Mono JIT compiler version 6.8.0.105 (Debian 6.8.0.105+dfsg-3.6ubuntu2 Sun Mar 31 02:55:28 UTC 2024) |
| PHP | PHP | 7 → 8 | 各整数に対する真偽値 | PHP 8.3.6 (cli) (built: Nov 18 2026 23:42:07) (NTS) |
| Ruby | Ruby | 7 → 8 | 各整数に対する真偽値 | ruby 3.2.3 (2024-01-18 revision 52bb2ac0a6) [x86_64-linux-gnu] |
| Go | Go | 7 → 8 | 各整数に対する真偽値 | go version go1.26.11 linux/amd64 |
| C | ISO C99 | 7 → 8 | 各整数に対する真偽値 | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| C++ | ISO C++17 | 7 → 8 | 各整数に対する真偽値 | g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| Rust | Rust 2021 | 7 → 8 | 各整数に対する真偽値 | rustc 1.100.0 (0ef1bc386 2026-11-09) |
| Ada | Ada 2012 | 7 → 8 | 各整数に対する真偽値 | GNATMAKE 13.3.0 |
| x86 assembly | x86-32 / Intel | 7 → 8 | 組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 |
| Arm assembly | AArch64 / A64 | 7 → 8 | 組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 |
| RISC-V assembly | RV32I | 7 → 8 | 組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 |
| Swift | Swift | 7 → 8 | 各整数に対する真偽値 | Swift version 6.4.3 (swift-6.4.3-RELEASE) |
| Kotlin | Kotlin | 7 → 8 | 各整数に対する真偽値 | info: kotlinc-jvm 2.4.21 (JRE 17.0.21.1+2) |
| Objective-C | Objective-C | 7 → 8 | 各整数に対する真偽値 | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| Dart | Dart | 7 → 8 | 各整数に対する真偽値 | Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" |
| Object Pascal (Delphi) | Delphi / Object Pascal | 7 → 8 | 各整数に対する真偽値 | 3.2.2 |
| COBOL | COBOL free-format / DATA DIVISION | 7 → 8 | 符号なし金額の四捨五入結果または桁あふれ | cobc (GnuCOBOL) 3.1.2.0 |
| RPG | ILE RPG free form | 7 → 8 | 宣言された総桁数・小数桁数で正負の値を丸めず表現できるか | IBM iのILE RPGでパック十進数の代入と桁あふれを観測する環境が必要 |
| PL/I | Enterprise PL/I | 7 → 8 | 宣言された総桁数・小数桁数で正負の値を丸めず表現できるか | Enterprise PL/Iで固定小数点の代入と桁あふれを観測する環境が必要 |
| ABAP | ABAP | 7 → 8 | 各整数に対する真偽値 | abaplint transpiler/runtime 2.14.41 |
| Apex | Salesforce Apex | 7 → 8 | 各整数に対する真偽値 | 認証済みSalesforceサンドボックスが必要 |
| VBA | Excel VBA | 7 → 8 | 各整数に対する真偽値 | CIにExcelがなく、手元の過去の試験でも両方のマクロ呼び出しをExcelが拒否 |
| Erlang | Erlang/OTP | 7 → 8 | 各整数に対する真偽値 | Erlang/OTP 25 |
| Elixir | Elixir | 7 → 8 | 各整数に対する真偽値 | Elixir 1.14.0 (compiled with Erlang/OTP 24) |
| Scala | Scala 2 | 7 → 8 | 各整数に対する真偽値 | Scala code runner version 2.11.12 -- Copyright 2002-2017, LAMP/EPFL |
| Clojure | Clojure | 7 → 8 | 各整数に対する真偽値 | 1.11.1 |
| Haskell | Haskell 2010 | 7 → 8 | 各整数に対する真偽値 | runghc 9.14.1 |
| F# | F# | 7 → 8 | 各整数に対する真偽値 | 11.0.100 |
| OCaml | OCaml | 7 → 8 | 各整数に対する真偽値 | The OCaml toplevel, version 4.14.1 |
| Fortran | Fortran 90 free form | 7 → 8 | 各整数に対する真偽値 | GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| R | R | 7 → 8 | 各整数に対する真偽値 | Rscript (R) version 4.3.3 (2024-02-29) |
| Julia | Julia | 7 → 8 | 各整数に対する真偽値 | julia version 1.13.4 |
| MATLAB | MATLAB | 7 → 8 | 各整数に対する真偽値 | GNU Octave, version 8.4.0 |
| SAS | Base SAS DATA step | 7 → 8 | DATAステップの条件に該当する行 | SASのバッチ処理系と実行セッションが必要 |
| Wolfram Language | Wolfram Language | 7 → 8 | 各整数に対する真偽値 | Mathics3 9.0.0 |
| SQL | SQL SELECT | 7 → 8 | 抽出した行IDを重複も含めて整列 | SQLite 3.45.1 |
| PL/SQL | Oracle PL/SQL block body | 7 → 8 | 手続き型クエリが返した整数または代入した値 | Oracle AI Database 26ai Free Release 23.26.4.0.0 |
| T-SQL | Transact-SQL batch statement | 7 → 8 | 手続き型クエリが返した整数または代入した値 | Microsoft SQL Server 2025 (RTM-CU3) (KB5077896) - 17.0.4025.3 (X64) |
| PL/pgSQL | PostgreSQL PL/pgSQL function body | 7 → 8 | 手続き型クエリが返した整数または代入した値 | PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) |
| DAX | Power BI DAX measure | 7 → 8 | 境界額で条件分岐した後の料金 | Excel Data Model DAX 16.0.20625 |
| Power Query M | Power Query M | 7 → 8 | 境界額で条件分岐した後の料金 | Microsoft PQTest 2.160.2+54db5752901118d15baa25d39ece72018bd397ff |
| Cypher | openCypher | 7 → 8 | 一致したOrderノードのIDを整列 | Neo4j/5.26.34 |
| SPARQL | SPARQL 1.1 | 7 → 8 | 条件に合うRDF主語を解の重複も含めて整列 | rdflib 7.1.4 |
| CUDA C++ | CUDA C++ | 7 → 8 | CUDAの1ブロックを起動した後のバッファ全体 | NVIDIA NVRTC 12.9 / NVIDIA GeForce RTX 4090 / CUDA driver API 13030 / CuPy 13.6.0 |
| OpenCL C | OpenCL C 1.2 | 7 → 8 | CPUでOpenCLを1次元実行し、範囲外の要素も含めて確認したバッファ | Portable Computing Language 5.0+debian (CPU) |
| GLSL | GLSL 450 | 7.0 → 8.0 | 投入した頂点ごとのgl_Positionを4成分で取得 | moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 |
| HLSL | HLSL pixel shader | 7.0 → 8.0 | コンパイルしたHLSLが実際に描画した浮動小数点RGBA画素 | moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 / Glslang Version: 11:15.1.0 |
| WGSL | WebGPU WGSL | 7 → 8 | 元のWGSLを起動し、観測用のカウンターを加えた版で呼び出し数を測定 | wgpu 0.24.0 / llvmpipe (LLVM 20.1.2, 256 bits) |
| Metal Shading Language | Metal kernel parameter | 7 → 8 | Metalのカーネル実行後の共有バッファ全体 | Metal / Apple Paravirtual device / 26.7.2 |
| Lua | Lua 5.4 | 7 → 8 | 各整数に対する真偽値 | Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio |
| GDScript | Godot 4 GDScript | 7 → 8 | 各整数に対する真偽値 | 4.4.1.stable.official.49a5bc7b6 |
| Verilog | IEEE 1364 | d → alt | クロック・信号の各変化が落ち着いた時点の出力q | Icarus Verilog version 12.0 (stable) () |
| SystemVerilog | IEEE 1800 | d → alt | クロック・信号の各変化が落ち着いた時点の出力q | Icarus Verilog version 12.0 (stable) () |
| VHDL | VHDL RTL | d → alt | クロック・信号の各変化が落ち着いた時点の出力q | GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] |
| Verilog-AMS | Verilog-AMS analog block | 7 → 8 | 端子に直流電圧を印加したときの素子電流 | OpenVAF-reloaded unknown / ngspice-45.2 : Circuit level simulation program |
| Ladder diagram | IEC 61131-3 / PLCopen TC6 2.01 LD | Start → Enable | 接点の入力を順に切り替えたときのコイル出力 | Beremiz 1.5.1 + MatIEC dd35fae5004b |
| Structured Text | IEC 61131-3 ST | 7 → 8 | 各整数に対する真偽値 | matiec version 0.1 / dd35fae5004b5c678a8e31d0afe96fd504f7166b |
| G-code | RS274 / G1 | 7 → 8 | 絶対座標・相対座標での移動後のX・Y・送り速度 | pygcode 0.2.1 |
| Modelica | Modelica equation section | 7 → 8 | 指定した初期状態における時間微分 | OpenModelica 1.25.3 |
| Bash | GNU Bash | 7 → 8 | 各整数で標準出力に出る行 | GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) |
| PowerShell | PowerShell | 7 → 8 | 各整数に対する真偽値 | PowerShell 7.6.10 |
| Perl | Perl 5 | 7 → 8 | 各整数に対する真偽値 | Perl v5.38.2 |
| AWK | POSIX awk | 7 → 8 | 条件を満たす行から取り出したフィールド | GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) |
| Make | GNU Make | input → source | GNU makeが時刻から再ビルドを要すると判断するか | GNU Make 4.3 |
| CMake | CMake language | 7 → 8 | CMakeの変数名で取得した文字列または未定義 | cmake version 3.31.6 |
| HCL | HCL2 native syntax | 7 → 8 | 属性名から取得した数値と未定義名 | dep	github.com/hashicorp/hcl/v2	v2.23.0	h1:Fphj1/gCylPxHutVSEOf2fBOh1VE4AuLV7+kbJf3qos= |
| Nix | Nix expression | 7 → 8 | 属性名から取得した数値と未定義名 | nix-instantiate (Nix) 2.18.1 |
| HTML | HTML5 table cell fragment | 7 → 8 | 行・セル番号でDOMを引き、結合列数と文字列またはnullを取得 | jsdom 26.1.0 |
| CSS | CSS | 7 → 8 | クラス一致とインライン指定を含む左余白の計算値（CSSピクセル） | jsdom 26.1.0 |
| LaTeX | LaTeX2e | 7 → 8 | 指定分を加減した後の節カウンターの値 | pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) |
| XSLT | XSLT 1.0 | 7 → 8 | ルートテンプレートが出力する文字列 | libxslt 1.1.43 |
| XPath | XPath 1.0 | 7 → 8 | 選択した要素の文字列値を文書順で取得 | libxml2 2.13.8 |
| XQuery | XQuery 3.1 | 7 → 8 | 選択した要素の文字列値を文書順で取得 | BaseX 10.5-1 |
| TLA+ | TLA+ operator definition | 7 → 8 | 各整数に対する真偽値 | tla2tools-1.7.4.jar sha256 936a262061c91469 |
| Alloy | Alloy 6 | 7 → 8 | 符号付き5ビット整数を与えたときに述語が成立するか | alloy-6.2.0.jar sha256 6037cbeee0e8423c |
| Prolog | ISO Prolog | 7 → 8 | 各整数に対する真偽値 | SWI-Prolog version 9.0.4 for x86_64-linux |
| Lean | Lean 4 | 7 → 8 | 各整数に対する真偽値 | Lean (version 4.19.0, x86_64-unknown-linux-gnu, commit 6caaee842e94, Release) |
| OpenQASM | OpenQASM 3.0 | 7 → 8 | 元のq[0]測定結果と、指定番号の量子ビットを追加で測定した結果 | amazon-braket-default-simulator 1.32.0 |

## 1. Web・サーバーへの出力

| 入力 ↓ ／ 出力 → | JavaScript | TypeScript | Python | Java | C# | PHP | Ruby | Go |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| x86 assembly | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| COBOL | ✓³ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | S | S | S | S | S | S | S | S |
| PL/I | S | S | S | S | S | S | S | S |
| ABAP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Apex | S | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SAS | S | S | S | S | S | S | S | S |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SQL | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| PL/SQL | ✓+ | ✓³ | ✓+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| T-SQL | ✓+ | ✓³ | ✓+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| PL/pgSQL | ✓+ | ✓³ | ✓+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| DAX | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Power Query M | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Cypher | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| SPARQL | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| CUDA C++ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Metal Shading Language | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Verilog | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓+ | ✓³ | ✓+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Ladder diagram | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| G-code | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓+ | ✓³ | ✓+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Bash | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| PowerShell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| AWK | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| Make | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| CMake | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| HCL | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| Nix | ✓+ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| HTML | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓+ | ✓³ | ✓+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| XSLT | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| XPath | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| XQuery | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| TLA+ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Alloy | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Prolog | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OpenQASM | ✓³ | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 2. OS・組み込み・低レベルへの出力

| 入力 ↓ ／ 出力 → | C | C++ | Rust | Ada | x86 assembly | Arm assembly | RISC-V assembly |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Python | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Java | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| C# | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| PHP | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Ruby | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Go | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| C | ✓ | ✓ | ✓ | ✓ | ✓² | ✓² | ✓² |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓² | ✓² | ✓² |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓² | ✓² | ✓² |
| Ada | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ |
| Swift | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Dart | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | S | S | S | – | S | S | S |
| PL/I | S | S | S | – | S | S | S |
| ABAP | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Apex | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Elixir | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Scala | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Clojure | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Haskell | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| F# | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| OCaml | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Fortran | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| R | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Julia | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| SAS | S | S | S | – | S | S | S |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| T-SQL | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| PL/pgSQL | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| DAX | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| Power Query M | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| GDScript | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Perl | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Alloy | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ |
| Prolog | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| Lean | ✓ | ✓ | ✓ | ✓ | ✓³ | ✓³ | ✓³ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 3. スマホ・デスクトップへの出力

| 入力 ↓ ／ 出力 → | Swift | Kotlin | Objective-C | Dart | Object Pascal (Delphi) |
| --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | ✓ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓ | ✓ | ✓ | ✓ | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | ✓ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | S | S | – | – | S |
| PL/I | S | S | – | – | S |
| ABAP | ✓ | ✓ | ✓ | ✓ | ✓ |
| Apex | S | S | S | S | S |
| VBA | S | S | S | S | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | ✓ |
| SAS | S | S | – | – | S |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | ✓ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓+ |
| T-SQL | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓+ |
| PL/pgSQL | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓+ |
| DAX | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ |
| Power Query M | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓ | ✓ | ✓ | ✓ | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | ✓ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓+ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓ | ✓ | ✓ | ✓ | ✓ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓+ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓ | ✓ | ✓ | ✓ | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | ✓ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓+ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Alloy | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ |
| Prolog | ✓ | ✓ | ✓ | ✓ | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | ✓ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 4. 銀行・基幹業務・企業システムへの出力

| 入力 ↓ ／ 出力 → | COBOL | RPG | PL/I | ABAP | Apex | VBA |
| --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓³ | – | – | ✓ | T | T |
| TypeScript | ✓³ | – | – | ✓ | T | T |
| Python | ✓³ | – | – | ✓ | T | T |
| Java | ✓³ | – | – | ✓ | T | T |
| C# | ✓³ | – | – | ✓ | T | T |
| PHP | ✓³ | – | – | ✓ | T | T |
| Ruby | ✓³ | – | – | ✓ | T | T |
| Go | ✓³ | – | – | ✓ | T | T |
| C | ✓³ | – | – | ✓ | T | T |
| C++ | ✓³ | – | – | ✓ | T | T |
| Rust | ✓³ | – | – | ✓ | T | T |
| Ada | ✓³ | – | – | ✓ | T | T |
| x86 assembly | ✓⁵ | T | T | ✓⁵ | T | T |
| Arm assembly | ✓⁵ | T | T | ✓⁵ | T | T |
| RISC-V assembly | ✓⁵ | T | T | ✓⁵ | T | T |
| Swift | ✓³ | – | – | ✓ | T | T |
| Kotlin | ✓³ | – | – | ✓ | T | T |
| Objective-C | ✓³ | – | – | ✓ | T | T |
| Dart | ✓³ | – | – | ✓ | T | T |
| Object Pascal (Delphi) | ✓³ | – | – | ✓ | T | T |
| COBOL | ✓ | T | T | ✓² | T | T |
| RPG | – | B | B | – | – | – |
| PL/I | – | B | B | – | – | – |
| ABAP | ✓² | – | – | ✓ | T | T |
| Apex | S | – | – | S | B | B |
| VBA | S | – | – | S | B | B |
| Erlang | ✓³ | – | – | ✓ | T | T |
| Elixir | ✓³ | – | – | ✓ | T | T |
| Scala | ✓³ | – | – | ✓ | T | T |
| Clojure | ✓³ | – | – | ✓ | T | T |
| Haskell | ✓³ | – | – | ✓ | T | T |
| F# | ✓³ | – | – | ✓ | T | T |
| OCaml | ✓³ | – | – | ✓ | T | T |
| Fortran | ✓³ | – | – | ✓ | T | T |
| R | ✓³ | – | – | ✓ | T | T |
| Julia | ✓³ | – | – | ✓ | T | T |
| MATLAB | ✓³ | – | – | ✓ | T | T |
| SAS | – | B | B | – | – | – |
| Wolfram Language | ✓³ | – | – | ✓ | T | T |
| SQL | ✓⁵ | T | T | ✓⁵ | T | T |
| PL/SQL | ✓⁵ | T | T | ✓⁵ | T | T |
| T-SQL | ✓⁵ | T | T | ✓⁵ | T | T |
| PL/pgSQL | ✓⁵ | T | T | ✓⁵ | T | T |
| DAX | ✓⁵ | – | – | ✓⁵ | T | T |
| Power Query M | ✓⁵ | – | – | ✓⁵ | T | T |
| Cypher | ✓⁵ | T | T | ✓⁵ | T | T |
| SPARQL | ✓⁵ | T | T | ✓⁵ | T | T |
| CUDA C++ | ✓⁵ | T | T | ✓⁵ | T | T |
| OpenCL C | ✓⁵ | T | T | ✓⁵ | T | T |
| GLSL | ✓⁵ | – | – | ✓⁵ | T | T |
| HLSL | ✓⁵ | – | – | ✓⁵ | T | T |
| WGSL | ✓⁵ | T | T | ✓⁵ | T | T |
| Metal Shading Language | ✓⁵ | T | T | ✓⁵ | T | T |
| Lua | ✓³ | – | – | ✓ | T | T |
| GDScript | ✓³ | – | – | ✓ | T | T |
| Verilog | ✓⁵ | T | T | ✓⁵ | T | T |
| SystemVerilog | ✓⁵ | T | T | ✓⁵ | T | T |
| VHDL | ✓⁵ | T | T | ✓⁵ | T | T |
| Verilog-AMS | ✓⁵ | – | – | ✓⁵ | T | T |
| Ladder diagram | ✓⁵ | – | – | ✓⁵ | T | T |
| Structured Text | ✓³ | – | – | ✓ | T | T |
| G-code | ✓⁵ | T | T | ✓⁵ | T | T |
| Modelica | ✓⁵ | – | – | ✓⁵ | T | T |
| Bash | ✓⁵ | – | – | ✓⁵ | T | T |
| PowerShell | ✓³ | – | – | ✓ | T | T |
| Perl | ✓³ | – | – | ✓ | T | T |
| AWK | ✓⁵ | – | – | ✓⁵ | T | T |
| Make | ✓⁵ | – | – | ✓⁵ | T | T |
| CMake | ✓⁵ | – | – | ✓⁵ | T | T |
| HCL | ✓⁵ | – | – | ✓⁵ | T | T |
| Nix | ✓⁵ | – | – | ✓⁵ | T | T |
| HTML | ✓⁵ | – | – | ✓⁵ | T | T |
| CSS | ✓⁵ | T | T | ✓⁵ | T | T |
| LaTeX | ✓⁵ | – | – | ✓⁵ | T | T |
| XSLT | ✓⁵ | T | T | ✓⁵ | T | T |
| XPath | ✓⁵ | T | T | ✓⁵ | T | T |
| XQuery | ✓⁵ | T | T | ✓⁵ | T | T |
| TLA+ | ✓³ | – | – | ✓ | T | T |
| Alloy | ✓⁵ | – | – | ✓⁵ | T | T |
| Prolog | ✓³ | – | – | ✓ | T | T |
| Lean | ✓³ | – | – | ✓ | T | T |
| OpenQASM | ✓⁵ | – | – | ✓⁵ | T | T |

## 5. 通信・分散処理・関数型への出力

| 入力 ↓ ／ 出力 → | Erlang | Elixir | Scala | Clojure | Haskell | F# | OCaml |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | – | – | S | – | – | – | S |
| PL/I | – | – | S | – | – | – | S |
| ABAP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Apex | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SAS | – | – | S | – | – | – | S |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ |
| T-SQL | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ |
| PL/pgSQL | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ |
| DAX | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Power Query M | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Alloy | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Prolog | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 6. 科学計算・統計への出力

| 入力 ↓ ／ 出力 → | Fortran | R | Julia | MATLAB | SAS | Wolfram Language |
| --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| Swift | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| RPG | S | S | S | S | B | – |
| PL/I | S | S | S | S | B | – |
| ABAP | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Apex | S | S | S | S | – | S |
| VBA | S | S | S | S | – | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| SAS | S | S | S | S | B | – |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| PL/SQL | ✓+ | ✓³ | ✓³ | ✓³ | T | ✓⁵ |
| T-SQL | ✓+ | ✓³ | ✓³ | ✓³ | T | ✓⁵ |
| PL/pgSQL | ✓+ | ✓³ | ✓³ | ✓³ | T | ✓⁵ |
| DAX | ✓³ | ✓³ | ✓³ | ✓³ | – | ✓⁵ |
| Power Query M | ✓³ | ✓³ | ✓³ | ✓³ | – | ✓⁵ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| WGSL | ✓³ | ✓³ | ✓³ | ✓³ | T | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| Lua | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| Verilog-AMS | ✓+ | ✓³ | ✓³ | ✓³ | – | ✓⁵ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| Structured Text | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| Modelica | ✓+ | ✓³ | ✓³ | ✓³ | – | ✓⁵ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| PowerShell | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| LaTeX | ✓+ | ✓³ | ✓³ | ✓³ | – | ✓⁵ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | T | ✓⁵ |
| TLA+ | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Alloy | ✓³ | ✓³ | ✓³ | ✓³ | – | ✓⁵ |
| Prolog | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | – | ✓⁵ |

## 7. データベース・データ分析への出力

| 入力 ↓ ／ 出力 → | SQL | PL/SQL | T-SQL | PL/pgSQL | DAX | Power Query M | Cypher | SPARQL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓² | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| TypeScript | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Python | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Java | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C# | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| PHP | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Ruby | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Go | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C++ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Rust | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Ada | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓² | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Kotlin | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Objective-C | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Dart | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Object Pascal (Delphi) | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| COBOL | ✓² | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | S | S | S | S | – | S | – | – |
| PL/I | S | S | S | S | – | S | – | – |
| ABAP | ✓² | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Apex | S | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S | S |
| Erlang | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Elixir | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Scala | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Clojure | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Haskell | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| F# | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| OCaml | ✓² | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Fortran | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| R | ✓² | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Julia | ✓² | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| MATLAB | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| SAS | S | S | S | S | – | S | – | – |
| Wolfram Language | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| SQL | ✓ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓+ | ✓ | ✓ | ✓ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| T-SQL | ✓+ | ✓ | ✓ | ✓ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| PL/pgSQL | ✓+ | ✓ | ✓ | ✓ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| DAX | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓ | ✓ | ✓⁵ | ✓⁵ |
| Power Query M | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓ | ✓ | ✓⁵ | ✓⁵ |
| Cypher | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓⁵ |
| SPARQL | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| GDScript | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓+ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓+ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Perl | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓+ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Alloy | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ |
| Prolog | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Lean | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 8. GPU・映像・ゲームへの出力

| 入力 ↓ ／ 出力 → | CUDA C++ | OpenCL C | GLSL | HLSL | WGSL | Metal Shading Language | Lua | GDScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| TypeScript | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Python | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Java | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| C# | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| PHP | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Ruby | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Go | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| C | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| C++ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Rust | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Ada | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Kotlin | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Objective-C | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Dart | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Object Pascal (Delphi) | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | – | – | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – | – | – |
| ABAP | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Apex | S | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S | S |
| Erlang | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Elixir | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Scala | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Clojure | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Haskell | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| F# | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| OCaml | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Fortran | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| R | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Julia | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| MATLAB | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| SAS | – | – | – | – | – | – | S | – |
| Wolfram Language | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| PL/SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| T-SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/pgSQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| DAX | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Power Query M | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| CUDA C++ | ✓ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓⁵ | ✓⁵ | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓+ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓⁵ | ✓⁵ |
| Lua | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| GDScript | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| PowerShell | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Perl | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Alloy | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Prolog | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| Lean | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓ | ✓ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 9. 半導体・電子回路への出力

| 入力 ↓ ／ 出力 → | Verilog | SystemVerilog | VHDL | Verilog-AMS |
| --- | --- | --- | --- | --- |
| JavaScript | ✓³ | ✓³ | ✓³ | ✓³ |
| TypeScript | ✓³ | ✓³ | ✓³ | ✓³ |
| Python | ✓³ | ✓³ | ✓³ | ✓³ |
| Java | ✓³ | ✓³ | ✓³ | ✓³ |
| C# | ✓³ | ✓³ | ✓³ | ✓³ |
| PHP | ✓³ | ✓³ | ✓³ | ✓³ |
| Ruby | ✓³ | ✓³ | ✓³ | ✓³ |
| Go | ✓³ | ✓³ | ✓³ | ✓³ |
| C | ✓³ | ✓³ | ✓³ | ✓³ |
| C++ | ✓³ | ✓³ | ✓³ | ✓³ |
| Rust | ✓³ | ✓³ | ✓³ | ✓³ |
| Ada | ✓³ | ✓³ | ✓³ | ✓³ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓³ | ✓³ | ✓³ | ✓³ |
| Kotlin | ✓³ | ✓³ | ✓³ | ✓³ |
| Objective-C | ✓³ | ✓³ | ✓³ | ✓³ |
| Dart | ✓³ | ✓³ | ✓³ | ✓³ |
| Object Pascal (Delphi) | ✓³ | ✓³ | ✓³ | ✓³ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | S | S | S | – |
| PL/I | S | S | S | – |
| ABAP | ✓³ | ✓³ | ✓³ | ✓³ |
| Apex | S | S | S | S |
| VBA | S | S | S | S |
| Erlang | ✓³ | ✓³ | ✓³ | ✓³ |
| Elixir | ✓³ | ✓³ | ✓³ | ✓³ |
| Scala | ✓³ | ✓³ | ✓³ | ✓³ |
| Clojure | ✓³ | ✓³ | ✓³ | ✓³ |
| Haskell | ✓³ | ✓³ | ✓³ | ✓³ |
| F# | ✓³ | ✓³ | ✓³ | ✓³ |
| OCaml | ✓³ | ✓³ | ✓³ | ✓³ |
| Fortran | ✓³ | ✓³ | ✓³ | ✓³ |
| R | ✓³ | ✓³ | ✓³ | ✓³ |
| Julia | ✓³ | ✓³ | ✓³ | ✓³ |
| MATLAB | ✓³ | ✓³ | ✓³ | ✓³ |
| SAS | S | S | S | – |
| Wolfram Language | ✓³ | ✓³ | ✓³ | ✓³ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓³ | ✓³ | ✓³ | ✓⁵ |
| T-SQL | ✓³ | ✓³ | ✓³ | ✓⁵ |
| PL/pgSQL | ✓³ | ✓³ | ✓³ | ✓⁵ |
| DAX | ✓³ | ✓³ | ✓³ | ✓⁵ |
| Power Query M | ✓³ | ✓³ | ✓³ | ✓⁵ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓³ | ✓³ | ✓³ | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓³ | ✓³ | ✓³ | ✓³ |
| GDScript | ✓³ | ✓³ | ✓³ | ✓³ |
| Verilog | ✓ | ✓ | ✓ | ✓⁵ |
| SystemVerilog | ✓ | ✓ | ✓ | ✓⁵ |
| VHDL | ✓ | ✓ | ✓ | ✓⁵ |
| Verilog-AMS | ✓⁵ | ✓⁵ | ✓⁵ | ✓ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓³ | ✓³ | ✓³ | ✓³ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓³ | ✓³ | ✓³ | ✓³ |
| Perl | ✓³ | ✓³ | ✓³ | ✓³ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓³ | ✓³ | ✓³ | ✓⁵ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓³ | ✓³ | ✓³ | ✓³ |
| Alloy | ✓³ | ✓³ | ✓³ | ✓³ |
| Prolog | ✓³ | ✓³ | ✓³ | ✓³ |
| Lean | ✓³ | ✓³ | ✓³ | ✓³ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 10. 工場・工作機械・物理シミュレーションへの出力

| 入力 ↓ ／ 出力 → | Ladder diagram | Structured Text | G-code | Modelica |
| --- | --- | --- | --- | --- |
| JavaScript | ✓³ | ✓ | ✓³ | ✓³ |
| TypeScript | ✓³ | ✓ | ✓³ | ✓³ |
| Python | ✓³ | ✓ | ✓³ | ✓³ |
| Java | ✓³ | ✓ | ✓³ | ✓³ |
| C# | ✓³ | ✓ | ✓³ | ✓³ |
| PHP | ✓³ | ✓ | ✓³ | ✓³ |
| Ruby | ✓³ | ✓ | ✓³ | ✓³ |
| Go | ✓³ | ✓ | ✓³ | ✓³ |
| C | ✓³ | ✓ | ✓³ | ✓³ |
| C++ | ✓³ | ✓ | ✓³ | ✓³ |
| Rust | ✓³ | ✓ | ✓³ | ✓³ |
| Ada | ✓³ | ✓ | ✓³ | ✓³ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓³ | ✓ | ✓³ | ✓³ |
| Kotlin | ✓³ | ✓ | ✓³ | ✓³ |
| Objective-C | ✓³ | ✓ | ✓³ | ✓³ |
| Dart | ✓³ | ✓ | ✓³ | ✓³ |
| Object Pascal (Delphi) | ✓³ | ✓ | ✓³ | ✓³ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | – | S | S | S |
| PL/I | – | S | S | S |
| ABAP | ✓³ | ✓ | ✓³ | ✓³ |
| Apex | S | S | S | S |
| VBA | S | S | S | S |
| Erlang | ✓³ | ✓ | ✓³ | ✓³ |
| Elixir | ✓³ | ✓ | ✓³ | ✓³ |
| Scala | ✓³ | ✓ | ✓³ | ✓³ |
| Clojure | ✓³ | ✓ | ✓³ | ✓³ |
| Haskell | ✓³ | ✓ | ✓³ | ✓³ |
| F# | ✓³ | ✓ | ✓³ | ✓³ |
| OCaml | ✓³ | ✓ | ✓³ | ✓³ |
| Fortran | ✓³ | ✓ | ✓³ | ✓³ |
| R | ✓³ | ✓ | ✓³ | ✓³ |
| Julia | ✓³ | ✓ | ✓³ | ✓³ |
| MATLAB | ✓³ | ✓ | ✓³ | ✓³ |
| SAS | – | S | S | S |
| Wolfram Language | ✓³ | ✓ | ✓³ | ✓³ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓⁵ | ✓³ | ✓³ | ✓³ |
| T-SQL | ✓⁵ | ✓³ | ✓³ | ✓³ |
| PL/pgSQL | ✓⁵ | ✓³ | ✓³ | ✓³ |
| DAX | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| Power Query M | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓³ | ✓ | ✓³ | ✓³ |
| GDScript | ✓³ | ✓ | ✓³ | ✓³ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ |
| Ladder diagram | ✓ | ✓+ | ✓⁵ | ✓⁵ |
| Structured Text | ✓³ | ✓ | ✓³ | ✓³ |
| G-code | ✓⁵ | ✓⁵ | ✓ | ✓⁵ |
| Modelica | ✓⁵ | ✓⁵ | ✓⁵ | ✓ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓³ | ✓ | ✓³ | ✓³ |
| Perl | ✓³ | ✓ | ✓³ | ✓³ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓⁵ | ✓³ | ✓³ | ✓³ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓³ | ✓ | ✓³ | ✓³ |
| Alloy | ✓³ | ✓³ | ✓³ | ✓³ |
| Prolog | ✓³ | ✓ | ✓³ | ✓³ |
| Lean | ✓³ | ✓ | ✓³ | ✓³ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 11. 運用・自動化・ビルドへの出力

| 入力 ↓ ／ 出力 → | Bash | PowerShell | Perl | AWK | Make | CMake | HCL | Nix |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| TypeScript | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Python | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Java | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C# | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| PHP | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Ruby | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Go | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C++ | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Rust | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Ada | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Kotlin | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Objective-C | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Dart | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Object Pascal (Delphi) | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | S | – | S | S | – | S | – | S |
| PL/I | S | – | S | S | – | S | – | S |
| ABAP | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Apex | S | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S | S |
| Erlang | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Elixir | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Scala | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Clojure | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Haskell | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| F# | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| OCaml | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Fortran | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| R | ✓³ | ✓ | ✓ | ✓² | ✓³ | ✓³ | ✓³ | ✓³ |
| Julia | ✓³ | ✓ | ✓ | ✓² | ✓³ | ✓³ | ✓³ | ✓³ |
| MATLAB | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| SAS | S | S | S | S | – | S | S | S |
| Wolfram Language | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| SQL | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ |
| PL/SQL | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| T-SQL | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| PL/pgSQL | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| DAX | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ |
| Power Query M | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓³ | ✓³ | ✓⁵ | ✓³ |
| Cypher | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ |
| SPARQL | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| GDScript | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Bash | ✓ | ✓⁵ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓³ | ✓³ |
| PowerShell | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Perl | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| AWK | ✓⁵ | ✓⁵ | ✓³ | ✓ | ✓⁵ | ✓⁵ | ✓³ | ✓³ |
| Make | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓ | ✓⁵ | ✓³ | ✓³ |
| CMake | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓³ | ✓ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓ |
| Nix | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ | ✓ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Alloy | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓⁵ | ✓³ |
| Prolog | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Lean | ✓³ | ✓ | ✓ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 12. 文書・画面・データ変換への出力

| 入力 ↓ ／ 出力 → | HTML | CSS | LaTeX | XSLT | XPath | XQuery |
| --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓³ | ✓³ | ✓³ | ✓² | ✓³ | ✓³ |
| TypeScript | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Python | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Java | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C# | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| PHP | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Ruby | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Go | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| C++ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Rust | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Ada | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓³ | ✓³ | ✓³ | ✓³ | ✓² | ✓³ |
| Kotlin | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Objective-C | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Dart | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Object Pascal (Delphi) | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | – | – | – | S | S | – |
| PL/I | – | – | – | S | S | – |
| ABAP | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Apex | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S |
| Erlang | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Elixir | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Scala | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Clojure | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Haskell | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| F# | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| OCaml | ✓³ | ✓³ | ✓³ | ✓² | ✓³ | ✓³ |
| Fortran | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| R | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Julia | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| MATLAB | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| SAS | – | – | – | S | S | – |
| Wolfram Language | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| T-SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| PL/pgSQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| DAX | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| Power Query M | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| GDScript | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓³ | ✓⁵ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Perl | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓⁵ | ✓⁵ | ✓ | ✓³ | ✓³ | ✓⁵ |
| XSLT | ✓⁴ | ✓⁵ | ✓⁵ | ✓ | ✓+ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ | ✓ | ✓ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓+ | ✓ | ✓ |
| TLA+ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Alloy | ✓³ | ✓³ | ✓⁵ | ✓³ | ✓³ | ✓⁵ |
| Prolog | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| Lean | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ | ✓³ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |

## 13. 設計検証・論理・量子計算への出力

| 入力 ↓ ／ 出力 → | TLA+ | Alloy | Prolog | Lean | OpenQASM |
| --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| TypeScript | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Python | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Java | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| C# | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| PHP | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Ruby | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Go | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| C | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| C++ | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Rust | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Ada | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| x86 assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Arm assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RISC-V assembly | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Swift | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Kotlin | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Objective-C | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Dart | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Object Pascal (Delphi) | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| COBOL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| RPG | – | – | – | – | – |
| PL/I | – | – | – | – | – |
| ABAP | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Apex | S | S | S | S | S |
| VBA | S | S | S | S | S |
| Erlang | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Elixir | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Scala | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Clojure | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Haskell | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| F# | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| OCaml | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Fortran | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| R | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Julia | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| MATLAB | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| SAS | – | – | – | – | – |
| Wolfram Language | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| T-SQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PL/pgSQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| DAX | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Power Query M | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Cypher | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SPARQL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CUDA C++ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| OpenCL C | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| GLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HLSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| WGSL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Metal Shading Language | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Lua | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| GDScript | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Verilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| SystemVerilog | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| VHDL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Verilog-AMS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Ladder diagram | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Structured Text | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| G-code | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Modelica | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Bash | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| PowerShell | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Perl | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| AWK | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Make | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CMake | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HCL | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| Nix | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| HTML | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| CSS | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| LaTeX | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XSLT | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XPath | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| XQuery | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ |
| TLA+ | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Alloy | ✓⁵ | ✓ | ✓⁵ | ✓⁵ | ✓⁵ |
| Prolog | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| Lean | ✓ | ✓³ | ✓ | ✓ | ✓³ |
| OpenQASM | ✓⁵ | ✓⁵ | ✓⁵ | ✓⁵ | ✓ |
