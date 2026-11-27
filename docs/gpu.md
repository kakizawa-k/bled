# GPU measurements

Question: how far can Bled go as a language, when GPU computation is written directly at the low level (PTX) and the structure is tightened? This is about Bled's reach, not about any one system.

Hardware: one consumer GPU (GTX 1080, compute capability 6.1, 8 GB, driver supporting CUDA 13.0) on Windows 11. Two experiments: the small experiment calls the driver and OpenCL directly (nothing installed); the CUDA experiment adds, in virtual environments only, the NVIDIA runtime pieces (cuBLAS, NVRTC), PyTorch (2.14.1, built for CUDA 12.6, the last series that still supports this architecture) and CuPy 14.2.0 as comparison targets.

## What the coordinator re-ran (2026-11-27)

- Small experiment (driver and OpenCL called directly): correctness re-run with unseen seeds: **3,789 passes** (correctness only).
- CUDA experiment (adds cuBLAS, NVRTC, PyTorch and CuPy as comparison targets): correctness re-run with seeds 73519 and 88243 (621 s): **5,582 passes, 51 failures, 4 findings**. Line W1 (the system was not changed by the installation) 14 of 14; line W2 (results match the contract) 2,402 of 2,402. Of the 51 failures, 48 are on the side of the compared frameworks, where their behaviour differs from the contract (the order of equal values in top-k; rounding of tiny numbers through flush-to-zero). **3 are in our versions**: 2 are time limits of a check, and 1 is a single mismatch in the version that splits a large matrix product and lines the pieces up. The mismatch is intermittent (the builder saw one in another place and could not reproduce it); the cause has not been investigated.
- **Speeds were not re-measured by the coordinator, so every speed below is unconfirmed (†): the builder's report.** The builder itself reported that numbers moved by 1.2 to 3.5 times between runs on some cells, so only ratios measured in one run with interleaved versions can be trusted.

## Reported results

- Small experiment: 67 seeded faults put into two versions: all caught except the equivalent ones†. No failing line among U1 to U4.
- CUDA experiment: seeded faults: 86, of which 83 caught and 3 equivalent†.
- Hand-written PTX against PTX from NVIDIA's compiler (NVRTC), tasks 1 to 3: the same procedure took 0.89 to 1.12 of the compiler's time (no difference); the same structure took 0.96 to 1.03 on task 1 and 0.75 to 0.89 on tasks 2 and 3†. The two versions differ in launch count (20 against 26), which may explain about half of that difference (a guess).
- Against cuBLAS, 64-bit float matrix product, n = 512: 0.87 of cuBLAS's time, at 80% of the measured 285 GFLOP/s peak†.
- Against cuBLAS, 32-bit float matrix product 4096³: cuBLAS 7,268 GFLOP/s, 85% of the measured 8,516 peak; our tiled version 2,712 (32%), 2.66 times slower; the plain version 236, 31 times slower†.
- Fused versus unfused: attention with length up to 256, fusion is 1.1 to 1.6 times faster; from length 1,024, the unfused cuBLAS-based version is 3.4 to 4.8 times faster†.
- Cost of calling small operations: direct driver launch about 13 µs; cuBLAS call 15 to 17 µs; with a graph 1.6 to 2.3 µs; PyTorch eager 24 to 34 µs, graph 2.6 to 5 µs; CuPy eager 50 to 80 µs†.
- Against PyTorch and CuPy: for small inputs, top-k, search and embeddings, our fused version is 3 to 14 times faster than a plain PyTorch version. PyTorch and CuPy win on 32-bit matrix product (1.6 to 2.0 times at 2048³, 2.2 to 2.3 times at 4096³) and on attention (1.4 times at length 1,024, 3.5 times at length 4,096)†.

Reading: a hand-written low-level version matches the compiler's code and sometimes beats a general library on small, fused work; it loses badly to tuned libraries on large matrix products. No claim of "faster than" is made across different structures.

## Not done / unknown

The continuation filled the remaining cells (builder's report†): a re-take of one task (10⁷ elements) went from 3.16 ms to 0.92 ms, against 2.52 ms for CuPy's cumulative sum; first-call time (including setup): hand-written 349 to 476 ms, cuBLAS-based 800 to 1,238 ms, CuPy 796 to 992 ms, PyTorch 2,600 to 2,738 ms. End-to-end timing is not in this snapshot. Whether a model writes such code reliably is not measured.
