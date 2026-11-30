# Bled

**Bled is a way to build a web backend whose code is written by an AI model.**
The model's code cannot do more than a written specification allows.
You write that specification as a *contract*: one JSON file per operation, saying what it takes, checks, calls and returns.
A tool turns each contract into a small program, called a *mouth*.
The tool checks that every mouth is exactly what its contract produces, and then signs the whole set.
The server starts only a signed set.
Rules inside the database refuse what a contract does not allow, even when a mouth is wrong.

Version 0.0.1 · research stage (2026-11-27) · not for production use · Apache License 2.0 · Python 3.12, no dependencies.

Overview page (English / 日本語 / 中文): https://kakizawa-k.github.io/bled/ (its source is [`docs/index.html`](docs/index.html)). 日本語の README: [`README.ja.md`](README.ja.md).

## Try it (about 2 seconds, no database needed)

From the root of this repository:

```
python -m bled demo --no-db
```

Measured: 1.7 s on one Windows 11 x64 machine. It checks the 6 sample operations, builds and signs them, shows that a bundle with one byte changed is refused (exit code 33), and runs 18 requests against a fake database: 0 differ from the contract. It prints the path of its work directory and keeps it (`--clean` removes it).

With PostgreSQL 16 on the machine (`initdb`, `pg_ctl`, `psql` on `PATH`, or `--pg-bin <dir>`), the full version also runs the database-side guard on a temporary database:

```
python -m bled demo
```

Without those tools it falls back to the no-database version. `python -m bled doctor` checks the machine; `python -m bled new <dir>` writes a starting project.

![From a contract to a running binary, and what the database enforces](docs/figures/chain.svg)

## Words used on this page

- **contract**: a JSON file that describes one operation: inputs and their checks, branches, which database expressions are called and in what order, and the response.
- **flow**: the steps of one operation, as a diagram (JSON).
- **mouth**: the small binary that runs one operation. It cannot send SQL; it can only call, by number, the expressions its contract lists.
- **seal**: an Ed25519 signature over the whole set of checked binaries. The runtime checks it before it loads anything.
- **guard** / **net**: the rules inside PostgreSQL (roles without table rights, signed tickets, row policies, a check at commit). "Net removed" means a copy with those rules taken out, used to show that the attacks are real.
- **coordinator**: the agent that assigns work and re-runs every number separately from the agents that built the component (with random seeds the builders never saw).
- **†**: a number only the builder reported; the coordinator has not re-run it. Numbers without † were re-run by the coordinator.

## What is checked, and what is not yet

Numbers re-run by the coordinator on 2026-11-29 (evening), on an export of one commit of this tree, unless a row gives another date or is marked †.

| What | Result |
|---|---|
| A binary is exactly what its contract and flow produce | 23 operations, 35,429 rewrites of every value of their contracts and flows, each entered next to the **original** binary: **0 passed**. Without this check: 1,991 pass. This measures a source changed while its binary is kept; the next row measures a changed source whose binary is emitted again |
| Two places that say the same thing agree | The same rewrites, each with its binary emitted again from the rewritten source (what a developer does), through the chain and the whole-figure check that sealing runs (`repro/consistent_rewrites.py`). Until 2026-11-29 **eight kinds of contradiction passed and could be sealed**: the roles of the entrance gate, of a write expression and inside its statement; the declared output and the value the success end returns (a closed output could return the user's email); the select names, `cols` and the column a flow reads; the name read from a write result; a statement that does not parse; `built`; the audit of a gate branch; the expression numbers. Each is now refused (`tests/test_role_consistency.py`, `tests/test_contract_figure_consistency.py`, and the guard's database check for statements). 2,499 of 35,429 still pass; read shape by shape, they are values written in one place only, reorderings, widenings, labels nothing reads, statements the database check refuses, and one open issue (`after`, below). **These were closed by adding rules, not by structure**: see Known open issues |
| Contracts and diagrams say the same thing | The operation contracts and one world contract must re-emit the four whole-system diagrams exactly, or nothing is built or sealed. Of 971 and 1,206 rewrites of diagram values in the two samples, the only ones that reach the seal are annotations (56 and 66) and pure reorderings (15 and 20): **0 others** (before this check, 153 and 172 reached it). Of 361 rewrites of the two world contracts with the diagrams left alone, 351 are refused and 10 are reorderings that re-emit the same diagrams: 0 pass while the diagrams differ |
| Breaking the chain around the core | 300 duplicate-contract attacks and 255 overlapping-route attacks: 0 reached a wrong mouth or the seal. A role check written by the contract is emitted in front of each expression call: 944 runs over 236 binaries, 0 calls by a role the contract does not list |
| Package self-test (`python -m bled selftest`) | PASS 17, FAIL 0, with and without the optional `cryptography`. Each of the 21 registered gates has a fault that only it stops; hiding any one turns the self-test red. 170 unit tests that need no database pass (30 skipped); 23 guard tests pass against PostgreSQL 16 |
| Database-side guard (fresh PostgreSQL 16) | 267 attack kinds, twice in a row: **0 got through**, 0 broken. With the guard's privilege net removed, 84 get through. 32 of 32 seeded faulty versions found (these on 2026-11-29 morning, commit b6d31f6d, the same guard SQL). The check now also prepares every expression and refuses one that does not parse. Demos with the database: notes, 248 attacks, 0 got through; tickets, 60 requests (14 of 14 successes, 29 of 29 refusals), 0 reached another tenant's rows |
| Reading a flow as Python and back (`python -m bled.decompile`) | 20 sample flows: flow to Python to the same flow. `run` goes through the emitter and the reference runtime (no second interpreter). The [64-case reproduction](docs/decompile_forms.md) read back 64 forms, ran 55 emitted binaries and wrote all 55 via `bled emit` |
| Reusing existing code (C and the CPython 3.12.10 interpreter, through WebAssembly) | All 188 instruction kinds on 294,908 edge-value inputs: 0 mismatches (`repro/wasm_entry_ops.py` runs this from the repository alone). The interpreter runs as one executable with no Python at run time; 45 expressions give the same 3,342 bytes of output as a WebAssembly runtime. A library test of 163 rows: 125 give the original's result. The slowest row is about **5 times slower** than the original CPython (1.3 s against 0.26 s) |

### Known open issues (not hidden)

- **Trust still rests on code.** The verdict that leads to a seal is made by hand-written rules (42 in the contract check, 33 in the flow check) and depends on the emitter, the reference runtime and the guard's SQL being right. The eight kinds of contradiction found on 2026-11-29 were missing rules, and they were closed by adding rules. That is not the design: the root of trust is meant to be the contracts and figures alone, with the machinery fixed and small. Being changed: (1) every value written in one place, the others made from it, so that a contradiction cannot be written; (2) the verdict = emit everything again from the contracts and figures and compare bytes; (3) that small core written twice, independently, both of which must agree; (4) the binary read back to contract and flow by a reader that shares no code with the emitter.
- **Call order (`after`).** Taking an `after` out of a contract is admitted; it only weakens the database's net (a broken mouth could then skip the read before a write). The order is also said by the branch's `must` and by the flow.
- **Machine-code backend.** This release carries version 28 of the native backend (merged 2026-11-29). Its speed and its own acceptance runs are the builder's† and have not been re-run by the coordinator on this export; the instruction comparison above (294,908 inputs) was.
- **Attack rounds.** Four rounds of attack by separately prompted agents found 38 problems. They are being closed by root cause rather than one at a time; a technical report with the full list and counts is in preparation.
- **Contracts and diagrams.** A diagram says which block reads or writes which table, not which expression does: of 158 rewrites of the diagram-facing fields of operation contracts, 115 are refused and 43 pass because the re-emitted diagrams are identical (each takes a table out of one expression while another expression of the same block still touches it). The world contract lives in a provisional place (`figures/world.json`), has no schema file or error codes of its own yet, and there is no `bled figures emit` command yet.
- **Database-side guard.** It detects changes made by an administrator (settings, grants, replaced built-in functions) and closes the entry; it does not prevent them. The keys of an audit row's free-form field are not bound yet. Details and the remaining hand-written lists: [`docs/guard.md`](docs/guard.md).
- 10 of the 21 registered gates still match forms or lists instead of comparing with a re-emission.
- A ticket whose role field is null, a number or a boolean ends in status 500 instead of 403 (the expression is not called).
- The machine-code runtime and the single executable are **Windows x64 only**. The Linux executable is the builder's count†.
- **CI: the first run (2026-11-28, started by hand) was red** and found a real defect, now fixed: without the optional `cryptography` package the sealing tool accepted an empty signing key. In the [second CI run](https://github.com/kakizawa-k/bled/actions/runs/46024884691), Windows and Linux passed. On macOS the package self-test passed its runnable checks, but the measurement-tool self-test failed when identifying a child process. The unit tests were skipped. Details: [`docs/status.md`](docs/status.md).
- Part of the comments in the source are in Japanese. What the tools print to a user is English or Japanese, chosen with `BLED_LANG`.
- Exception instructions are not converted yet; threads are not accepted by the common entry.

Full dated list: [`docs/status.md`](docs/status.md). Questions: [`docs/faq.md`](docs/faq.md). Reproducing the numbers: [`docs/reproduce.md`](docs/reproduce.md) and `repro/`.

## Where it stands, and where help is wanted

The foundation works: contracts and diagrams as the source of truth, binaries admitted only if the source re-emits them byte for byte, a sealed store, a database-side guard, and existing C code (CPython included) reused by rule-based translation. What is not done is mostly optimisation and breadth. We would like help with it.

- **Speed.** On our slowest test row the translated CPython takes about 0.7 s against 0.26 s for the original, with version 28 of the machine-code backend now in this tree (measured 2026-11-29 on one Windows x64 machine). Two acceptance checks of that backend are still open (see [`docs/status.md`](docs/status.md)).
- **Whole existing backends.** Translated code has no threads, processes or sockets yet, and native extensions written in Rust pass only in part.
- **The emitter** refused 9 of the 64 published probes. See the [form-by-form results](docs/decompile_forms.md).
- **Other machines.** The performance measurements come from one Windows x64 machine. Comparable measurements on Linux and macOS are still open.
- **Breaking it.** A technical report that lists every break found so far, with its count, is in preparation; until it is out, [`docs/status.md`](docs/status.md) says what is open. A new break is the most useful contribution; [`SECURITY.md`](SECURITY.md) says how to report one.
- **A baseline, and people.** Nobody has measured yet whether contracts and diagrams are easier to review than code, or compared the same operations written in a conventional language behind the same guard.

Start with [`docs/status.md`](docs/status.md) (what is open, with causes) and [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Where Bled is going

Bled starts as a backend language, but the idea is not tied to backends. Any program that can be written down as contracts and diagrams can be checked, translated and made faster in the same way, and code already written in other languages can cross over through WebAssembly. The aim is one language that reaches as far as Python does today: server backends, infrastructure, devices and network protocols, and AI workloads. Like Python, it would get there mostly by taking over the libraries that already exist in C, Rust and Python rather than by rewriting them. Unlike Python, every program would stay under the same checks and run faster than the code it replaces.

This is a direction, not a description of this repository. The table says what exists now and what comes next.

| Area | Now, in this repository | Next |
|---|---|---|
| Web backends (HTTP operations over PostgreSQL) | contracts, flows, emitter, signed store, database-side guard, two examples | move one real product end to end, with all of its operations and scheduled jobs |
| Reusing existing code | C and CPython 3.12 through WebAssembly (188 instruction kinds on 294,908 inputs, 0 mismatches); 82 source formats read and run on small functions (layers 1 to 3) | third-party Python packages with native parts (research builds already import most of the modules that product uses); threads, sockets and database drivers in translated code |
| Translating between languages | Rust and C functions emitted as standalone Python and JavaScript, checked against the originals (layer 4 example) | whole modules, with their state and errors |
| Speed | machine code for Windows x64; the slowest test row takes about 0.7 s against 0.26 s in CPython; real Rust applications run 2 to 3 times slower than optimised Rust | faster than what it replaces: first twice as fast as CPython, then on a par with Rust and Go |
| Platforms | machine code on Windows x64; the reference runtime anywhere Python 3.12 runs | Linux x86-64 and ARM machine code |
| Infrastructure, devices and protocols | none yet | operating-system services, network protocols and microcontroller targets, each with contracts for time, memory and faults |
| AI workloads | none in this repository | models and their inputs and outputs under the same contracts and seal |

### What we check before claiming each step

- **Trust.** The decision to seal must stop depending on hand-written checking rules. This is in progress: every value is written in one place and the rest is made from it, the decision is to make everything again and compare bytes, and that small core is written twice, independently. See Known open issues.
- **Same behaviour for a real product.** The moved product, touched the same way as the original, gives the same results on recorded requests.
- **Speed.** It is measured on Linux and Windows against the code it replaces, with the same inputs, before any speed claim.
- **Outside review.** An independent audit or a public reward for breaks comes before any claim of production use.
- **Cost of writing.** We measure how long a contract takes to write and to review, against the code review of the same change.
- **Each new area.** Its own failures (real time, memory limits, hardware faults) are written as contracts before code.

## Which commands run where

| Command | Windows x64 | Linux x86-64 | macOS |
|---|---|---|---|
| `contract`, `flow`, `emit`, `conform`, `chain`, `seal`, `run`, `decompile`, `demo --no-db` (reference runtime, Python) | yes | CI package self-test passed (1 native item skipped) | CI package self-test passed (1 native item skipped); unit suite pending |
| machine-code runtime, `runtime build`, the single executable | yes | no (builder's Linux executable†) | no |
| `guard`, `demo` with a database | yes (PostgreSQL 16) | not re-run | not tried |

## What Bled is

1. **The source of truth is a contract plus diagrams, not code.** Identifiers are assigned by machine. `docs/concept.md`.
2. **The body of an operation is a mouth** that a model writes; it can only call the expressions its contract declares. `docs/architecture.md`.
3. **The database stops a wrong or hostile mouth**: no table privileges for the mouth's role, a signed ticket verified inside the database, row-level tenant policies, a commit-time check against audit records. `docs/guard.md`.
4. **Only binaries that match their contract and diagrams run**: a chain of checks ends in a seal that the runtime verifies in machine code. `docs/guarantee.md`.
5. **Translating and decompiling** let existing code cross over; a copy is accepted only when it behaves the same on the same inputs. `docs/translate.md`, `docs/inherit.md`, `docs/decompile.md`.
6. **Measurement rules**: lines are fixed before results, the builder's own checks are not trusted, checks are tested with planted faults. `docs/measurement_rules.md`.

## Layout

| File | Content |
|---|---|
| `docs/install.md`, `docs/quickstart.md`, `docs/tutorial.md` | what can be run today, step by step |
| `docs/concept.md`, `docs/architecture.md`, `docs/guarantee.md`, `docs/guard.md` | the design |
| `docs/translate.md`, `docs/inherit.md`, `docs/decompile.md`, `docs/whole_figures.md`, `docs/gpu.md` | the other tools and measurements |
| [Source import and execution matrix](docs/layer1-inputs.md) | 82 source profiles, independent execution results and reproduction commands |
| [Layer 3 by discipline](docs/layer3-matrix.md) | Generated fragments and independent runtime observations across 82 inputs and 82 outputs |
| [Optional optimization at layer 2](docs/layer2-native.md) | Rule selection and original, previous and selected native timings across 82 profiles |
| `docs/reference_*.md` | every field, step, rule number, exit code and command |
| `docs/measurement_rules.md`, `docs/playbook.md`, `docs/for_agents.md` | how numbers are produced and checked |
| `docs/status.md`, `docs/faq.md`, `docs/reproduce.md` | status, questions, reproduction |
| `examples/notes/`, `examples/tickets/` | a 6-operation and a 14-operation sample |
| `repro/` | one script per reproducible number |

The main documents have a Japanese counterpart (`*.ja.md`); the English files are primary. `CONTRIBUTING.md`, `SECURITY.md` and the READMEs under `examples/` and `bled/wasm_entry/PROFILE.md` are English only.

## How to cite and credit

- **Using or redistributing the software** (as it is, or changed; commercial use included): allowed, under the Apache License 2.0, on one condition that matters to us: **say that it comes from us**. Ship `LICENSE` and `NOTICE` with every copy and every work derived from it. `NOTICE` carries the line "Based on Bled by Blendix Inc. M&K", and section 4 (d) of the license requires that its attribution notices be carried along (in a NOTICE file, in the documentation, or wherever the derived work shows third-party notices). Keep the copyright and attribution notices in the files, and state in each file you changed that you changed it.
- **Mentioning it in a paper or an article**: cite this repository, as given in [`CITATION.cff`](CITATION.cff). A technical report (Shunichi Matsuda and Keigo Kakizawa, "Admitting Only Re-Emittable Binaries: Contracts and Whole-System Diagrams as the Source of Truth for Model-Written Backends, and What Three Adversarial Rounds Found") is in preparation; when it is published, `CITATION.cff` will point to it.
- **The technical report**, when it is published, will be under a different license from the software, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): reuse with credit.

## How it was made

Bled was built with language models. The authors set the vision, the goals and the acceptance criteria, and approved or rejected every design proposal. The implementation, the experiments and measurements, the adversarial readings and the first drafts of these documents were produced by language-model agents, each role in a separate context: the coordinator that re-ran the numbers was Claude Fable 5.2, and the builders, attackers and readers were Claude Opus 5.5 and Claude Sonnet 5.5 agents (models by Anthropic). All of these roles were played by models of one family, which is a limit of the evidence; a technical report, in preparation, says so and describes the method. The authors take responsibility for the content.

## License and contact

Apache License 2.0: see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Security reports: [`SECURITY.md`](SECURITY.md). Contact: info@blendix.net. Repository: https://github.com/kakizawa-k/bled. People who contributed: [`CONTRIBUTORS.md`](CONTRIBUTORS.md).

Made by: Blendix Inc. M&K. Company: https://blendix.net. GitHub: https://github.com/kakizawa-k and https://github.com/msblendix.
