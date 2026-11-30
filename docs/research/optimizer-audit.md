# Optional native optimization and business-operation audits

[日本語版](optimizer-audit.ja.md)

The initial Bled shipping implementation matched Rust on one million orders. Its compute time was about 19 times as long. Later experiments on four applications showed where Bled could cut that cost and where optimizations made little difference. The final MiniJinja experiment reduced complete rendering time by 3.3% on one Windows x64 machine. In a separate audit experiment, both Rust and Bled rejected all 700 erroneous release candidates when checked against an independently specified approval policy.

## What the comparison measures

A Bled unit is a program in Bled's intermediate representation. The native experiments took Rust through WebAssembly to a checked BLX4 unit. The design keeps that unit available for inspection and language export. A user can run the ordinary backend or attach an optimization plan to that unit before native code generation. Rules work from instruction semantics, with a fallback when their preconditions cannot be established. Changes made directly to Bled after migration need their own behavior checks.

For a low-level rule, the observable behavior includes results, memory writes already completed when execution stops, the faulting instruction, execution budget, stack and call-depth checks. The studies below report the checks actually exercised by each experiment. Higher-level changes to a query algorithm can have different resource consumption. In study 22, exact exhaustion points for memory and per-instruction budgets were outside the measured guarantee.

## Index of 31 experiments

Each row reports developer measurements of a particular research version. Several rows reuse applications, fixtures or earlier work. A selection decision applies to that experiment's calibration inputs. Runtime evidence for a workload depends on the actual input and timed interval.

### Shipping and arithmetic

| No. | Experiment | Observation and decision |
|---:|---|---|
| 01 | Million-order shipping | The Rust and Bled fee for each order matched. The same 449,180 orders incurred a fee, totaling ¥269,508,000. Median compute time was 0.274 ms for Rust and 5.176 ms for the initial Bled implementation. Build and startup were timed separately. |
| 02 | Conditional fee selection | Changing the generated comparison and selection reduced Bled compute time from 4.933 to 2.639 ms in this run. The optimized Rust control took 0.298 ms. |
| 03 | Four-order batches | 141 scalar-versus-vector cases agreed on full memory, status and execution budget, including unaligned accesses and limited budgets. |
| 04 | Native arithmetic | All 15 operations were checked against one million expected outputs each. The main floating-point timing used finite single-precision inputs. |
| 05 | Optional optimization plan | Both paths used the same input unit. Regular array addition took 0.964 ms without the plan and 0.267 ms with it. Indirect gather stayed on the ordinary path. |

### Rust applications

| No. | Experiment | Observation and decision |
|---:|---|---|
| 06 | Library entry points | A seeded draw selected resvg, jaq and MiniJinja from five reproducible CLIs. Each library matched Rust on three inputs. At this stage the complete CLIs stopped at a WASI random-number import. |
| 07 | Complete CLI entry points | The three linked CLIs ran against native Rust with identical exit codes and output streams on the tested cases. MiniJinja used matching feature selections on both sides. The loop optimizer selected zero loops in these binaries. |
| 08 | CLI hotspots | Two sessions measured startup-to-exit latency, including small, large and failing inputs. Separate counters identified frequent drawing operations in resvg. PNG bytes were compared in full. |
| 09 | Equivalent integer expressions | After freezing the rule, 160 additional Rust functions agreed across four execution paths on 10,240 inputs. The rule normalizes 32-bit wrapping affine expressions. Three CLIs had 15,563 static rule sites with little change in runtime. |
| 10 | Dynamic execution counts | The three large inputs reached 1,613 of those sites. In 99.8% of executions of an affine expression its coefficient was one. Instrumented binaries were used for counts and separate binaries for timings. |
| 11 | Computation inside four CLIs | Timing only the internal work gave reductions from the previous Bled of 9.2% for jaq, 6.2% for resvg, 6.1% for MiniJinja and 21.6% for base64 in this session. Optimized Rust remained faster on all four inputs. |
| 12 | Heap allocation | A diagnostic arena replaced 2,266,733 allocation/free pairs in the jaq filter. It saved a median 11.00 ms in Rust and 20.19 ms in Bled. Reallocations kept their normal allocator. |

### Optimizer rules and selection

| No. | Experiment | Observation and decision |
|---:|---|---|
| 13 | rustc/LLVM backend | Generated Rust for eligible BLX4 regions. Sixteen of 18 microbenchmarks fell within 10% of native Rust, while none of the four complete applications met that threshold. All 19 application cases matched on output. |
| 14 | Frequently called functions | Inlining and layout together slowed an exploratory jaq run from about 99 to 111 ms. Calibration retained the baseline for jaq, MiniJinja and resvg and selected the range-check variant for base64. |
| 15 | Optimizer written in Rust | Instruction analysis and candidate selection ran in Rust, with Python retaining input and backend integration. The predeclared two-input calibration selected the ported baseline for all four applications over the extra rules. |
| 16 | Algebraic loop replacement | The recognizer accepted 24 additional integer recurrences and matched 576 results. A deliberately altered return value caused 372 discrepancies. Early exits, per-iteration writes and nonlinear squaring stayed on the original path. |
| 17 | Liveness and calling conventions | Calibration selected consecutive transfers in jaq. None of the three register and transfer variants qualified on both calibration inputs for the other applications. |
| 18 | Native loads, stores and branches | The optimizer mapped checks back to the original Bled instructions. jaq and MiniJinja qualified on separate calibration inputs. The measured jaq input went from 95.60 to 90.79 ms. |
| 19 | Cost of checks and calls | Sampling separated memory checks, branches and calls in jaq. The next code-generation variant qualified on both calibration inputs only for jaq. |
| 20 | Range checks and first fault | jaq executed 19,594,258 fewer range checks. Its 95% timing interval included zero improvement. In 2,944 out-of-bounds cases the fault position, prior writes and memory agreed with the baseline. |
| 21 | Packed-array integration | Nine detector categories were tried on the four CLI binaries. None selected an array path. All four timing intervals included zero. Constant division and remainder did generate code. |
| 22 | Resolved execution plans | A jaq adapter exposed a pure select/multiply/sum plan after JSON loading. For 80,000 integers the result was 2,133,306,666. Old Bled took 88.447 ms, fused Bled 0.157 ms, original Rust 45.997 ms and Rust with the same algorithm 0.100 ms. |
| 23 | Recognition in existing BLX4 | MiniJinja's unchanged BLX4 exposed three small instruction patterns executed 580,331 times per render workload. Its render loop still ran. Across four workloads the timing intervals included zero. |

### MiniJinja rendering

| No. | Experiment | Observation and decision |
|---:|---|---|
| 24 | Rendering code generation | Only 270 of 10,127 sampled instruction addresses lay in the previously optimized regions. A subsequent code-generation change reduced median complete rendering time from 5.200 to 5.046 ms in that trial. |
| 25 | Variable access | The estimated gap to Rust for variable loads and stores shrank from 0.723 to 0.464 ms. The complete rendering workload took 8.0% less time in this separate session. |
| 26 | 128-bit multiplication | Matching the product, carries and sign handling in BLX4 reduced the estimated multiplication gap to Rust from 0.306 to 0.061 ms. Whole-render medians and boundary checks are detailed below. |

### Audit, coexistence and updates

| No. | Experiment | Observation and decision |
|---:|---|---|
| 27 | Incremental build and audit | Studied fixture sets of 1,500 and 5,000 operations. In the 5,000-operation edit, 4,999 results were reused and one operation was rechecked. Six patterns generated the fixture. Each timing cell was observed once, excluding sealing. |
| 28 | Order editing | Two independent edits to a shared baseline were each tested across 30 combinations of company, role and order. Rust and Bled agreed with independent expectations for response, database rows and success audit records. |
| 29 | 100 business operations | Ten document types crossed with ten actions produced 100 related operations. Seven single changes per operation gave 700 erroneous candidates. First-stage checks rejected 400 in Rust and 300 in Bled. Adding the approved specification rejected all 700 in both. |
| 30 | Approved changes and language boundaries | The approved policy changed 40 operations. A rollback that expanded permissions was rejected. In a separate component test, Rust discounts and C delivery charges ran in isolated Bled units connected by Python. All 608 outcomes matched native Rust/C and independent arithmetic. |
| 31 | In-flight update and rollback | A simulated payment provider and a durable ledger exercised interrupted orders. An independent Rust reader checked four signed transition tables across 96 states each, agreeing on all 384 choices. Executing recovery solely in Rust remains untested. |

## Final four-application comparison

Windows x64, Intel Core i9-14900K, one logical CPU. Each configuration ran 24 times in each of eight sessions, with balanced execution order. The table gives medians of internal computation, excluding startup and translation. The baseline already includes the earlier variable-access improvement. The jaq baseline includes plan fusion and timing begins after JSON loading.

| Timed workload | Optimized Rust (ms) | Bled before (ms) | Bled after (ms) | Estimated 95% interval for time saved (ms) |
|---|---:|---:|---:|---:|
| MiniJinja, 20,000 render iterations | 2.163 | 5.370 | 5.194 | +0.003 to +0.337 |
| jaq, 80,000 integers | 54.673 | 0.185 | 0.181 | −0.012 to +0.015 |
| resvg, 2,000 shapes | 8.021 | 23.468 | 23.162 | −0.605 to +0.809 |
| base64, 2 MiB | 2.461 | 5.198 | 5.217 | −0.218 to +0.263 |

The estimated saving for the multiplication region was 0.245 ms. It came from sampling execution positions in 16 separate sessions, each with 16 runs. Computing the product accounted for an estimated 0.119 ms and then handling the sign saved a further 0.127 ms. Whole-render timing used uninstrumented runs. Study 25's 8.0% and study 26's 3.3% use different baselines and sessions. The other three intervals in study 26 allow either a gain or a loss on the measured input.

The multiplication trial checked signed overflow against independent arbitrary-precision arithmetic in 1,984 cases. In 192 cases with only the second output word out of bounds, both Bled versions completed the first write and stopped at the same second write. Application checks compared exit status, standard output and standard error, excluding timing markers.

## What the business examples establish

In study 29, Rust used application-specific checks and Bled used its contract and flow checks. Both then compared actual behavior to the approved policy. Human review time, the number of places a reviewer had to inspect and the cost of building those checks were unmeasured. The sample covers ten actions on ten related document types.

In study 30, a ¥5,100 order with a ¥100 discount cost ¥5,000 including delivery. With a ¥101 discount, the balance was ¥4,999 and the ¥600 fee brought the total to ¥5,599. This component contract returned an error for excess discounts before invoking the C unit in all 282 such cases. The Python connector and display were handwritten for this experiment. Its two units used separate memory and no host ports. The 100-operation database fixture and this component calculation were exercised separately.

Study 31 changed versions while a payment request was outstanding. In four retry controls using a fresh identifier, the simulated ledger showed two charges. Once the provider's deduplication record expired, the model's 192 trials found two minimal ways to complete safely. The provider could enforce one charge per business order from the first request, or it could invalidate the old request and allow a lookup in the settled ledger before a new send. Without the requisite evidence the prototype held the order. Real providers, production recovery and operator wait times remain open tests.

Component interfaces, migration of running workflows and idempotent retries all have prior art. The experiment asks which provider guarantee and action order allow a specific unfinished order to proceed across a version change. Comparison against those systems on the same faults remains open. [WIT interfaces](https://component-model.bytecodealliance.org/design/wit.html) · [Camunda process-instance migration](https://docs.camunda.io/docs/components/concepts/process-instance-migration/) · [AWS on safe retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

## Recompute the published medians

Run the following command from the repository root.

```sh
python -B repro/research/replay_medians.py
```

This recomputes the four rows of medians from the recorded nanosecond samples. Fresh timings require rebuilding the same application versions and feature sets and running the same inputs. To evaluate a port, use one integration revision, record translation and execution separately and compare output bytes, exit status and fault behavior before comparing speed. Cross-platform performance and independent replication of the historical experiments remain open. [Repository measurement rules](../measurement_rules.md)
