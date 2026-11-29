# Optional optimization at layer 2

[日本語](layer2-native.ja.md) · [Source and Bled execution matrix](layer1-inputs.md)

Layer 2 checks that an original implementation and Bled produce the same observable result for the same input. Optimization is optional. Execution time is measured separately. On Windows x64, the selected native build took at least 10% less time than the previous build in 49 of 82 profiles. Both builds matched the boundary expectations for all 164 source cases, including a changed version of each fixture.

## What the conversion studies established

| Scope | Result |
|---|---|
| Python-view round trip | All 64 forms read back to the same flow. The emitter produced BLEX binaries for 55 forms. All 55 returned the expected response in the reference VM, and `bled emit` wrote byte-identical binaries. [64-form matrix](decompile_forms.md) |
| Layers 1 and 2 | Both source variants were imported for each of 82 profiles in 13 domains, and the structural change was checked. The original engines and Bled agreed in 77 profiles across 716 comparisons. Hosted CI covered 75 profiles and a separate Windows host covered CUDA and DAX. Independent original execution remains open for RPG, PL/I, Apex, SAS and VBA. [Engines and fixture scope](layer1-inputs.md) |
| Layer 3 shipping example | The unit imported from each of Rust and C produced standalone Python and JavaScript. All four routes agreed with the original, the Bled VM and the expected fee on 142 input pairs. A discount of 100 yen on 5,100 yen gave free shipping. A discount of 101 yen gave a 600-yen fee. [Shipping specification and reproduction](../examples/shipping/README.md) |

## Where optimization fits

In the research build, a verified BLX4 unit can be compiled directly to a native executable. With optimization enabled, a pass written in Bled examines the instructions and records candidate rewrites in a separate plan containing the SHA-256 of the unit. The native emitter checks the digest, operands, branch targets and memory-access conditions against the original instructions before applying a rule. The original unit remains available for audits, comparison and supported Python or JavaScript exports. Editing the unit requires fresh verification and a new plan.

An ordinary build uses `bled wasm build-exe input.blx4 -o ordinary.exe`. An optimized build uses `bled wasm optimize input.blx4 -o plan.json`, followed by `bled wasm build-exe input.blx4 --plan plan.json -o optimized.exe`. Selection depends on the Bled instructions, regardless of source language or project name. The interpreter has a separate optional path. The callable returned by `lower(unit).prepare()` can be reused across inputs.

These optimization commands and timings belong to research revision `1662fe4`. PR #5 publishes the research report and measurement records. The optimizer implementation resides in the separate research revision.

## Hypotheses and rule selection

An earlier Rust study normalized affine 32-bit expressions and reused equivalent integer results. With the rules held fixed, outputs matched on 10,240 inputs to 160 additional functions. Across resvg, jaq and MiniJinja the rules applied at 15,563 sites in total, while measured runtime remained roughly flat. The 82-profile study therefore evaluated elapsed time separately from rewrite counts.

The first native experiment produced standalone executables for 79 profiles. Bounded support for tags, numeric attributes and text in flat XML extended this to all 82, including XPath, XQuery and XSLT. By stage 5 the native pass handled constant division and remainder, checked leaf calls, unsigned range comparisons and jumps determined by a constant. Against the native build without a plan, 50 profiles took at least 10% less time. Separate studies found that preparing the interpreter reduced time by at least 10% in 79 profiles. Grouping eight short requests into one process yielded a median speedup of 7.94× across the 82 profiles.

For each subsequent trial, all 62 distinct control executables were rebuilt byte-for-byte to match stage 5 and timed in alternating order with the candidate. All counts below use stage 5 as their control.

|Stage|Change tested|≥10% less time|Within 10%|≥10% more time|
|---:|---|---:|---:|---:|
|6|Give loop locals priority in registers|0|81|1|
|7|Fuse the counter update and loop test|1|79|2|
|8|Pass cached addresses to a checked leaf in registers|10|71|1|
|9|Compare a local and branch directly|47|34|1|
|10|Form scaled addresses in one instruction|47|34|1|
|11|Restore the previous register ranking|48|34|0|
|12|Select the new local value after pure arithmetic|13|69|0|
|13|Reuse a checked store in the stage-11 setting|49|31|2|
|14|Use a shorter constant division after proving a 32-bit range|25|56|1|

In the single-batch originals, C tested four adjacent inputs per loop iteration, Rust two and C++ one. Each accumulated the weight directly. The previous native Bled image wrote each predicate result to an output array and read it back for the checksum. Procedure entry and the backward loop branch together charged the execution budget at least 8,192 times per 4,096 inputs. Stage 13 still writes the observable output. When the next read is proven to return the same word at the same address, width and offset, the emitter forwards the word in a register. Bounds, budget, stack and call-depth limits and their failure behavior are preserved.

Changing register ranking alone at stage 6 produced zero improvements of at least 10%. Evaluating the conditional assignment on every iteration at stage 12 lost time on the common threshold task relative to stage 11. A direct comparison of the final two candidates measured 6.965 µs for stage 13 and 8.376 µs for stage 14 on the random-order checksum. With sorted input, they took 7.146 µs and 7.131 µs respectively. Stage 13 was selected.

## Comparison with the original C, C++ and Rust

The task read 4,096 integers in the range 0–15 (seed 8217). For each value of at least seven at zero-based position `i`, it added `1 + i % 127`. All implementations returned 143,749. The original compilers were MSVC 19.44 with `/O2` and rustc 1.94.1 with `-O`. Values below are median microseconds per batch in repeated execution. The three sources produced one identical BLX4 unit, so their BLEX rows are separate timings of the same executable.

|Source|Original µs|Previous BLEX µs|Selected BLEX µs|BLEX / original (before → after)|
|---|---:|---:|---:|---:|
|C|1.7449|9.2859|6.8297|5.32 → 3.91|
|C++|3.2607|9.1363|6.7235|2.80 → 2.06|
|Rust|1.9742|9.1299|6.7783|4.62 → 3.43|

## Results for all 82 profiles

Measured on 2026-11-29 on Windows 11 x64 with an Intel Core i9-14900K. Times are µs per batch, lower is faster. “4,096” is the shared threshold task. “Resident” times one domain-specific boundary vector after startup. “Launch” includes starting the processes needed for that vector and collecting the result. BLEX runs for GPU and circuit fixtures computed the specified output buffer or waveform on the CPU.

Eight unmarked original timings were collected on the same workstation. The 69 marked † are historical reference timings from the recorded engines and hosts. A dash marks the five unavailable original timings. For example, the three original assembly profiles use Unicorn and MATLAB uses GNU Octave. The [measurement data](layer2-native-evidence.json) identify the engines and samples.

|Language or notation|Workload|Original µs|Previous BLEX µs|Selected BLEX µs|
|---|---|---:|---:|---:|
|JavaScript|4,096 items|63.8|9.0549|6.9084|
|TypeScript|4,096 items|63.8|9.245|6.7844|
|Python|4,096 items|462.8|9.1259|6.7791|
|Java|4,096 items|85.4|9.093|6.763|
|C#|4,096 items|29.7†|9.218|6.7866|
|PHP|4,096 items|709.85†|9.1776|6.7222|
|Ruby|4,096 items|302.17†|9.1496|6.8287|
|Go|4,096 items|5.958†|9.1845|6.833|
|C|4,096 items|1.7449|9.2859|6.8297|
|C++|4,096 items|3.2607|9.1363|6.7235|
|Rust|4,096 items|1.9742|9.1299|6.7783|
|Ada|4,096 items|13.906†|9.0411|6.8023|
|x86 assembly|resident|649.39†|0.010108|0.0071426|
|Arm assembly|resident|655.96†|0.010183|0.007592|
|RISC-V assembly|resident|623.74†|0.0096586|0.0071754|
|Swift|4,096 items|5.06†|9.2764|6.836|
|Kotlin|4,096 items|92.879†|9.0605|6.8355|
|Objective-C|4,096 items|28.218†|9.2773|6.836|
|Dart|4,096 items|11.412†|9.1583|6.8372|
|Object Pascal (Delphi)|4,096 items|10†|9.0352|6.6549|
|COBOL|launch|5,494.1†|4,760.6|4,733|
|RPG|resident|—|0.54368|0.54938|
|PL/I|resident|—|0.54945|0.54945|
|ABAP|launch|1.1685e+05†|4,806.1|4,797.3|
|Apex|resident|—|0.011458|0.0084047|
|VBA|resident|—|0.01082|0.0082248|
|Erlang|4,096 items|74.249†|9.0328|6.7713|
|Elixir|4,096 items|78.881†|9.0332|6.6537|
|Scala|4,096 items|174.22†|8.9732|6.5922|
|Clojure|4,096 items|1,073.5†|8.9752|6.5917|
|Haskell|4,096 items|2,020.1†|9.0972|6.6997|
|F#|4,096 items|8.679†|9.1105|6.7142|
|OCaml|4,096 items|154.02†|9.2779|6.8364|
|Fortran|4,096 items|7.783†|9.2773|7.0536|
|R|4,096 items|18†|9.5844|6.8368|
|Julia|4,096 items|3.982†|9.2182|6.7771|
|MATLAB|4,096 items|17.4†|9.3457|6.8364|
|SAS|resident|—|0.041054|0.042003|
|Wolfram Language|resident|1,821.8†|0.010742|0.0083469|
|SQL|resident|5.398†|0.11899|0.11834|
|PL/SQL|resident|497.13†|0.008433|0.006415|
|T-SQL|resident|971.9†|0.0087265|0.0063397|
|PL/pgSQL|resident|184.96†|0.008204|0.0067326|
|DAX|resident|13,710†|0.012829|0.01048|
|Power Query M|launch|2.8707e+06†|4,788.7|4,976.2|
|Cypher|resident|6,663.8†|0.11956|0.11619|
|SPARQL|resident|263.87†|0.24415|0.24804|
|CUDA C++|resident|105.1†|0.048218|0.047701|
|OpenCL C|resident|145.44†|0.043943|0.043869|
|GLSL|resident|34.537†|0.019741|0.019067|
|HLSL|resident|240.89†|0.019074|0.018597|
|WGSL|resident|971.22†|0.0054167|0.0032186|
|Metal Shading Language|resident|1,184.2†|0.048176|0.047686|
|Lua|4,096 items|233†|9.3892|6.9611|
|GDScript|4,096 items|628†|9.1593|6.8417|
|Verilog|launch|7,659.9†|5,012.2|5,461.9|
|SystemVerilog|launch|7,601.7†|4,747.8|4,927.1|
|VHDL|launch|21,253†|5,070.4|6,283.6|
|Verilog-AMS|launch|9,440.6†|5,750.5|5,751.8|
|Ladder diagram|resident|2.003†|0.0050048|0.0045305|
|Structured Text|resident|2.004†|0.011269|0.0082256|
|G-code|resident|1,263.9†|0.0066727|0.005766|
|Modelica|launch|3.5018e+05†|14,096|14,461|
|Bash|launch|30,748†|30,011|30,499|
|PowerShell|4,096 items|4,254.5|9.1593|6.8359|
|Perl|4,096 items|410.83†|9.1666|6.7759|
|AWK|launch|9,743.4†|10,462|9,494.5|
|Make|launch|19,699†|18,579|18,355|
|CMake|launch|7,531.9†|6,050.4|6,052|
|HCL|resident|0.44†|0.011444|0.01522|
|Nix|launch|20,025†|5,188.1|4,771|
|HTML|resident|167.41†|0.01395|0.010552|
|CSS|resident|387.99†|0.065805|0.065804|
|LaTeX|launch|1.1985e+05†|6,892.2|7,167.8|
|XSLT|resident|65.965†|0.42065|0.40246|
|XPath|resident|19.398†|0.42345|0.41213|
|XQuery|launch|2.0235e+06†|14,357|13,815|
|TLA+|launch|7.7494e+05†|4,444.5|4,713.6|
|Alloy|resident|13,686†|0.01056|0.0090217|
|Prolog|4,096 items|851.15†|9.112|6.7756|
|Lean|4,096 items|1,016.4†|9.161|6.9061|
|OpenQASM|resident|4,309.5†|0.0069738|0.0063132|

The 49 improvements of at least 10% comprised all 34 threshold profiles and 15 resident boundary profiles. Another 31 profiles changed by less than 10%. VHDL and HCL initially took at least 10% more time. With 30 additional samples per setting, VHDL took 4,814 → 4,915 µs and HCL took 0.01216 → 0.01073 µs.

## Reading and recalculating the measurements

Each native pair used the same BLX4 and input. Resident tests used warmed samples spanning at least 12 ms each. Launch tests measured wall time directly. Planning and compilation were timed separately. Across 62 distinct units, median planning time was 3.2 ms and median executable build time was 37.2 ms for the control and 39.0 ms for the selected configuration. The ordinary optimizer entry point reproduced the hashes of all 62 selected executables. Checks covered boundary outputs and detected a mismatched plan and two deliberately incorrect cases.

For each row in the [measurement data](layer2-native-evidence.json), divide every `elapsed_ns` value in `base_blocks` or `optimized_blocks` by its block's `repeats`. Divide the median of those ten samples by 1,000 to obtain the corresponding table entry in µs. The times cover the specific imported fixture and shared execution loop. Application integration, production load, failure recovery and performance on other CPUs or operating systems remain separate research questions.
