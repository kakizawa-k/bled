# Inheriting code from C and Python

Status: research. † marks the builder's own count, not re-run by the coordinator. The coordinator re-ran what is unmarked (2026-11-27).

The route: C source -> an existing compiler -> WebAssembly -> a Bled binary. Bled does not read C. It takes the WebAssembly module the existing compiler made and converts each instruction by a rule; the result is a unit that a verifier checks and a runtime executes. The source is used as it is (no change; its SHA-256 was compared with the distributor's list).

The module for this route is `bled.wasm_entry` (`lower`, `pack`, `unpack`, `verify`, a reference VM `VM`, `check_profile`). The package self-checks of it (31) run without a compiler or a WebAssembly runtime.

## 1. What is accepted

A module outside the table below is rejected before translation, with a reason code. 188 instruction kinds are accepted; each has a translation rule. The full table (`bled/wasm_entry/PROFILE.md`) in short:

| feature | decision | reason code when rejected |
|---|---|---|
| core instructions (172 of the first version) | accept | |
| sign extension (5), saturating conversions (8), `memory.copy`, `memory.fill` (2) | accept | |
| typed select (numeric types), multiple results, custom sections | accept | |
| `memory.init`, `data.drop`, passive segments, table instructions | reject | `op.unsupported`, `segment.passive` |
| reference types | reject | `ext.reference_types` |
| exception handling | reject (not implemented yet) | `ext.exceptions` |
| threads, vector instructions, managed objects, tail calls, 64-bit memory | reject | `ext.threads`, `ext.simd`, `ext.gc`, `op.unsupported`, `ext.memory64` |
| more than one memory, or none; a start section; an unknown section | reject | `ext.multi_memory`, `memory.none`, `section.start`, `section.unknown` |
| imports other than functions; function imports not in the port table | reject | `import.kind`, `import.undeclared`, `import.signature` |
| float globals, globals initialised from another global | reject | `global.kind` |
| malformed input | reject | `malformed.*` |

Outside calls are only the declared ports: `clock_time_get`, `fd_close`, `fd_fdstat_get`, `fd_read`, `fd_seek`, `fd_write`, `proc_exit` (of the `wasi_snapshot_preview1` set). A port the embedder does not grant stops the run. Result: 19 WebAssembly modules outside the accepted range were refused before conversion, each with its reason; 3 modules with an undeclared outside call were refused.

## 2. Verification and the reference run

`verify` checks a unit before it runs (type checks of four kinds, among others). Measured: 66 broken units, all refused; 13 versions with one check removed, all found. A unit is one binary file; from the file alone it is verified and run (the reference VM): 1,200 records agree with a WebAssembly runtime with 0 mismatches. The unit of the C standard library has 142 procedures and 175,812 bytes. A larger extended-form check: 127 procedures (82,586 bytes) verified in 0.035 s; 51 broken units all refused; 8 of 8 versions with a check removed found; a recursion 100,000 deep stops with a fixed code.

## 3. What was converted

| source | size | converted by rules | agrees with the WebAssembly runtime |
|---|---|---|---|
| A crypto library (first trial) | 26 functions | 26 of 26 | SHA-256, HMAC and a constant-time compare, 104 inputs each, 0 mismatches; 5 of 5 wrong-rule versions caught |
| The C standard library (second trial) | 95 functions, 20,714 instructions, 137 kinds | all (every instruction of the 172 of the first version has a rule) | 66 floating-point instructions on 22,513 special values: 0 mismatches; sort, float formatting, string to number, allocation and recursion (800 inputs): 0; 14 of 14 wrong-rule versions caught. The converted sequence is 1.66 times the original's |
| Python 3.12.10, source unchanged | 5,237,727-byte module, 5,773 functions, 1,114,737 instructions | **5,773 of 5,773 (100%)** | 45 expressions: 3,342 bytes of output, exactly equal to the WebAssembly runtime's |

Compared with the Python installed on the machine, 41 of the 45 expressions give the same result; 3 of the 4 differences are build differences (32 or 64 bit, the OS name) and 1 is a message of the C library.

## 4. Machine code

The units can be turned into x86-64 machine code by rules alone and run by the machine-code runtime (Windows x64).

- The Python 3.12.10 body (5,773 procedures, 1,247,919 instructions of the unit): the 45 expressions run in **0.145 s**, output equal to the WebAssembly runtime's (the reference VM takes about 51 s: about 350 times). On a busy machine 0.19 to 0.23 s. Converting the body takes about 11 s (the converter is written in Python). The same body also runs as one executable (section 5).
- No computation in machine code calls Python any more: 22 instruction kinds that used to call the reference function were moved into machine-code templates; every one of the 188 kinds, one by one, on 29,461 inputs: 0 mismatches against the reference VM†.
- 11 versions with one template made wrong: all 11 caught. An address out of range, a division by zero, the instruction limit and a recursion that is too deep end with fixed exit codes 102, 106, 101 and 110; the process does not crash. The instruction limit and the overflow of the value stack are stopped on the machine-code side. Machine code that was kept is checked by hash and rebuilt if it does not match (all 7 changed ones were rebuilt).

## 5. Executables with no Python at run time

- **The C standard library** (6 functions): one executable file of **611,328 bytes** with no Python at all: it loads 5 functions of one operating-system library, no Python module is in the process, and its output equals the WebAssembly runtime's.
- **The Python 3.12.10 body**: one executable file of **40.7 MB** (machine code 22.2 MB, the outside calls 0.07 MB, and a read-only picture of the 679 files of the standard library, taken when it is built, 13.6 MB). It is made without Python. The 45 expressions give 3,342 bytes of output, exactly the WebAssembly runtime's, in about 0.2 s from start to end. Only functions of the operating-system library are loaded (no Python module in the process). It still gives the same output when it is loaded at another address. A path outside the allowed range (going up, an absolute path, another drive: 8 cases) is refused by the mouth. An address out of range, a division by zero, the instruction limit and too deep a recursion end with fixed exit codes. The common entry has 34 self-checks, the same in the reference, the machine code and the executable.
- **After a later step** (jumps by table added, redundant moves of adjacent values removed; no check removed): the 45 expressions take 0.078 s (before 0.145 s); all 38 routines for outside calls are machine code; the slowest row takes 2.74 s instead of 7.22 s† (the WebAssembly runtime 0.82 s, the original 0.26 s). On Linux (under WSL) the output of the C standard library and of the Python body is the same (the builder's count†).

## Not implemented yet

| what | cause | next line |
|---|---|---|
| Exception instructions are not converted | not stated in the verified record | not set |
| The share of instructions the comparison passed is 81.1% | not stated | 85% (the line) |
| The Python body's executable: opening OS files at run time (today it uses the picture taken at build time); putting values in registers | not stated | not set |
| The Linux executable (the builder's count†) | not stated | not set |
| The same body on the 163-row library: 78 rows equal the original†; the hand-written route has 14 | 69 rows need libraries with machine-code extensions that are not inherited yet (images 31, XML 10, cryptography 7, TLS 7, numbers 6, others); 8 rows differ (OS differences 2, an error number 1, a version difference 1, set ordering 4); 8 rows need a repaired comparison tool | not set |

Machine code and the WebAssembly runtime disagree on 0 of 159 rows (4,427 inputs)†.
