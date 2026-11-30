# Mutable arrays, CLI memory and SVG rendering

[日本語](arrays-runtime.ja.md)

On one Core i9-14900K, a repeating array of 1,048,576 32-bit integers occupied 9,268 bytes in the experimental Bled representation. Editing four entries increased it to 9,354 bytes. Restoring them reproduced the original bytes. In a separate renderer experiment the Windows and Linux x64 Bled runs produced the same 252,114-byte PNG as Rust. The final Windows performance-core render took Rust 21.24 ms and Bled 52.11 ms.

These are developer measurements of research builds. The array backend and the backend importing Rust applications through WASI were separate implementations. A new checkout can recalculate the rendering medians below from recorded trials. Independent reruns of these builds on fresh inputs remain open.

## What the array tests exercised

The array occupied 4 MiB as raw integers. The 9,268 bytes describe its encoded payload. Peak process memory includes the runtime, buffers and working data as well. The encoder found a repeating pattern and could represent exceptions for edited positions.

| Workload | Checked output | Prior → revised Bled, CPU ms per workload | Pinned revised Bled / hand-written 8-bit SIMD Rust, ms |
|---|---|---:|---:|
| Nearest neighbour, 1,437 training rows × 360 queries | 517,320 distances, 3,600 class minima and 360 predictions per edit condition | 0.7528 → 0.2441 | 0.2518 / 0.2213 |
| Integer neural network, 360 inputs | 53,640 intermediate values and predictions per edit condition | 0.0629 → 0.0324 | 0.0315 / 0.0315 |

With and without edits, NumPy and both hand-written Rust SIMD variants agreed with the Bled results. An edit at query 180 and restoration at query 270 changed 10 nearest-neighbour predictions and 80 neural-network predictions versus the unedited runs. The distance kernel reused each unpacked 5-bit training row across up to 192 queries. Under this reuse condition its revised/prior **Bled** speedup was 3.08×. The pinned comparison used nine batches of 2,048 nearest-neighbour or 16,384 network runs after warm-up. Measurements were single-threaded on Windows 11 with Rust 1.94.1. A four-accumulator trial clocked 0.2213 ms versus 0.2289 ms for the retained Bled kernel in a separate seven-round test. Its results are excluded from the revised column. Source records include `advance-results.json`, `advance-confirm.json` and `advance-norms.json`.

## Four command-line applications

Native Windows Rust was compiled for the measurement CPU. Bled used the WASI build of the same application as input and generated a Windows x64 executable. Each pair below is **Rust / Bled**. Large, small and invalid inputs gave matching stdout, stderr and exit status across all 12 cases. The sum, report lines and decoded data also matched independent expectations. The renderer check compared PNG bytes and image dimensions to the reference. All 256 measured launches matched the saved output checks.

| Application and large input | Whole-process CPU, ms | Peak commit, MiB | Peak resident, MiB |
|---|---:|---:|---:|
| jaq 2.2.0, sum paid amounts from 24,000 records (520,080,184) | 35.16 / 69.34 | 33.00 / 545.08 | 16.41 / 13.27 |
| MiniJinja 2.12.0, generate 19,200 detail lines | 5.86 / 16.60 | 1.75 / 545.12 | 6.50 / 7.60 |
| resvg 0.45.1, render 4,500 coloured rectangles | 31.74 / 72.27 | 14.85 / 545.10 | 18.85 / 18.17 |
| base64 0.22.1 CLI example, decode 4 MiB | 17.58 / 25.88 | 0.76 / 545.07 | 5.20 / 5.45 |

Each implementation ran 32 times per app on one logical CPU in shuffled order after warm-up. CPU is mean user plus kernel time including startup, I/O and exit. Memory is the median of per-process peaks. Commit measures the memory backing charged to the process. Resident memory counts pages in RAM, including shared pages. Logical I/O counters showed 74 writes for Bled and two for Rust on MiniJinja with the same output. Physical SSD traffic and per-app energy remain unknown. GPU process sampling detected the Direct3D control and recorded no registrations for these four applications. System-wide sensor readings included background work. Source records include `timing.json`, `correctness.json` and `sensors.json`.

### What reduced the memory charge

| Windows experiment | Change and observed result |
|---|---|
| Incremental commit, 48 launches per app and implementation | Reserve a 512 MiB guest address range and commit pages as memory grows. The four Bled peak charges fell to 68.15, 35.95, 46.00 and 33.14 MiB respectively. MiniJinja's resident peak rose from 7.60 to 11.15 MiB. |
| Image-backed initial data, 60 launches per app and implementation | With identical units, MiniJinja peak commit fell from 35.96 to 23.69 MiB and resident peak from 11.15 to 7.64 MiB. A separate instrumented build observed 924 extra resident pages at the original copy. The revision mapped initial data at the guest address. |
| Stack sizing and on-demand call frames, 96 launches per app and implementation | With release builds, fat LTO and one codegen unit, peak Bled commit fell from 52.82 to 40.29 MiB for jaq, 23.00 to 8.08 for MiniJinja, 34.36 to 18.29 for SIMD resvg and 17.21 to 4.90 for base64. All four still used more CPU time than native Rust. |

The rows describe separate paired experiments. Growth, bounds, stack/depth limits, budget exhaustion and forced OS allocation failures were exercised in the memory work. The earlier array optimization required a provable calling graph. Each real CLI contained a possible cycle and the array recognizer qualified zero functions in all four, versus 56 for the nearest-neighbour control. Source records include `incremental/comparison.json`, `image-backed/lto-comparison.json`, `runtime-light/measurements.json` and `runtime-light/route-audit.json`.

## Rendering the same SVG

The 1,024 × 1,024 rectangle workload generated a PNG with SHA-256 `ec30d63c0ea0bd97cda0d38929d7c65d7d84e4f92a347b345ca2d30f798742db`. On Windows, the final pair of Bled builds and Rust also matched on a total of 16 images including curves, gradients, clipping and narrow rectangles. An invalid SVG had matching output and exit status 1.

| Windows x64, median rendering-phase elapsed time | Native Rust | Bled before | Bled after | Phase trials per implementation |
|---|---:|---:|---:|---:|
| Performance core | 21.24 ms | 52.55 ms | 52.11 ms | 90 |
| Efficiency core | 33.67 ms | 101.17 ms | 98.08 ms | 72 |

Both Bled builds used the same SIMD unit. The revision changed branch-table, comparison and value-selection code generation. Rust used fat LTO, one codegen unit and native CPU targeting. Each trial started a new process. All six launch orders were balanced. The median render reductions were about 0.8% and 3.0%. Block-bootstrap 95% intervals for reductions in **mean** draw time were about 0.0–3.4% and −1.9–7.0%. Whole-process CPU measured separately at 120/96 launches per implementation gave Rust / before / after of 33.07 / 75.00 / 74.61 ms and 56.97 / 130.05 / 127.93 ms respectively. Both CPU change intervals included zero.

On Linux x64 under WSL2, 48 guests per variant started in fresh copy-on-write children with native code already generated. CPU starts at guest entry. Python startup, verification and code generation are outside the interval. Linux-native Rust timing was not collected.

| Linux x64 Bled | Median rendering elapsed, ms | Median guest CPU, ms |
|---|---:|---:|
| Earlier scalar unit and backend | 51.35 | 77.94 |
| Same scalar unit, revised backend | 50.73 | 76.30 |
| SIMD unit, revised backend | 48.24 | 70.24 |

The final Windows rendering profile placed 46.0% of samples in `fill_path_impl`, compared with 43.7% before and 42.8% for Rust. Totals were 7,321, 4,496 and 4,584 samples respectively. Rust attribution used the build with resolved symbols. Sample shares describe time distribution within each build. The retained branch changes on jaq, MiniJinja and base64 yielded mean whole-process CPU of 74.71 → 74.22, 17.58 → 17.09 and 31.90 → 31.09 ms in separate 96-launch tests. Native Rust took 41.50, 9.11 and 28.16 ms. Source records include `svg-checks.json`, `summary.json`, `symbol-rust-profile.json`, `profile-base-profile.json`, `portable-branch-profile.json` and `other-apps-results.json`.

### SIMD, portability and unsuccessful trials

- The SIMD-enabled resvg input contained 141 distinct fixed-width instructions. In the Windows SIMD experiment, 894 cases matched Node WebAssembly, the Bled VM and both native variants. Eleven memory-edge tests, four invalid inputs and 49 loop/budget comparisons were also exercised. A separate Windows run with 144 launches per variant gave Rust 27.45 ms, scalar Bled 63.59 ms and SIMD Bled 58.70 ms mean whole-process CPU. Vector function signatures and Relaxed SIMD were outside the study.
- Windows and Linux x64 native runners each matched 2,048 WebAssembly reference cases and the pre-change runner on 120 budget conditions. Five generated integer functions passed 1,069 comparisons on **each** of Windows x64, WSL2 Linux x64, QEMU Linux Arm64 and Node wasm32. Emulated Conroe selected the interpreter and Nehalem could use native execution. Full resvg speed on physical Arm64, macOS and GPUs remains unmeasured.
- An external-compiler prototype matched state for eight regions × 96 inputs on four environments. Windows rendering slowed from 58.48 to 82.14 ms in its trial. The whole-function prototype also regressed from 45.46 to 49.98 ms. A separate Rust fill helper produced identical PNGs and ran 186,393 times in an instrumented build. Mean whole-process CPU over 192 ordinary runs per variant was 60.87 ms without the helper and 63.23 ms with it. These prototypes were left out of the measured final build.

## Recalculate the rendering medians

From the repository root, run the Python standard-library script below. It reports the three Linux medians and both sets of Windows medians above from 630 elapsed-time observations. This recalculates historical measurements. Rebuilding the binaries, rendering again and checking output equality require the original inputs, sources, toolchains and host environment.

```sh
python -B repro/research/render/summarize.py
```

The CSV retains `draw_ms` for each rendering-phase trial in source order. It uses the Windows `engine` field or the Linux `mode` field, plus a series label identifying the source. Source JSON SHA-256 values identify the records used for extraction. [Trial data](../../repro/research/render/trials.csv) · [Calculation](../../repro/research/render/summarize.py)

| Source JSON | SHA-256 |
|---|---|
| `portable-branch-benchmark-20-cpu0.json` | `c5f3bcb7f263ab52813f37e7a7a98531a2f82b1b46d0748356d264226c97b7ed` |
| `portable-branch-benchmark-16-cpu31.json` | `d09be24a565d523c1c7d4b3baf8b36571c16ff4eb71ff38ca83f823a2c99972b` |
| `linux-render.json` | `1519c5c0d5f4fd86f7f30e9ae7a7c17c78fd9f38cf675360fdbb7fc862f187bd` |
