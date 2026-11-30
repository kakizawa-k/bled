# Native execution and change review

[日本語](README.ja.md)

Two sets of experiments asked different questions about Bled. One traced time inside compiled applications and checked how an optimizer preserves observable behavior. The other measured CPU time, memory and rendering across runtime configurations. They used some of the same applications. Their inputs, compiler settings and timing boundaries determine which results can be compared.

| Question | Result within the measured workload | Evidence |
|---|---|---|
| Can the optimizer lower the cost of checked multiplication? | Rendering in MiniJinja improved from 5.370 to 5.194 ms. The estimated multiply gap to Rust fell from 0.306 to 0.061 ms. | [Optimizer experiments](optimizer-audit.md) |
| What accounts for process memory and rendering time? | Incremental commitment reduced the initial roughly 545 MiB commitment to roughly 33–68 MiB across four applications. On Linux x64, resvg rendering fell from 51.35 to 48.24 ms across the scalar and SIMD revisions. | [Arrays and runtime measurements](arrays-runtime.md) |
| Does change review detect an unauthorized business change? | Both implementations rejected all 700 seeded changes when checked against the approved specification. First-stage checks alone rejected 400 in Rust and 300 in Bled. | [Operations and update experiments](optimizer-audit.md) |

## Where the results fit in the five layers

[Import and reference execution (layers 1–2)](../layer1-inputs.md) and [standalone output (layer 3)](../layer3-matrix.md) count input formats and conversion directions. The performance records here concern selected layer 2 workloads. The [Rust order application](https://github.com/kakizawa-k/bled/pull/9) illustrates layer 4 by calling generated Python and handling its errors. Layer 5 also requires representative load, fault and recovery tests across an agreed application scope. The update prototype exercises a subset of those conditions.

## Replay the measurements

Run the following from the repository root with Python 3.12 or later. The first three programs aggregate saved observations. The fourth exercises a branch-table selection rule against a direct lookup.

```sh
python -B repro/research/replay_medians.py
python -B repro/research/render/summarize.py
python -B repro/research/replay_decisions.py
python -B repro/research/replay_switch.py
```

The recorded samples let reviewers inspect the statistics without special hardware. A fresh timing requires the same input, build settings, CPU selection and measurement boundaries. For example, resvg in the wide-multiply study renders 2,000 shapes. The cross-platform study renders 4,500 rectangles and measures the rendering phase on specified cores. Even on the same machine, their percentages cannot be combined. Working set measures resident memory; commit measures committed virtual memory.

The branch-table probe enumerated 3,279 tables. It selected a compact representation for 1,449. All 14,784 tested destinations for those tables matched direct lookup. The other 1,830 selected the fallback. This covers target selection in the standalone rule.

## Candidate compiler changes

The research versions diverge at the native emitter. The repository base for this comparison is `98d8c82`. Its [native emitter](../../bled/wasm_entry/native.py) uses template version 28 and already recognizes conditional selection. The wide-multiply experiment used version 29 with a separate optimizer plan. The portable-render patch changes version 30 to 31 and depends on an earlier vector emitter.

| Candidate | Integration boundary | Test before enabling |
|---|---|---|
| Branch table with at most two non-default runs | Try a range comparison after the existing jump table's budget check. Keep the general table as a fallback. | Compare target selection at endpoints and default indices. Exercise backward branches with a small execution budget in the integrated runtime. |
| Multiword multiply | Connect Rust expression matching and x64 code selection to the emitter only when the operands, carry and write order agree. | Check signed overflow, a near-match that must fall back, and a second-word bounds fault after the first write succeeds. |
| SIMD, memory and runtime selection | Align CPU feature checks, memory layout, instruction budget and cache identities before sharing emitted artifacts. | Match output bytes, observable errors and trap locations for each applicable target, including the scalar CPU fallback. |

For a combined performance measurement, use the same unit in four configurations: both rules off, branch ranges alone, multiplication alone, and both on. Compare against the VM and original implementation before timing. The workloads and measurements in these reports predate that integration run.

## Sample provenance

The research CSVs retain the trial and session fields used in aggregation. The source record SHA-256 digests identify the exact inputs to the projections.

| Source record | Projection | SHA-256 of source |
|---|---|---|
| `wide-data/timings.json` | [Application compute times](../../repro/research/compute-times.csv) | `202c7baf1424d7aca38d566d6e8472aca5f197ca66a176c11a3b40d7afad794b` |
| `wide-data/attribution.json` | [Render duration and multiply sample counts](../../repro/research/multiply-samples.csv) | `232f2e7137b7eeb111d336ae28e103083d2a3a94e47cbecf8cfcbe09f9616bc7` |
| `preflight.json` | [Per-operation release decisions](../../repro/research/release-decisions.csv) | `a4bb8150892a0f34caa60181a6e5b9fec254585f629debd2549756cd31d91106` |
