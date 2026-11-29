# Accepted input profile

A module outside this table is rejected before translation, with the listed reason code.
Accepted instruction kinds: 188. Each one has a translation rule.

| feature | decision | reason code when rejected | note |
|---|---|---|---|
| core instructions (172 of the first version) | accept |  | each one has a translation rule |
| sign extension instructions | accept |  | 5 instructions |
| saturating float to integer conversions | accept |  | 8 instructions |
| bulk memory: memory.copy, memory.fill | accept |  | 2 instructions |
| bulk memory: memory.init, data.drop, passive segments, table instructions | reject | op.unsupported / segment.passive |  |
| typed select | accept |  | numeric types only |
| multiple results and block types by index | accept |  | read by the decoder; not exercised by the checks |
| reference types (more than one table, ref instructions) | reject | ext.reference_types / op.unsupported |  |
| exception handling (tag section, try, catch, throw) | reject | ext.exceptions / op.unsupported | postponed |
| threads (shared memory, atomic instructions) | reject | ext.threads |  |
| vector instructions | reject | ext.simd |  |
| managed objects | reject | ext.gc |  |
| tail calls | reject | op.unsupported |  |
| 64-bit memory | reject | ext.memory64 |  |
| more than one memory, or no memory | reject | ext.multi_memory / memory.none |  |
| start section | reject | section.start |  |
| unknown section id | reject | section.unknown |  |
| custom sections | accept |  | ignored |
| imports other than functions | reject | import.kind |  |
| function imports not in the port table | reject | import.undeclared / import.signature | default is reject |
| globals of float type, or initialised from another global | reject | global.kind |  |
| malformed input (magic, version, truncated, over-long integer) | reject | malformed.* |  |

## Declared ports

A function import that is not in this table is rejected (reason code import.undeclared).
A port that the embedder does not grant stops the run.

| import | parameters | results | maps to |
|---|---|---|---|
| wasi_snapshot_preview1.clock_time_get | i32 i64 i32 | i32 | declared clock value |
| wasi_snapshot_preview1.fd_close | i32 | i32 | declared stream (close) |
| wasi_snapshot_preview1.fd_fdstat_get | i32 i32 | i32 | declared stream (kind) |
| wasi_snapshot_preview1.fd_read | i32 i32 i32 i32 | i32 | declared input stream |
| wasi_snapshot_preview1.fd_seek | i32 i64 i32 i32 | i32 | declared stream (no position; reports not seekable) |
| wasi_snapshot_preview1.fd_write | i32 i32 i32 i32 | i32 | declared output stream |
| wasi_snapshot_preview1.proc_exit | i32 | - | end of run with a code |

## Reserved extension seams (pre-OSS)

The following extension namespaces and metadata hooks are reserved for optional
capability-gated accelerators. By default, every import in these namespaces is
still rejected (`import.undeclared`) unless an embedder explicitly declares and
grants the capability:

| seam | namespace / marker | default decision | purpose |
|---|---|---|---|
| CPU SIMD acceleration | `bled_simd.*` / `ext.simd` | reject (`import.undeclared` / `ext.simd`) | AVX2/FMA3 vector dispatch and future Wasm SIMD128 lowering |
| GPU compute offload | `bled_gpu.*` | reject (`import.undeclared`) | Verified PTX (`nvcuda.dll`) and SPIR-V (`vulkan-1.dll`) kernels with GPU `t102` bounds-guard error slot |
| Tensor / AI operators | `bled_tensor.*` | reject (`import.undeclared`) | Capability-gated GEMM, Q4_0/Q8_0 quantized matvec, RMSNorm, Softmax, SwiGLU |
| Multi-asset seal | `BSL2` manifest | opt-in (`seams.py` + `seal.py`) | Ed25519 + anti-rollback floor over unit, weights, and GPU kernel bundles |
