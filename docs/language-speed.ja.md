# 元の処理系とBledの実行時間

[English](language-speed.md)

82言語・記法のうち、77件で元の処理系とBledに同じ入力を与え、同じマシンで時間を測りました。各組の出力を期待値と照合しています。

Bled側は取り込んだ例を実行命令に変換し、CPython上の `bled.ingest.observe.Plan.execute` で動かしています。対象は各行の課題とその呼び出し部分です。BLEXのネイティブ実行やアプリ全体の速度は未測定です。

## 同じ4,096回のしきい値判定

|元の言語|元の実行時間 µs|変換後のBled µs|Bled÷元|
|---|---:|---:|---:|
|C|3.41|2,641.46|775.08×|
|Rust|3.59|2,656.80|740.26×|
|JavaScript|105.02|2,562.95|24.40×|
|Python|786.04|2,687.31|3.42×|
|PowerShell|10,554.93|2,680.24|0.25×|

CとRustは最適化してビルドし、JavaScriptはNode.jsで実行しました。Pythonの元コードはアダプターを通して入力を取得します。変換後の5件は同じBledインタープリターで判定命令を実行します。Bled側の行ごとの時間差には測定のばらつきも含まれます。

この34件のうち、元の処理系の5回すべてがBledの5回すべてより短かったのは33件、Bled側が同じ条件で短かったのは1件でした。

![しきい値課題の処理時間。横軸はミリ秒の対数目盛で、点は中央値、横線は5回の最小値から最大値](language-speed-threshold.png)

## 時間の読み方

- **しきい値・34件**。同じ順序の0〜15の整数4,096個（シード8217）を読み込み、7以上かを判定し、該当位置の重みを合計します。正しい合計は143,749で、条件を8以上に変えると128,509になります。入力・関数の準備後、最初の5回を除外します。RとOctaveはベクトル演算と計算済みの重みを使用。R・Octave・Pascalは時計の分解能を考慮して複数回をまとめて測り、1回分に換算しました。Luaの組は両側ともCPU時間です。

- **常駐・27件**。準備済みの処理系で公開済みの境界入力を実行します。API呼び出し、GPUへの投入・同期・読み戻しなど、結果を取得するまでの処理を含みます。Bledは小さな入力に対する同じ出力をメモリ内で計算します。アセンブリ3件はエミュレーターでの測定です。

- **起動込み・16件**。準備済みのコマンドやシミュレーターを起動して結果が返るまでを測ります。起動時に処理系が行う解析も含みます。Bledも同じ入力のまとまりごとにPythonを起動し、保存した命令を実行します。この区分から分かるのはコマンドの応答時間です。

表の前半は1組の入力を処理する時間で、単位はµs（マイクロ秒）、5回の中央値です。「Bled÷元」が2ならBledが2倍の時間を要しました。後半の2列は元の境界入力を使い、ソースから結果までをms（ミリ秒）で測った中央値です。元側は通常の呼び出し経路に応じて起動・コンパイル・接続を含みます。Bled側は起動済みPython内で取り込みから実行までを測ります。どちらも環境のインストール時間は除きます。前半と後半では入力件数が異なる場合があります。後半はウォームアップ後、元とBledの測定順を交互に替えました。各5回のナノ秒値と環境情報はJSONにあります。小さな入力、キャッシュ、時計の分解能、共有ランナーの負荷が数値に影響します。

[全サンプル](../repro/language-speed-results.json)・[各例と出力の一致検証](layer1-inputs.ja.md)・[計測したCI](https://github.com/kakizawa-k/bled/actions/runs/46161692240)

## 測定結果

|言語・記法|課題|方式 × 入力数|元 µs|Bled µs|Bled÷元|ソースから結果・元 ms|ソースから結果・Bled ms|元の処理系・制限|
|---|---|---|---:|---:|---:|---:|---:|---|
|JavaScript (ECMAScript)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|105|2,563|24.4|34.89|0.08744|Node.js v22.18.0 · original|
|TypeScript|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|114.7|2,610|22.8|117.2|0.08218|Node.js v22.18.0 · original|
|Python (CPython 3.12 / Bled flow)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|786|2,687|3.42|18.44|0.2242|Python 3.12.16 · original|
|Java|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|107.8|2,625|24.4|468.5|0.08333|openjdk 17.0.21.1 2026-11-17 · original|
|C#|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|29.7|2,643|89|186.1|0.0808|Mono C# compiler version 6.8.0.105 / Mono JIT compiler version 6.8.0.105 (Debian 6.8.0.105+dfsg-3.6ubuntu2 Sun Mar 31 02:55:28 UTC 2024) · original|
|PHP|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|709.9|2,628|3.7|67.3|0.07515|PHP 8.3.6 (cli) (built: Nov 18 2026 23:42:07) (NTS) · original|
|Ruby|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|302.2|2,685|8.88|66.71|0.07362|ruby 3.2.3 (2024-01-18 revision 52bb2ac0a6) [x86_64-linux-gnu] · original|
|Go|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|5.958|2,747|461|217.4|0.07774|go version go1.26.11 linux/amd64 · original|
|C (ISO C99)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|3.408|2,641|775|37.43|0.06907|gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · original|
|C++ (ISO C++17)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|3.407|2,634|773|70.09|0.08237|g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · original|
|Rust (Rust 2021)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|3.589|2,657|740|123.1|0.0776|rustc 1.100.0 (0ef1bc386 2026-11-09) · original|
|Ada (Ada 2012)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|13.91|2,468|177|121.1|0.1318|GNATMAKE 13.3.0 · extended|
|x86 assembly (x86-32 / Intel)|[組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ](layer1-inputs.ja.md#add32)|常駐 × 6|649.4|5.302|0.00816|21.28|0.07191|Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 · original|
|Arm assembly (AArch64 / A64)|[組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ](layer1-inputs.ja.md#add32)|常駐 × 6|656|4.93|0.00752|22.54|0.08693|Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 · original|
|RISC-V assembly (RV32I)|[組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ](layer1-inputs.ja.md#add32)|常駐 × 6|623.7|4.948|0.00793|21.8|0.07934|Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 · original|
|Swift|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|5.06|2,699|533|118|0.09281|Swift version 6.4.3 (swift-6.4.3-RELEASE) · original|
|Kotlin|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|92.88|2,602|28|3,832|0.1106|info: kotlinc-jvm 2.4.21 (JRE 17.0.21.1+2) · extended|
|Objective-C|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|28.22|2,556|90.6|37.27|0.1057|gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · extended|
|Dart|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|11.41|2,629|230|218.5|0.08884|Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" · original|
|Object Pascal (Delphi) (Delphi / Object Pascal)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|10|2,555|255|37.17|0.1472|Free Pascal 3.2.2 · extended|
|COBOL (COBOL free-format / DATA DIVISION)|[符号なし金額の四捨五入結果または桁あふれ](layer1-inputs.ja.md#rounded)|起動込み × 8|5,494|66,907|12.2|123.8|0.1298|cobc (GnuCOBOL) 3.1.2.0 · original|
|RPG (ILE RPG free form)|[宣言された総桁数・小数桁数で正負の値を丸めず表現できるか](layer1-inputs.ja.md#decimal-fit)|—|—|—|—|—|—|IBM iのILE RPG環境と固定小数点の観測経路がない|
|PL/I (Enterprise PL/I)|[宣言された総桁数・小数桁数で正負の値を丸めず表現できるか](layer1-inputs.ja.md#decimal-fit)|—|—|—|—|—|—|Enterprise PL/I環境と固定小数点の観測経路がない|
|ABAP|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|起動込み × 6|116,848|66,692|0.571|485|0.06668|abaplint transpiler/runtime 2.14.41 · extended|
|Apex (Salesforce Apex)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|—|—|—|—|—|—|接続できるSalesforce組織がない|
|VBA (Excel VBA)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|—|—|—|—|—|—|Excelの設定によりマクロを実行できない|
|Erlang (Erlang/OTP)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|74.25|2,646|35.6|386.1|0.09566|Erlang/OTP 25 · original|
|Elixir|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|78.88|2,494|31.6|367.7|0.08477|Elixir 1.14.0 (compiled with Erlang/OTP 24) · extended|
|Scala (Scala 2)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|174.2|2,700|15.5|2,380|0.08273|Scala code runner version 2.11.12 -- Copyright 2002-2017, LAMP/EPFL · extended|
|Clojure|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|1,073|2,643|2.46|770.2|0.06975|Clojure 1.11.1 · original|
|Haskell (Haskell 2010)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|2,020|2,470|1.22|167.4|0.07276|runghc 9.14.1 · extended|
|F#|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|8.679|2,996|345|1,520|0.07005|.NET SDK 11.0.100 · extended|
|OCaml|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|154|2,633|17.1|34.7|0.06278|The OCaml toplevel, version 4.14.1 · original|
|Fortran (Fortran 90 free form)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|7.783|2,715|349|71.15|0.1005|GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · original|
|R|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|18|2,629|146|167.8|0.06419|GNU R Rscript (R) version 4.3.3 (2024-02-29) · original|
|Julia|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|3.982|2,615|657|218.2|0.06254|julia version 1.13.4 · original|
|MATLAB|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|17.4|2,486|143|67|0.07602|GNU Octave, version 8.4.0 · extended|
|SAS (Base SAS DATA step)|[DATAステップの条件に該当する行](layer1-inputs.ja.md#filter-rows)|—|—|—|—|—|—|SASバッチの実行環境がない|
|Wolfram Language|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|常駐 × 6|1,822|3.769|0.00207|2,573|0.07602|Mathics3 9.0.0 · extended|
|SQL (SQL SELECT)|[抽出した行IDを重複も含めて整列](layer1-inputs.ja.md#select)|常駐 × 2|5.398|3.537|0.655|0.3165|0.08934|SQLite 3.45.1 · original|
|PL/SQL (Oracle PL/SQL block body)|[手続き型クエリが返した整数または代入した値](layer1-inputs.ja.md#subtract)|常駐 × 5|497.1|3.277|0.00659|118.8|0.1604|Oracle AI Database 26ai Free Release 23.26.4.0.0 · database|
|T-SQL (Transact-SQL batch statement)|[手続き型クエリが返した整数または代入した値](layer1-inputs.ja.md#subtract)|常駐 × 5|971.9|6.9|0.0071|2,813|0.2221|Microsoft SQL Server 2025 (RTM-CU3) (KB5077896) - 17.0.4025.3 (X64) · windows|
|PL/pgSQL (PostgreSQL PL/pgSQL function body)|[手続き型クエリが返した整数または代入した値](layer1-inputs.ja.md#subtract)|常駐 × 5|185|5.646|0.0305|67.96|0.119|PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) · original|
|DAX (Power BI DAX measure)|[境界額で条件分岐した後の料金](layer1-inputs.ja.md#fee)|常駐 × 5|13,710|1.3|9.48e-05|4,407|0.1107|Excel Data Model DAX 16.0.20625 · workstation|
|Power Query M|[境界額で条件分岐した後の料金](layer1-inputs.ja.md#fee)|起動込み × 5|2,870,727|85,714|0.0299|2,740|0.1115|Microsoft PQTest 2.160.2+54db5752901118d15baa25d39ece72018bd397ff · windows|
|Cypher (openCypher)|[一致したOrderノードのIDを整列](layer1-inputs.ja.md#graph-nodes)|常駐 × 2|6,664|3.531|0.00053|21.2|0.1393|Neo4j/5.26.34 · database|
|SPARQL (SPARQL 1.1)|[条件に合うRDF主語を解の重複も含めて整列](layer1-inputs.ja.md#bindings)|常駐 × 2|263.9|3.872|0.0147|6.144|0.09002|rdflib 7.1.4 · original|
|CUDA C++|[CUDAの1ブロックを起動した後のバッファ全体](layer1-inputs.ja.md#block-store)|常駐 × 2|105.1|1.3|0.0124|18.45|0.0593|NVIDIA NVRTC 12.9 / NVIDIA GeForce RTX 4090 / CUDA driver API 13030 / CuPy 13.6.0 · workstation|
|OpenCL C (OpenCL C 1.2)|[CPUでOpenCLを1次元実行し、範囲外の要素も含めて確認したバッファ](layer1-inputs.ja.md#store)|常駐 × 2|145.4|2.062|0.0142|30.25|0.2077|Portable Computing Language 5.0+debian (CPU) · original|
|GLSL (GLSL 450)|[投入した頂点ごとのgl_Positionを4成分で取得](layer1-inputs.ja.md#position)|常駐 × 2|34.54|2.136|0.0618|21.09|0.07451|moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 · extended|
|HLSL (HLSL pixel shader)|[コンパイルしたHLSLが実際に描画した浮動小数点RGBA画素](layer1-inputs.ja.md#pixel)|常駐 × 2|240.9|1.899|0.00788|72.91|0.09177|moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 / Glslang Version: 11:15.1.0 · extended|
|WGSL (WebGPU WGSL)|[元のWGSLを起動し、観測用のカウンターを加えた版で呼び出し数を測定](layer1-inputs.ja.md#invocations)|常駐 × 3|971.2|1.881|0.00194|14.1|0.05563|wgpu 0.24.0 / llvmpipe (LLVM 20.1.2, 256 bits) · extended|
|Metal Shading Language (Metal kernel parameter)|[Metalのカーネル実行後の共有バッファ全体](layer1-inputs.ja.md#grid-store)|常駐 × 2|1,184|1.209|0.00102|453.5|0.08254|Metal / Apple Paravirtual device / 26.7.2 · apple|
|Lua (Lua 5.4)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|233|2,681|11.5|5.67|0.08798|Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio · original|
|GDScript (Godot 4 GDScript)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|628|2,495|3.97|1,177|0.07974|Godot 4.4.1.stable.official.49a5bc7b6 · extended|
|Verilog (IEEE 1364)|[クロック・信号の各変化が落ち着いた時点の出力q](layer1-inputs.ja.md#edge)|起動込み × 1|7,660|69,813|9.11|19.98|0.1717|Icarus/vvp Icarus Verilog version 12.0 (stable) () · original|
|SystemVerilog (IEEE 1800)|[クロック・信号の各変化が落ち着いた時点の出力q](layer1-inputs.ja.md#edge)|起動込み × 1|7,602|69,956|9.2|20.19|0.1538|Icarus/vvp Icarus Verilog version 12.0 (stable) () · original|
|VHDL (VHDL RTL)|[クロック・信号の各変化が落ち着いた時点の出力q](layer1-inputs.ja.md#edge)|起動込み × 1|21,253|70,013|3.29|44.4|0.3313|GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] · original|
|Verilog-AMS (Verilog-AMS analog block)|[端子に直流電圧を印加したときの素子電流](layer1-inputs.ja.md#current)|起動込み × 3|9,441|66,570|7.05|44.59|0.07977|OpenVAF-reloaded unknown / ngspice-45.2 : Circuit level simulation program · industrial|
|Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD)|[接点の入力を順に切り替えたときのコイル出力](layer1-inputs.ja.md#rung)|常駐 × 1|2.003|0.829|0.414|554.3|0.05772|Beremiz 1.5.1 + MatIEC dd35fae5004b · industrial|
|Structured Text (IEC 61131-3 ST)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|常駐 × 6|2.004|3.083|1.54|337.6|0.05371|matiec version 0.1 / dd35fae5004b5c678a8e31d0afe96fd504f7166b · industrial|
|G-code (RS274 / G1)|[絶対座標・相対座標での移動後のX・Y・送り速度](layer1-inputs.ja.md#move)|常駐 × 2|1,264|1.769|0.0014|1.648|0.07211|pygcode 0.2.1 · original|
|Modelica (Modelica equation section)|[指定した初期状態における時間微分](layer1-inputs.ja.md#derivative)|起動込み × 3|350,181|199,679|0.57|2,310|0.05823|OpenModelica 1.25.3 · industrial|
|Bash (GNU Bash)|[各整数で標準出力に出る行](layer1-inputs.ja.md#echo-if)|起動込み × 6|30,748|418,914|13.6|29.49|0.07651|GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) · original|
|PowerShell|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|10,555|2,680|0.254|221.3|0.162|PowerShell 7.6.10 · original|
|Perl (Perl 5)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|410.8|2,665|6.49|7.216|0.09963|Perl v5.38.2 · original|
|AWK (POSIX awk)|[条件を満たす行から取り出したフィールド](layer1-inputs.ja.md#awk)|起動込み × 2|9,743|138,232|14.2|9.436|0.09557|GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) · original|
|Make (GNU Make)|[GNU makeが時刻から再ビルドを要すると判断するか](layer1-inputs.ja.md#outdated)|起動込み × 4|19,699|383,493|19.5|20.39|0.07039|GNU Make 4.3 · original|
|CMake (CMake language)|[CMakeの変数名で取得した文字列または未定義](layer1-inputs.ja.md#variable)|起動込み × 3|7,532|70,090|9.31|9.422|0.05625|cmake version 3.31.6 · extended|
|HCL (HCL2 native syntax)|[属性名から取得した数値と未定義名](layer1-inputs.ja.md#attribute)|常駐 × 3|0.44|1.386|3.15|9.14|0.04204|dep github.com/hashicorp/hcl/v2 v2.23.0 · extended|
|Nix (Nix expression)|[属性名から取得した数値と未定義名](layer1-inputs.ja.md#attribute)|起動込み × 3|20,025|70,459|3.52|21.69|0.0472|nix-instantiate (Nix) 2.18.1 · extended|
|HTML (HTML5 table cell fragment)|[行・セル番号でDOMを引き、結合列数と文字列またはnullを取得](layer1-inputs.ja.md#cell)|常駐 × 3|167.4|3.91|0.0234|420.9|0.09398|jsdom 26.1.0 · original|
|CSS|[クラス一致とインライン指定を含む左余白の計算値（CSSピクセル）](layer1-inputs.ja.md#margin)|常駐 × 3|388|2.348|0.00605|472.2|0.0599|jsdom 26.1.0 · original|
|LaTeX (LaTeX2e)|[指定分を加減した後の節カウンターの値](layer1-inputs.ja.md#counter)|起動込み × 4|119,852|68,950|0.575|170.1|0.05158|pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) · original|
|XSLT (XSLT 1.0)|[ルートテンプレートが出力する文字列](layer1-inputs.ja.md#first-text)|常駐 × 3|65.97|29.75|0.451|0.4261|0.1739|libxslt 1.1.43 · original|
|XPath (XPath 1.0)|[選択した要素の文字列値を文書順で取得](layer1-inputs.ja.md#nodes)|常駐 × 3|19.4|29.27|1.51|0.1249|0.1292|libxml2 2.13.8 · original|
|XQuery (XQuery 3.1)|[選択した要素の文字列値を文書順で取得](layer1-inputs.ja.md#nodes)|起動込み × 3|2,023,486|212,348|0.105|2,030|0.1825|BaseX 10.5-1 · extended|
|TLA+ (TLA+ operator definition)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|起動込み × 6|774,945|70,932|0.0915|776.2|0.07082|tla2tools-1.7.4.jar sha256 936a262061c91469 · extended|
|Alloy (Alloy 6)|[符号付き5ビット整数を与えたときに述語が成立するか](layer1-inputs.ja.md#bounded-predicate)|常駐 × 5|13,686|2.908|0.000212|829.2|0.08278|alloy-6.2.0.jar sha256 6037cbeee0e8423c · extended|
|Prolog (ISO Prolog)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|851.2|2,548|2.99|36.6|0.07945|SWI-Prolog version 9.0.4 for x86_64-linux · original|
|Lean (Lean 4)|[各整数に対する真偽値](layer1-inputs.ja.md#predicate)|しきい値 × 4,096|1,016|2,480|2.44|174.5|0.1076|Lean (version 4.19.0, x86_64-unknown-linux-gnu, commit 6caaee842e94, Release) · extended|
|OpenQASM (OpenQASM 3.0)|[元のq[0]測定結果と、指定番号の量子ビットを追加で測定した結果](layer1-inputs.ja.md#quantum)|常駐 × 3|4,309|2.017|0.000468|4.694|0.08784|amazon-braket-default-simulator 1.32.0 · extended|

## 計測環境

|グループ|OS|CPU・アーキテクチャ|CPython|
|---|---|---|---|
|original|Linux-7.0.0-1020-azure-x86_64-with-glibc2.39|INTEL(R) XEON(R) PLATINUM 8573C / x86_64|3.12.16|
|extended|Linux-7.0.0-1020-azure-x86_64-with-glibc2.39|INTEL(R) XEON(R) PLATINUM 8573C / x86_64|3.12.16|
|database|Linux-7.0.0-1020-azure-x86_64-with-glibc2.39|INTEL(R) XEON(R) PLATINUM 8573C / x86_64|3.12.16|
|windows|Windows-2025Server-10.0.26100-SP0|AMD64 Family 25 Model 1 Stepping 1, AuthenticAMD / AMD64|3.12.10|
|apple|macOS-26.7.2-arm64-arm-64bit|arm / arm64|3.12.10|
|industrial|Linux-7.0.0-1018-aws-x86_64-with-glibc2.39|Intel(R) Xeon(R) 6975P-C / x86_64|3.12.16|
|workstation|Windows-11-10.0.26300-SP0|Intel64 Family 6 Model 183 Stepping 1, GenuineIntel / AMD64|3.12.13|

## 再現手順

Python 3.12とCI定義に記録した各処理系を使います。他のグループでは `original` と検証記録のファイル名を置き換えます。CUDAとDAXには記載の処理系があるWindowsマシンで `--vendor-host --proof repro/layer2-vendor-host.json` を指定します。

```sh
python -X utf8 -B repro/layer2.py --suite original --out layer2-ci.json
python -X utf8 -B repro/language_speed.py --suite original --proof layer2-ci.json --out speed-original.json
python -X utf8 -B repro/language_speed.py --prepared --suite original --proof layer2-ci.json --out prepared-original.json
```

CIの6組の成果物と手元の2つのJSONを同じディレクトリ配下に置き、`python repro/language_speed_report.py --artifacts DIRECTORY` を実行すると表を再生成できます。`python repro/language_speed_report.py --check` は公開した生データから両方の表を照合します。図の再生成にはMatplotlibと `python repro/language_speed_plot.py` を使います。公開入力を使った開発側の測定で、第三者による追試は未実施です。
