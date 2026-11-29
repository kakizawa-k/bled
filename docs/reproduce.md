# Reproducing the numbers

Every number in the README and the paper that this repository can reproduce has one script under `repro/`. "The paper" on this page is a technical report that is in preparation and not published yet.
Each script uses only the Python standard library and `bled`, opens no listening port, and needs no network.

Common interface:

- `--tree DIR` — repository root to import `bled` from (default: the repository the script lives in).
  The **first output line is always the imported package location** (`bled package: ...`); check it.
- `--seed N`, `--quick` (a sample that finishes in seconds), and the full run by default.
- The last line is machine-readable: `RESULT name=... tried=... admitted=... expected=... ok=true|false sec=...`
  (`duplicate_and_prefix.py` prints two and `wasm_entry_ops.py` three). The exit code is 0 only when every result matches.
- Refusal lines of the chain (`NG ...`) are hidden; pass `--verbose` to see them.

Run everything: `python repro/all.py` (or `python repro/all.py --quick`). It ends with a table and
`RESULT name=all ... ok=true|false`, and exits 1 if any script is not ok.

Requirements: Python 3.12 (measured with 3.12.10). Everything runs on any OS except: machine code in
`wasm_entry_ops.py` runs on x86-64 only (measured on Windows x64; elsewhere the reference VM is used), and the
store-tamper cases for `\\?\` names, alternate data streams and junctions exist only on Windows.
Times: one Windows 11 x64 machine that was busy with other work at the same time; expect less on an idle machine.
Measured on the current tree: `all.py` full **669 s**, `all.py --quick` **136 s** (all 7 scripts).

## Python-view form coverage

`python -X utf8 -B repro/decompile_forms.py --check-docs` runs the 64 fixed cases and compares each verdict with the English and Japanese tables. See the [form matrix](decompile_forms.md). This deterministic check runs separately from `repro/all.py`.

## Claims that this repository reproduces

| Claim | Command | Expected | Quick | Full |
|---|---|---|---|---|
| Every single-leaf rewrite of a sample contract or flow, submitted with the original binary, is refused; without the re-emit stage, some get through. | `python repro/mutation_closure.py` | `admitted=0`, `no_reemit>0`. Paper: 35,007 / 0 / 2,371 (23 operations). The current tree gives 35,350 / 0 / 2,357: the count follows the sample contracts, which changed after the paper's run. | 5 s | 151–301 s |
| Measurement, not a claim: the same rewrites with the binary emitted again from the rewritten source, through the chain and the whole-figure check; what still passes, grouped by the shape of its path. | `python repro/consistent_rewrites.py` | 2026-11-29 after the fixes: 35,429 tried, 2,499 passed (read shape by shape in the status page). |
| Machine-made duplicates of an operation (same/other id, same/other path, spelling-only path differences, operations missing from the figure): 0 sealed, 0 non-original binaries in the bundle. | `python repro/duplicate_and_prefix.py` (`name=duplicate`) | `tried=300 admitted=0` | 8 s (100) | 27–34 s |
| Prefix-path contracts (a word or parameter appended, a word turned into a parameter or back), with a smaller or larger port id: the original path's request never reaches another port (dispatch through the bundle table, reached port run on the reference executor). | `python repro/duplicate_and_prefix.py` (`name=prefix`, 5 per kind) | `tried=255 admitted=0 refused=95 both_ok=160` | 16 s (51) | 44–75 s |
| Roles are enforced where the expression is called: 237 flows (role check removed, inverted, constant, ticket rewritten, ...), 236 binaries, 4 tickets = 944 runs, 0 calls of an expression by a ticket outside its `roles`, including flows the chain refuses. | `python repro/role_enforcement.py` | `tried=944 admitted=0 flows=237 emitted=236`. The split chain-admitted / chain-refused depends on the seed (76/160 with seed 1; 73/163 and 66/170 with others); the claim is the 0. | 12 s | 30–39 s |
| Every registered gate has a fault only it stops; switching any one gate off makes the self-check red. | `python repro/gate_knockout.py` | `admitted=0`. Paper: 21 of 21. The current tree registers 21 gates (21 of 21). | — | 35–37 s |
| Changes to a sealed store (added, modified, removed files; trailing dot/space names; alternate data streams; empty dirs; hard links; junctions): 0 pass verification. | `python repro/store_tamper.py` | `tried=21 admitted=0 cannot_create=2` (Windows without the symlink privilege; fewer cases elsewhere) | — | 5 s |
| Decompiler: 20 sample flows round-trip identically; Python view vs binary on inputs made from the contracts: 0 mismatches; accepted text edits behave like their binary, bad edits are refused; one `ast.unparse` pass reads back identically; machine-made text edits: 0 violations (key moved, names merged). | `python repro/decompile_roundtrip.py` | `admitted=0`. `--quick` (1 seed) gives the paper's 897 inputs and 92 edits. Full: 2,685 inputs, 276 edits (150/150 bad refused), 92/92 reformatted, 2,365 text edits counted of 2,400 drawn (35 skipped), 0 violations. | 34 s | 75–87 s |
| Generic entry, no external tool: 10,000 broken modules give no exception other than the defined `Reject`; 1,500 rewritten unit files give nothing but a defined refusal or a defined stop. | `python repro/wasm_entry_ops.py` | `wasm_broken_modules tried=10000 admitted=0`, `wasm_rewritten_units tried=1500 admitted=0` (here: 1,148 read/verify refuse, 229 ran to a defined end, 123 refused before running). The paper's split (1,294 / 140 / 66) used a larger C-library unit not in this repository; the claim is the 0. | 2 s | 12 s |
| Generic entry: 188 instruction kinds x edge values, 294,908 sets: the reference executor and the machine code in three forms (all templates, fused and register forms off, with the stack-balance check) give equal result bytes or the same kind of stop on every set; a control with the address guard loosened by one page is reported as different. | `python repro/wasm_entry_ops.py` (part iii; x86-64) | `wasm_instruction_sets tried=294908 admitted=0 forms=3 external=none control=detected` (the control differs on 613 sets). With `--only iii --wasmtime PATH` the same module also runs on that runtime and all four forms are compared with it: `external=wasmtime`, 0 mismatches, 0 not-a-number payload differences (measured with wasmtime 51.0.0). | 16 s | 16 s (84 s with the external runtime) |

**Per-instruction comparison (part iii of `repro/wasm_entry_ops.py`).** The script builds the test module itself: one function per accepted instruction kind (188 kinds) and a driver that feeds each function a table of edge values, 294,908 sets in all. It runs every set on the reference executor of the package and on the machine code in three forms, and requires equal result bytes or the same kind of stop. A control run with the address guard loosened by one page must be reported as different. Without an external runtime this shows that the four forms of this package agree with each other and that the comparison is able to see a loosened guard. It does **not** show that the shared behaviour is what the WebAssembly specification asks for; a misreading made the same way in the reference executor and in the templates would pass. Give `--wasmtime PATH` to add that. Part iii needs an x86-64 machine (or `--wasmtime`); elsewhere it reports `ok=false`, because it has nothing to compare, and `all.py` exits 1.

## Not yet reproducible here

| Claim | What is missing |
|---|---|
| Generic entry: 623 of 623 versions with one write-back removed are caught. | The script that removes the write-backs one at a time is not in this repository yet. |

## What this repository cannot reproduce

- **The inherited language runtime** (45 expressions, 163 library rows, 50 asynchronous scripts): needs the upstream
  interpreter sources, third-party library sources (zlib, OpenSSL, libffi, numpy, ...), a C-to-wasm compiler and a
  wasm runtime. None of these are in the repository.
- **Speed numbers**: depend on the machine, and the measured layout effect (±17% from a one-page shift of the state
  area) is not yet fixed in the public tree.
- **Database-side guard** (`python -m bled guard attack`): needs a PostgreSQL server you control. Start a disposable
  PostgreSQL, point the guard's settings at it, run `python -m bled guard attack`; expected: 0 attacks pass. This
  repository does not start a database for you.
- **Adversarial rounds and root analysis**: counts of a human/agent review process, not of a script.

## Table 1 of the paper, row by row

| Table 1 row | Reproduce with | Or: why not here |
|---|---|---|
| E1 re-emission equality (35,007; 0; 2,371) | `mutation_closure.py` | — (count follows the samples; see above) |
| E1 shared part (21 parts; 521 byte rewrites; 0; 0) | — | no public script yet |
| E2 adversarial rounds (3 rounds, 33 breaks) | — | review process, not a script |
| E3 roots (33 breaks, 8 roots) | — | analysis of E2, not a script |
| E4 checks by kind (104 checks) | — | code reading, not a script |
| Roles closure (944 runs, 236 binaries, 0) | `role_enforcement.py` | — |
| Route closure (300 duplicates; 255 prefix attacks; 0; 0) | `duplicate_and_prefix.py` | the "mechanism removed" column (138; 134) needs the tree before the fix |
| Gate table (21 gates, each red) | `gate_knockout.py` | — (current tree: 21 gates) |
| E5 guard (243 attack kinds) | — | needs PostgreSQL (`python -m bled guard attack`) |
| Round 4 on the guard | — | review process |
| E6 unit files (1,500, 0) | `wasm_entry_ops.py` (part ii) | "69 before" needs the earlier entry |
| E5 guard faults (15; 93; 62) | — | needs PostgreSQL |
| E5 role self-rewrite (98 statements) | — | needs PostgreSQL |
| E6 instructions (188 kinds, 294,908 sets) | `wasm_entry_ops.py` (part iii) | agreement with an external runtime needs `--wasmtime`; "623 of 623" has no public script yet |
| E6 CPython (45 expressions) | — | needs the inherited runtime build |
| E6 with libraries (163 rows) | — | needs the inherited runtime and library sources |
| E6 asynchronous (50 scripts) | — | needs the inherited runtime build |
| E7 decompiler (20 of 20; 897 inputs; 0) | `decompile_roundtrip.py --quick` | "11 of 12 wrong rules caught" has no public script yet |

Also reproduced but not a Table 1 row: the sealed-store tamper cases (`store_tamper.py`) and 10,000 broken modules
(`wasm_entry_ops.py` part i).
