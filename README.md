# Bled

**Bled is a language for building software that runs correctly no matter who wrote the code, without depending on code review or on the code being correct. Correctness is gathered in one place, the contracts and diagrams; people and AI write them together, and people manage them. The code and the binary are made from them by machine, and if one byte differs, nothing runs. So the contracts and diagrams are all you need to look at.**

Version 0.0.1 · research stage · Apache License 2.0 · Python 3.12+, standard library. Overview page (English / 日本語 / 中文): https://kakizawa-k.github.io/bled/ . **日本語は下: [日本語](#japanese)** (日本語だけの版: [`README.ja.md`](README.ja.md)).

### Run your first request

```sh
git clone https://github.com/kakizawa-k/bled.git
cd bled
python -m bled new ../shop --run
```

Use `python3` or `py -3.12` if needed. Choose a new or empty folder. Expect `status: 200` and two items.
Edit `../shop/dev.db.json`, then run `python -m bled run ../shop`. No install, database, account or network access is needed after cloning.

[Quickstart](docs/quickstart.md) · [Add an operation](docs/tutorial.md) · [What is checked](docs/guarantee.md) · [CLI](docs/reference_cli.md)

## Why we built it

In our own software development, code review and testing kept jamming, and development slowed down. So we set out to build something that runs without depending on the code.

Whether a person or an AI wrote the code, the software should run correctly without depending on the code being correct, and the code should no longer need inspecting or reviewing. Gather correctness in one place and manage only that place, and the code and software behaviour that follow from it are fixed. What is fixed needs no inspection. Bled is a language for that.

## How it works

```
  contracts and diagrams  ─────▶  code and binary  ─────▶  runs
  (written by people and AI,      (made by machine)        if it differs by one byte from what the
   managed by people)                                      contracts and diagrams re-emit, it does not run
```

- **Contract**: one per operation, saying what it takes, checks, calls and returns. The whole system has one whole-system contract.
- **Diagrams**: the four whole-system diagrams (organisation, relation, correlation and dependency diagrams).
- **Verdict**: is the binary that will run byte for byte what the contracts and diagrams re-emit? That is all. Only the contracts and diagrams produce correctness; nothing else does. So the contracts and diagrams are all a person looks at.

## What is different

- **Simple, and strong because it is simple.** Bled holds only the mechanisms for how to write (the form of contracts and diagrams), how to convert (into Bled's binary) and how to check (the judging port). It does not grow by adding rules, lists or layers.
- **The shape comes from your system.** Bled is for anyone, and it changes shape to fit the situation of whoever uses it. What decides the shape is the machine that extracts contracts and diagrams from your system. So extraction is done by machine, all of it correct and stable (the same input always gives the same output).
- **No list of what might exist.** If something is in your system, it is written; if not, it is not. Bled keeps no list of possible things (kinds of entry condition, names of frameworks or libraries, and so on) to support one by one. The content is generated from your system by fixed rules; think of it as a mechanical generative AI.
- **Correctness comes only from the contracts and diagrams.** There is no separate machinery for pass or fail. Consulting the contracts and diagrams completes the check.
- **Bled owns everything.** It stands on the shoulders of giants: the substance of C, Rust, CPython and others (their code and know-how) is inherited by translating it, with Bled's translating compiler, into Bled's own form. Outside things are sources to take in, not ground to stand on.

## Where it is heading

The aim is for Bled to become a foundation of IT: adopt Bled alone and build anything that runs on today's internet (the server side, wearables, games, applications, hard-wearing systems such as finance, IoT) safely, optimally, fast and easily. The yardstick is not other languages but the point, on today's computer design (von Neumann machines, today's OS and networks), beyond which nothing more can be cut in principle. Whoever uses it should be able to use it without thinking, and basically not have to worry about memory, speed, correctness, unintended behaviour or security. More under [Where Bled is going](#where-bled-is-going).

## The aim, and where it is today

The claim should not run ahead of the evidence. The four sections above describe the aim. Version 0.0.1 does not reach it yet:

| | The aim | Today (version 0.0.1) |
|---|---|---|
| Where correctness comes from | Only the contracts and diagrams. The verdict is given by a judging port written in Bled's binary | The verdict that leads to an approval signature is still given by check rules written by hand in Python. Being rebuilt toward the judging port ([open issues](#known-open-issues-not-hidden)) |
| Lists | None | Lists of possible things remain in the contract form, the checks, the runtime and the DB defence. Removing them is in progress |
| Extraction | From your system, by machine, all of it correct | Taking in existing code and running it exists (125 of the 163 rows of a Python library test give the original's result). Drawing contracts and diagrams out by machine is being built |
| Owning everything | Tools, binary and database, all in Bled | The tools run on Python 3.12. Taking in existing code goes through WebAssembly. The only database is PostgreSQL 16 |
| Where it runs | Every computer of today's design | Reference runtime on Python 3.12+. Native HTTP runtime on Windows x64 and Linux x86-64 |
| Production | Anyone can use it in production | Research stage. Outside audit not yet done |

## Common questions

**Is this just WebAssembly?**

No. Bled's binary has its own fixed format and is not built on WebAssembly. WebAssembly is read only as one of the source languages to take in, like C or Python. The main runtime is Bled's own, written in machine code. What Bled adds is not a sandbox. It is the check pipeline that decides which binary may run (contracts and diagrams, checks, approval signature) and the database guard.

**How is this different from formal methods such as TLA+ or Coq?**

They aim at different things. Formal methods show, with proofs a person writes, that a model or code has a property. Bled writes no proofs. It gathers correctness in one place, the contracts and diagrams; a machine makes the binary from them, and if one byte differs, nothing runs. A machine runs the checks every time. So the software behaves as the contracts and diagrams say, without depending on code review or on the code being correct. Bled's guarantee is this check pipeline and the approval signature, not a proof.

**Why a binary? Why not generate Python or Go that people can read?**

So that the only thing that runs is what a machine made from the contracts and diagrams. That an operation program cannot send a database query its contract does not list becomes a property of the binary's format and of the checks, not the result of a review. People look at the contracts and diagrams, not at the code.

**Does an approval-signed binary mean the binary is correct?**

It is the binary the contracts and diagrams describe. The approval signature marks that the binary was made from the contracts and diagrams by machine and passed every check in the check pipeline. Whether the contracts and diagrams are what you want is for people to look at and sign. That one place, the contracts and diagrams, is where Bled gathers correctness.

**Can I move my Python or Go backend to it?**

The parts for moving it already run. Their accuracy today is below; raising it is where most of the work is now.

- Taking in existing code as it is: the bodies of C and CPython 3.12.10 are turned into a Bled executable by fixed rules. Of the 163 rows of a Python library test, 125 give the same result as the original.
- The translating compiler into Bled's own form: 8 of the same 163 rows give the original's result.
- Copy and compare, end to end (copy, compare, switch over): all 4 operations pass.
- Condition expressions from 82 languages, Go included, are taken in and give the same results as the original implementations.

Drawing the contracts and diagrams out of an existing system by machine is what we are building now. When moving, defects found in the original are not carried over; what was fixed is kept as a declared difference. The original system keeps running until what was moved passes the comparison.

**Who made it, and how?**

The vision, the design, the criteria and the decisions are all the authors'. AI helped with implementing the design the authors decided, and with checking, experiments and measurement. Most of the code and the first drafts of the documents were written by AI agents, each role in a separate context: the re-verifier was Claude Fable 5.2, and the implementers, attackers and reviewers were Claude Opus 5.5 and Claude Sonnet 5.5 agents (models by Anthropic). All roles were played by models of one family, which is a limit of the evidence. The authors take responsibility for the content.

**May I use it, redistribute it, or use it commercially?**

Yes, under the Apache License 2.0, as it is or changed, commercial use included. The one condition: say that it comes from us. Ship LICENSE and NOTICE with every copy, and carry the NOTICE line “Based on Bled (https://github.com/kakizawa-k/bled) by Blendix Inc. M&K.”

**Is there a paper?**

A technical report is in preparation. Until then, cite this repository as given in CITATION.cff.

## Try the bundled examples

```sh
python -m bled demo --no-db --clean
python -m bled demo --example tickets --no-db --clean
```

The examples cover 6 and 14 operations. They check the contracts, steps and four diagrams,
build and sign a store with a one-use key, verify the whole store and change a byte in a copy.
The check must reject that copy with code 33. The reference runtime then handles 18 or 56 requests
using local fixtures. Look for `differing: 0` and `result: OK`.

The trial signature shows the path through the checks. For approval with a trusted key,
follow the [tutorial](docs/tutorial.md). A working demo does not establish production readiness.

`python -m bled doctor` reports optional tools. `python -m bled demo --clean` also exercises a
disposable PostgreSQL database if `initdb`, `pg_ctl` and `psql` are available. The [quickstart](docs/quickstart.md)
explains how to try local HTTP, request a particular PostgreSQL installation and inspect the results.

![From a contract to a running binary, and the DB defence](docs/figures/chain.svg)

## Words used on this page

Each English word below is the one fixed for the Japanese word in brackets (see [`README.ja.md`](README.ja.md)). Command and file names (`flow`, `seal` and so on) are names in the code and stay as they are.

- **contract** (契約): a JSON file that describes one operation: inputs and their checks, branches, which DB queries are called and in what order, and the response.
- **whole-system contract** (全体契約): the one contract for the whole system (roles, outside parties, what data may be sent where).
- **whole-system diagrams** (全体図): the four diagrams of the whole system (organisation, relation, correlation, dependency). "The diagrams" always means these four.
- **processing steps** (処理手順): the order of checks, branches, DB queries and response building inside one operation. They are **part of the contract**, not a diagram (the file format is JSON; the command is `flow`).
- **operation program** (操作プログラム): the small binary that runs one operation. It cannot send SQL; it can only call, by number, the DB queries its contract lists.
- **generator** (生成器): the tool that makes operation programs from contracts.
- **reference runtime** (基準実行系): the runtime written in Python that the others are compared against.
- **check pipeline** (検査工程): the sequence of checks over contracts, processing steps, whole-system diagrams, re-emission comparison and signing.
- **approval signature** (承認署名): an Ed25519 signature over the whole set of checked binaries. The runtime checks it before it loads anything.
- **approved bundle** (承認一式): the set of operation programs shipped with an approval signature.
- **minimum version** (最低版数): the line below which no bundle is run.
- **DB query** (DB 問い合わせ): an SQL statement (read or write) declared in a contract.
- **entry condition** (入場条件): the checks before an operation is let through (signed in, matching role, and so on).
- **user pass** (利用者証): a signed token that carries the user's identity and company.
- **DB defence** / **defence rules** (DB 防御・防御規則): the mechanism on the database side that refuses reads and writes no contract allows, and its rules (roles without table rights, signed user passes, row policies, a check at commit). "Defence rules removed" means a copy with those rules taken out, used to show that the attacks are real.
- **function group** (機能群): a group of functions; the unit of the organisation diagram.
- **re-verifier** (再検証役): the role that re-runs every number separately from the implementers that built the component (with random seeds the implementers never saw).
- **implementer / attacker / reviewer** (実装役・攻撃役・査読役): the names of the working roles.
- **†**: a number only the implementer reported; the re-verifier has not re-run it. Numbers without † were re-run by the re-verifier.

## What is checked, and what is not yet

These historical measurements refer to the 2026-11-29 export unless a row gives another date or is marked †. The current tree has changed since then. See [how to run the checks locally](docs/quickstart.md).

| What | Result |
|---|---|
| A binary is exactly what its contract (including its processing steps) produces | 23 operations, 35,429 rewrites of every value of their contracts and processing steps, each entered next to the **original** binary: **0 passed**. Without this check: 1,991 pass. This measures a source changed while its binary is kept; the next row measures a changed source whose binary is emitted again |
| Two places that say the same thing agree | The same rewrites, each with its binary emitted again from the rewritten source (what a developer does), through the check pipeline and the whole-system diagram check that signing runs (`repro/consistent_rewrites.py`). Until 2026-11-29 **eight kinds of contradiction passed and could be signed**: the roles of the entry condition, of a write DB query and inside its statement; the declared output and the value the success end returns (a closed output could return the user's email); the select names, `cols` and the column the processing steps read; the name read from a write result; a statement that does not parse; `built`; the audit of an entry-condition branch; the DB query numbers. Each is now refused (`tests/test_role_consistency.py`, `tests/test_contract_figure_consistency.py`, and the DB defence's check for statements). 2,499 of 35,429 still pass; read shape by shape, they are values written in one place only, reorderings, widenings, labels nothing reads, statements the database check refuses, and one open issue (`after`, below). **These were closed by adding rules, not by structure**: see Known open issues |
| Contracts and diagrams say the same thing | The operation contracts and one whole-system contract must re-emit the four whole-system diagrams exactly, or no approved bundle is built and nothing is signed. Of 971 and 1,206 rewrites of diagram values in the two samples, the only ones that reach the approval signature are annotations (56 and 66) and pure reorderings (15 and 20): **0 others** (before this check, 153 and 172 reached it). Of 361 rewrites of the two whole-system contracts with the diagrams left alone, 351 are refused and 10 are reorderings that re-emit the same diagrams: 0 pass while the diagrams differ |
| Breaking the pipeline around the core | 300 duplicate-contract attacks and 255 overlapping-route attacks: 0 reached a wrong operation program or the approval signature. A role check written by the contract is emitted by the generator in front of each DB query call: 944 runs over 236 binaries, 0 calls by a role the contract does not list |
| Package self-test (`python -m bled selftest`) | PASS 17, FAIL 0, with and without the optional `cryptography`. Each of the 21 registered gates has a fault that only it stops; hiding any one turns the self-test red. 170 unit tests that need no database pass (30 skipped); 23 DB defence tests pass against PostgreSQL 16 |
| DB defence (fresh PostgreSQL 16) | 267 attack kinds, twice in a row: **0 got through**, 0 broken. With the privilege defence rules removed, 84 get through. 32 of 32 seeded faulty versions found (these on 2026-11-29 morning, commit b6d31f6d, the same defence SQL). The check now also prepares every DB query and refuses one that does not parse. Demos with the database: notes, 248 attacks, 0 got through; tickets, 60 requests (14 of 14 successes, 29 of 29 refusals), 0 reached another tenant's rows |
| Reading processing steps as Python and back (`python -m bled.decompile`) | 20 sample processing steps: steps to Python to the same steps. `run` goes through the generator and the reference runtime (no second interpreter). The [64-case reproduction](docs/decompile_forms.md) read back 64 forms, ran 55 emitted binaries and wrote all 55 via `bled emit` |
| Importing existing code (C and the CPython 3.12.10 interpreter; today by the path that takes WebAssembly as the source language) | All 188 instruction kinds on 294,908 edge-value inputs: 0 mismatches (`repro/wasm_entry_ops.py` runs this from the repository alone). The interpreter runs as one executable with no Python at run time; 45 Python expressions give the same 3,342 bytes of output as a WebAssembly runtime. A library test of 163 rows: 125 give the original's result.<br>**Speed (the only place in this README where speed numbers are written)**: the slowest row takes 1.3 s on this export against 0.26 s for the original CPython (about 5 times slower); with version 28 of the machine-code generator (merged 2026-11-29) it takes about 0.7 s† (one Windows x64 machine). Real Rust applications run 2 to 3 times slower than optimised Rust |

### Known open issues (not hidden)

- **Correctness still rests on code.** The verdict that leads to an approval signature is made by hand-written rules (42 in the contract check, 33 in the processing-steps check) and depends on the generator, the reference runtime and the DB defence's SQL being right. The eight kinds of contradiction found on 2026-11-29 were missing rules, and they were closed by adding rules. That is not the design: only the contracts and diagrams produce correctness, and the verdict is only whether the binary is byte for byte what the contracts and diagrams (and a person's signature on them) re-emit, given by Bled's own judging port written in Bled's binary. Any other place that produced correctness would be a mistake. Being changed toward that: (1) every value written in one place, the others made from it, so that a contradiction cannot be written; (2) the verdict = emit everything again from the contracts and diagrams and compare bytes; (3) that small core written twice, independently, both of which must agree; (4) the binary turned back into contract and processing steps and compared by a reviewer that shares no code with the generator.
- **Call order (`after`).** Taking an `after` out of a contract is admitted; it only weakens the database's defence rules (a broken operation program could then skip the read before a write). The order is also said by the branch's `must` and by the processing steps.
- **Machine-code generator.** This release carries version 28 of the generator (merged 2026-11-29). Its speed and its own acceptance runs are the implementer's† and have not been re-run by the re-verifier on this export; the instruction comparison above (294,908 inputs) was. Speed numbers: the "Importing existing code" row above.
- **Attack rounds.** Four rounds of attack by separately prompted attackers found 38 problems. They are being closed by root cause rather than one at a time; a technical report with the full list and counts is in preparation.
- **Contracts and diagrams.** A diagram says which function group reads or writes which table, not which DB query does: of 158 rewrites of the diagram-facing fields of operation contracts, 115 are refused and 43 pass because the re-emitted diagrams are identical (each takes a table out of one DB query while another DB query of the same function group still touches it). The whole-system contract lives in a provisional place (each project's `figures/world.json`; in the sample, `examples/notes/figures/world.json`), has no schema file or error codes of its own yet. Use `bled figures emit` to regenerate the four diagrams and review the diff.
- **DB defence.** It detects changes made by an administrator (settings, grants, replaced built-in functions) and closes the entry; it does not prevent them. The keys of an audit row's free-form field are not bound yet. Details and the remaining hand-written lists: [`docs/guard.md`](docs/guard.md).
- 10 of the 21 registered gates still match forms or lists instead of comparing with a re-emission.
- **Platforms.** The native HTTP runtime targets Windows x64 and Linux x86-64. ARM and macOS can use the reference runtime. The single-executable translation path has separate requirements.
- **Independent checks.** Local tests can be run offline. Earlier runs and outstanding limits are recorded in [status](docs/status.md).
- Part of the comments in the source are in Japanese. What the tools print to a user is English or Japanese, chosen with `BLED_LANG`.
- Exception instructions are not converted yet; threads are not accepted by the common entry.

Full dated list: [`docs/status.md`](docs/status.md). Questions: [`docs/faq.md`](docs/faq.md). Reproducing the numbers: [`docs/reproduce.md`](docs/reproduce.md) and `repro/`.

## Where it stands, and where help is wanted

The foundation works: contracts and diagrams as the source of truth, binaries admitted only if the source re-emits them byte for byte, a store under approval signatures, the DB defence, and existing C code (CPython included) imported by rule-based translation. What is not done is mostly optimisation and breadth. We would like help with it.

- **Speed.** On our slowest test row the translated CPython is still slower than the original (numbers: the "Importing existing code" row above). Two acceptance checks of the machine-code generator are still open (see [`docs/status.md`](docs/status.md)).
- **Whole existing backends.** Translated code has no threads, processes or sockets yet, and native extensions written in Rust pass only in part.
- **The generator** refused 9 of the 64 published probes. See the [form-by-form results](docs/decompile_forms.md).
- **Other machines.** The performance measurements come from one Windows x64 machine. Comparable measurements on Linux and macOS are still open.
- **Breaking it.** A technical report that lists every break found so far, with its count, is in preparation; until it is out, [`docs/status.md`](docs/status.md) says what is open. A new break is the most useful contribution; [`SECURITY.md`](SECURITY.md) says how to report one.
- **A baseline, and people.** Nobody has measured yet whether contracts and diagrams are easier to review than code, or compared the same operations written in a conventional language behind the same DB defence.

Start with [`docs/status.md`](docs/status.md) (what is open, with causes) and [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Where Bled is going

The aim is that by adopting Bled alone, everything that runs on today's internet (the server side, wearables, games, applications, hardened systems such as finance, IoT) can be built safely, optimally, fast and easily to write, so that Bled becomes a foundation for IT. It uses the power of AI as well.

The yardstick is not a comparison with other languages. It is the point where nothing more can be cut, in principle, on today's computers (the von Neumann design, today's operating systems and networks). Instead of new chips, it pushes the optimisation of what already exists all the way into the operating system, the network, memory and the CPU. People should be able to use it without thinking about it, and basically not worry about memory, speed, correctness, unintended behaviour or security. "A super-efficient Python" is one example, not the goal. The scope is everything.

Why we think it can get there:

1. Because correctness is fixed in the contracts and diagrams, a machine can rearrange the implementation as boldly as it likes and still check it against them. The brakes on optimisation come off, and safety and extreme optimisation hold together.
2. Pass or fail is measured as the distance from the lower bound of that job on that machine (instructions, memory traffic, waiting time, power).
3. The whole-system diagrams are also an input to optimisation across layers.
4. Contracts also carry resources and time (meeting deadlines, fitting, battery).
5. People do not tune it, so every choice is made by the machine.
6. Importing existing code together with its interpreter is only a bridge; the real path is translating it into Bled's own code.

Bled owns everything itself. It inherits the substance (code and know-how) of C, Rust, CPython and others, and takes it in by translating it into Bled's own form with Bled's translation compiler. Outside things are sources to take in, not ground to stand on.

- Bled's binary has its own fixed format and is not built on WebAssembly. WebAssembly is read only as one of the source languages to take in, like C or Python. Importing C and CPython moves to the path that translates source straight into Bled's binary.
- The database is not fixed to PostgreSQL; PostgreSQL is one of today's targets. First, Bled gets its own query language, translated into the dialect of each database (PostgreSQL, MySQL and others), with Bled filling in where a database falls short. Later, the database that holds the data is also built in Bled.
- The tools do not lean on Python either. Python is scaffolding until Bled can rebuild itself.

This is a direction, not a description of this repository. The table says what exists now and what comes next.

| Area | Now, in this repository | Next |
|---|---|---|
| Web backends (HTTP operations) | contracts, processing steps, generator, store under approval signatures, DB defence (today's target is PostgreSQL), two examples | move one real product end to end, with all of its operations and scheduled jobs; Bled's query language and its translation into each database's dialect |
| Importing existing code | C and CPython 3.12 by the path that takes WebAssembly as the source language (188 instruction kinds on 294,908 inputs, 0 mismatches); 82 source formats read and run on small functions (layers 1 to 3) | source translated straight into Bled's binary by the translation compiler; third-party Python packages with native parts; threads, sockets and database drivers in translated code |
| Translating between languages | Rust and C functions emitted as standalone Python and JavaScript, checked against the originals (layer 4 example) | whole modules, with their state and errors |
| Speed | machine code for Windows x64; numbers: the "Importing existing code" row of the table above | the line for replacing something: 0 operations slower than the original; beyond that, measured as the distance from the lower bound of that job on that machine |
| Platforms | Native HTTP on Windows x64 and Linux x86-64. Reference runtime on Python 3.12+ | Wider machine coverage and native ARM support |
| Infrastructure, devices and protocols | none yet | operating-system services, network protocols, wearables and IoT, each with contracts for time, memory, faults and battery |
| AI workloads | none in this repository | models and their inputs and outputs under the same contracts and approval signature |

### What we check before claiming each step

- **Correctness.** Pass or fail must be decided only by comparing the bytes of the binary with what the contracts and diagrams re-emit, without depending on hand-written checking rules. This is in progress. See Known open issues.
- **Same behaviour for a real product.** The moved product, touched the same way as the original, gives the same results on recorded requests.
- **Speed.** It is measured on Linux and Windows against the code it replaces, with the same inputs, and no operation may be slower than the original.
- **Outside review.** Pass an independent audit or a public reward for breaks.
- **Cost of writing.** We measure how long a contract takes to write and to review, against the code review of the same change.
- **Each new area.** Its own failures (real time, memory limits, hardware faults) are written as contracts before code.

## Which commands run where

| Command | Windows x64 | Linux x86-64 | macOS |
|---|---|---|---|
| `new --run`, `build`, `run`, `demo --no-db` and the Python checks | yes | yes | Python path, current version untested here |
| `dev up` and the native HTTP runtime | x64 | x86-64 (tested under WSL)† | unavailable |
| `guard`, `demo` with a database | yes (PostgreSQL 16) | not re-run | not tried |

## What Bled is

1. **The source of truth is the contracts and diagrams, not code.** Only they produce correctness. Identifiers are assigned by machine. `docs/concept.md`.
2. **The body of an operation is an operation program**: a binary made by machine from its contract, which can only call the DB queries its contract declares, whoever wrote the code. `docs/architecture.md`.
3. **Only binaries that match their contracts and diagrams run**: the check pipeline ends in an approval signature that the runtime verifies in machine code. `docs/guarantee.md`.
4. **The DB defence** also refuses, inside today's target database (PostgreSQL), reads and writes no contract allows: no table privileges for the operation program's role, a signed user pass verified inside the database, row-level tenant policies, a commit-time check against audit records. `docs/guard.md`.
5. **Translation compiling and decompiling** take in the substance of existing code by translating it into Bled's own form; a ported version is accepted only when it behaves the same on the same inputs. `docs/translate.md`, `docs/inherit.md`, `docs/decompile.md`.
6. **Measurement rules**: lines are fixed before results, the implementer's own checks are not trusted, checks are tested with planted faults. `docs/measurement_rules.md`.

The shape of the guarantee:

- A bundle without an approval signature is never started.
- Branches the tests did not touch are marked as not checked.
- "Guarantee" here means the check pipeline and the signature; it is not a proof.
- The signature scheme is Ed25519 (a public standard).
- The minimum version is held in two places: inside the signature and inside the executable.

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

The main documents have a Japanese counterpart (`*.ja.md`); the English files are primary. `CONTRIBUTING.md`, `SECURITY.md` and the READMEs under `examples/` and `bled/wasm_entry/PROFILE.md` are English only. Some documents under `docs/` still use the earlier words (mouth, seal, flow and so on).

## How to cite and credit

- **Using or redistributing the software** (as it is, or changed; commercial use included): allowed under the Apache License 2.0 without asking us, as long as the conditions are kept: ship `LICENSE` and `NOTICE` with every copy and every work derived from it, do not remove the credit, and state in each file you changed that you changed it. `NOTICE` carries the line "Based on Bled by Blendix Inc. M&K", and section 4 (d) of the license requires that its attribution notices be carried along (in a NOTICE file, in the documentation, or wherever the derived work shows third-party notices). Distributing without keeping the conditions is a license violation, and we will stop it.
- **Patents**: we charge nothing, but we keep our rights. The patent grant of Apache-2.0 comes with Bled's code; it does not reach someone who builds the same mechanism without using Bled's code, or someone who sues over Bled with a patent.
- **Mentioning it in a paper or an article**: cite this repository, as given in [`CITATION.cff`](CITATION.cff). A technical report (Shunichi Matsuda and Keigo Kakizawa, "Admitting Only Re-Emittable Binaries: Contracts and Whole-System Diagrams as the Single Source of Truth, So That No Code Needs Review") is in preparation; when it is published, `CITATION.cff` will point to it.
- **The technical report**, when it is published, will be under a different license from the software, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): reuse with credit.

## How it was made

The vision, the design, the criteria and the decisions are all the authors'. AI helped with implementing the design the authors decided, and with checking, experiments and measurement. Most of the code was written by AI agents, and so were the first drafts of these documents. The agents worked each role in a separate context: the re-verifier that re-ran the numbers was Claude Fable 5.2, and the implementers, attackers and reviewers were Claude Opus 5.5 and Claude Sonnet 5.5 agents (models by Anthropic). All of these roles were played by models of one family, which is a limit of the evidence; a technical report, in preparation, says so and describes the method. The authors take responsibility for the content.

## License and contact

Apache License 2.0: see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Security reports: [`SECURITY.md`](SECURITY.md). Contact: info@blendix.net. Repository: https://github.com/kakizawa-k/bled. People who contributed: [`CONTRIBUTORS.md`](CONTRIBUTORS.md).

Made by: Blendix Inc. M&K. Company: https://blendix.net. GitHub: https://github.com/kakizawa-k and https://github.com/msblendix.

---

<a id="japanese"></a>

# Bled (日本語)

**Bled は、誰が書いた code でも、code の検査や正しさに依存せずに正しく動く software を作る為の言語です。正しさは契約と図の 1 か所に集め、そこを人と AI で作り、人が管理します。code と binary はそこから機械が作り、1 byte でも違えば動きません。だから見るのは契約と図だけです。**

版 0.0.1・研究の段階・Apache License 2.0・Python 3.12 以降・標準ライブラリのみ。紹介の頁 (日本語 / English / 中文): https://kakizawa-k.github.io/bled/ 。English は上: [English](#bled)。

### 最初のリクエストを実行する

```sh
git clone https://github.com/kakizawa-k/bled.git
cd bled
python -m bled new ../shop --run
```

環境に合わせて `python3` または `py -3.12` を使えます。新しいディレクトリか空のディレクトリを指定してください。
`status: 200` と 2 件のデータが返ります。`../shop/dev.db.json` を編集したら `python -m bled run ../shop` で再実行できます。
クローン後はパッケージのインストール、DB、アカウント、ネットワーク接続のいずれも不要です。

[クイックスタート](docs/quickstart.ja.md) · [操作の追加](docs/tutorial.ja.md) · [検査の範囲](docs/guarantee.ja.md) · [コマンド一覧](docs/reference_cli.ja.md)

## なぜ作ったか

自分たちの software の開発で、code の review と試験の詰まりが頻発して、開発が鈍りました。だから、code に依らずに動く物を作ろうと考えました。

人が書いた code でも、AI が書いた code でも、code の正しさに依存せずに正しく動き、code の検査と review が要らなくなる。正しさを 1 か所に集め、そこを管理するだけで、そこから連なる code と software の動きが固定される。固定された所は、検査が要らない。Bled は、その為の言語です。

## どう動くか

```
   契約と図  ──────▶  code と binary  ──────▶  動く
 (人と AI が作り、      (機械が作る)          契約と図から出し直した物と
  人が管理する)                               1 byte でも違えば、動かない
```

- **契約**: 1 つの操作に 1 枚。何を受け、何を確かめ、何を呼び、何を返すかを書きます。system 全体には、全体契約を 1 枚書きます。
- **図**: system 全体の 4 枚の全体図 (組織図・関係図・相関図・依存図) です。
- **合否**: 契約と図から出し直した物と、動かす binary が、byte で同じか。これだけです。正しさを出すのは契約と図だけで、ほかに正しさを出す所はありません。だから、人が見るのは契約と図だけです。

## 何が違うか

- **シンプルなのに強い。** Bled が持つ仕組みは、どう書くか (契約と図の形)・どう変換するか (Bled の binary へ)・どう確かめるか (判定ポート) だけです。決まりや一覧や層を足して、複雑にする方へは進みません。
- **形は、使う人の system から生まれる。** Bled は誰でも使える物で、使う人の状況に合わせて形を変えます。形を決めるのは、使う人の system から契約と図を抽出する機械です。だから抽出は、機械で全部正しく、ぶれずに (同じ入力なら同じ出力) 出します。
- **一覧を持たない。** 在れば書き、無ければ書きません。Bled の側に「在り得る物の一覧」(入場条件の種類・framework や library の名など) を持たず、1 つずつ対応する形にしません。中身は、使う人の system から決まった規則で生成します (たとえるなら、機械的な生成 AI)。
- **正しさは契約と図だけ。** 合否の為の別の仕組みを持ちません。契約と図を参照すれば、検査は終わります。
- **全部を自前で持つ。** 巨人の肩の上に立ち、C・Rust・CPython などの中身 (code と知恵) を、Bled の翻訳コンパイルで Bled 自身の形に訳して受け継ぎます。外の物は取り込む元で、立つ土台ではありません。

## どこへ向かうか

Bled を 1 つ採れば、今のインターネットの上で成り立つ物 (server の側・wearable・ゲーム・application・金融の様な堅い system・IoT) を何から何まで、安全に・最適に・速く・書きやすく作れる、IT の基盤に成る事を目指します。物差しは、他の言語との比べではなく、今の計算機の作り (ノイマン型・今の OS と network) の上で、原理的にこれ以上削れない所です。使う人は考えずに使えて、memory・速さ・正しさ・意図しない動き・security を基本的に心配しなくてよい物にします。詳しくは下の [目指す所](#目指す所)。

## 目指す形と、今

主張を、証拠より先に走らせません。上の 4 節は目指す形です。版 0.0.1 は、まだ次の所に届いていません。

| | 目指す形 | 今 (版 0.0.1) |
|---|---|---|
| 正しさの出どころ | 契約と図だけ。合否は、Bled の binary で書いた判定ポートが出す | 承認署名に至る合否は、まだ Python で手で書いた検査の決まりが出している。判定ポートへ作り直す途中 ([開いている所](#分かっている開いている所-隠さない)) |
| 一覧 | 持たない | 契約の形・検査・実行系・DB 防御の中に、在り得る物の一覧が残っている。無くす形を作っている途中 |
| 抽出 | 使う人の system から、機械で全部正しく | 既存の code を取り込んで動かす所までは在る (Python の library の試験 163 行のうち 125 行が元と同じ結果)。契約と図を機械で起こす所は、作っている途中 |
| 自前 | 道具も binary も DB も、全部 Bled で | 道具は Python 3.12 の上で動く。既存コードの取り込みは WebAssembly を経る道。DB は PostgreSQL 16 だけ |
| 動く所 | 今の計算機の全部 | Python 3.12 以降の基準実行系。機械語の HTTP 実行系は Windows x64 と Linux x86-64 |
| 本番 | 誰でも本番に使える | 研究の段階。外の監査はこれから |

## よくある問い

**WebAssembly と同じ物ですか？**

いいえ。Bled の binary は独自の形に固定し、WebAssembly の上には作りません。WebAssembly は、C や Python と同じく、取り込む元の言葉の 1 つとしてだけ読みます。主の実行系は、機械語で書いた Bled 自身の物です。Bled が足すのは sandbox ではありません。どの binary を動かしてよいかを決める検査工程 (契約と図・検査・承認署名) と、DB 防御です。

**形式手法 (TLA+ や Coq) とは、どう違いますか？**

狙う所が違います。形式手法は、模型や code が性質を満たす事を、人が証明を書いて示します。Bled は証明を書きません。正しさを契約と図の 1 か所に集め、binary はそこから機械が作り、1 byte でも違えば動きません。検査は毎回、機械が流します。だから code の検査や正しさに依存せず、契約と図のとおりに動きます。Bled の保証は、この検査工程と承認署名の事で、証明ではありません。

**なぜ binary なのですか？ 人が読める Python や Go では駄目ですか？**

動く物を、契約と図から機械が作った物だけにする為です。契約に無い DB 問い合わせを操作プログラムが送れない事を、review の結果ではなく、binary の形と検査の性質にします。人が見るのは契約と図で、code ではありません。

**承認署名の在る binary は、正しい binary ですか？**

契約と図のとおりの binary です。承認署名は、binary が契約と図から機械で作られ、検査工程を全部通った印です。契約と図が望みどおりかは、人が見て署名します。Bled が正しさを集めるのは、その契約と図の 1 か所です。

**今の Python や Go の backend を、移せますか？**

移すための部品は動いています。今の精度は次のとおりで、ここを上げるのが、今一番力を入れている所です。

- 既存の code をそのまま取り込む道: C と CPython 3.12.10 の本体を、決まった規則で Bled の実行 file に変えます。Python の library の試験 163 行のうち、125 行が元と同じ結果です。
- Bled の形に訳す翻訳の compile: 同じ 163 行のうち、8 行が元と同じ結果です。
- 写して比べる道: 写す・比べる・切り替えるを端から端まで流し、4 操作の全部が通ります。
- Go を含む 82 の言語の条件式を取り込み、元の処理系と同じ結果です。

既存の system から契約と図を機械で起こす所は、今作っています。移す時は、元の不具合を持ち込まず、直した所は申告した差として残します。元の system は、移した物が比べを通るまで動かし続けます。

**誰が、どう作りましたか？**

構想・設計・基準・判断は、全部、著者が行いました。AI は、著者が決めた設計の実装と、確かめ・実験・測りを手伝いました。code の大半と文書の最初の下書きは AI の担当が書き、役ごとに別の文脈で動きました: 再検証役は Claude Fable 5.2、実装役・攻撃役・査読役は Claude Opus 5.5 と Claude Sonnet 5.5 の agent です (Anthropic の模型)。全部が同じ系統の模型で、これは証拠の限りです。内容の責任は、著者が負います。

**使ったり、配ったり、商用で使えますか？**

はい。Apache License 2.0 の下で、そのままでも変えても、商用も含めて使えます。条件は 1 つ: 私たちの物から来ている、と書く事。LICENSE と NOTICE を一緒に配り、NOTICE の 1 行「Based on Bled (https://github.com/kakizawa-k/bled) by Blendix Inc. M&K.」を運んでください。

**論文は在りますか？**

技術報告を準備中です。それまでは、この repository を CITATION.cff の形で引いてください。

## 同梱サンプルを試す

```sh
python -m bled demo --no-db --clean
python -m bled demo --example tickets --no-db --clean
```

6 操作と 14 操作のサンプルです。契約、手順、全体の図 4 枚を検査して store を組み、その場限りの鍵で署名して全体を確認します。
コピーの 1 バイトを変えて、検査がコード 33 で拒否することを確かめます。続いて模擬データで 18 件または 56 件の要求を実行します。
`differing: 0` と `result: OK` が目印です。

試用の署名では、検査から実行までを体験できます。信頼する鍵で承認する方法は[チュートリアル](docs/tutorial.ja.md)にあります。
デモだけで本番運用の可否は判断できません。

`python -m bled doctor` で任意のツールを確認できます。`initdb`、`pg_ctl`、`psql` があれば、
`python -m bled demo --clean` で使い捨ての PostgreSQL も試せます。ローカル HTTP、PostgreSQL の指定方法、結果の読み方は
[クイックスタート](docs/quickstart.ja.md)にあります。

![契約から動く binary まで、と DB 防御](docs/figures/chain.svg)

## この頁の語

日本語の語と、English README で使う語の対です。命令と file の名前 (`flow`・`seal` など) は code の名前なので、そのままです。

- **契約** (contract): 1 つの操作を書く JSON。入力とその確かめ・分岐・呼ぶ DB 問い合わせとその順・応答。
- **全体契約** (whole-system contract): system 全体に 1 枚の契約 (役・外の相手・送ってよい data など)。
- **全体図** (whole-system diagrams): system 全体の 4 枚の図 (組織図・関係図・相関図・依存図)。「図」と言えば、この 4 枚です。
- **処理手順** (processing steps): 1 つの操作の中の、検査・分岐・DB 問い合わせ・応答の組み立ての順。**契約の中身**で、図ではありません (file の形は JSON・命令の名は `flow`)。
- **操作プログラム** (operation program): 1 つの操作を動かす小さな binary。SQL を送れない。契約に在る DB 問い合わせを、番号で呼ぶだけ。
- **生成器** (generator): 契約から操作プログラムを作る道具。
- **基準実行系** (reference runtime): Python で書いた、比べの基準にする実行系。
- **検査工程** (check pipeline): 契約・処理手順・全体図・出し直しの比べ・署名までの、検査の並び。
- **承認署名** (approval signature): 検査を通った一式の全体への、Ed25519 の署名。実行系は、何かを読む前に、これを確かめる。
- **承認一式** (approved bundle): 承認署名を付けて配る、操作プログラムの一式。
- **最低版数** (minimum version): これより古い版の一式は動かさない、という線。
- **DB 問い合わせ** (DB query): 契約に宣言した SQL (読む・書く)。
- **入場条件** (entry condition): 操作を通す前の確かめ (login しているか・役が合うか など)。
- **利用者証** (user pass): 署名付きで利用者の身元と会社を運ぶ物。
- **DB 防御** / **防御規則** (DB defence / defence rules): DB の側で、契約に無い読み書きを断る仕組みと、その規則 (表の権利の無い役・署名した利用者証・行の policy・確定の時の検査)。「防御規則を外す」= その規則を抜いた写し。攻めが本物である事を見せる為に使う。
- **機能群** (function group): 機能のまとまり。組織図の単位。
- **再検証役** (re-verifier): 部品を作った実装役とは別に、全部の数を流し直す担当 (実装役が見ていない乱数の種で)。
- **実装役・攻撃役・査読役** (implementer / attacker / reviewer): 担当の役の名。
- **†**: 実装役だけが出した数で、再検証役が流し直していない物。† の無い数は、再検証役が流し直した物。

## 何が確かめて在って、何がまだか

以下は、別の日付の記載や † 印があるものを除き、2026-11-29 時点の書き出しで再検証した過去の測定値です。現在の実装にはその後の変更があります。[手元での確認手順](docs/quickstart.ja.md)も参照してください。

| 何 | 結果 |
|---|---|
| binary が、契約 (処理手順を含む) から出る物と同じ | 23 操作の、契約と処理手順の全部の値の書き換え 35,429 件を、1 件ずつ**元の** binary と一緒に入れて: **通った 0**。この検査を外すと 1,991 件が通る。これは、binary を据え置いて元を変えた物の測り。元を変えて binary を出し直した物は、次の行 |
| 同じ事を 2 か所で言う所が、食い違わない | 同じ書き換えを、書き換えた物から binary を出し直して (開発者がする事)、検査工程と、署名の前に流れる全体図の検査に通す (`repro/consistent_rewrites.py`)。2026-11-29 まで、**食い違いが 8 種、承認署名まで通っていた**: 入場条件・書く DB 問い合わせ・その文の中の役 / 宣言した応答の形と、成功の終わりが返す値 (閉じた形の応答が、利用者の email を返せた) / select の名前・`cols`・処理手順が読む列 / 書く DB 問い合わせの結果から読む名前 / 文として成り立たない SQL / `built` / 入場条件の分岐の監査 / DB 問い合わせの番号。どれも今は断る (`tests/test_role_consistency.py`・`tests/test_contract_figure_consistency.py`・SQL は DB 防御の確かめ)。35,429 件のうち 2,499 件が今も通る。形ごとに読むと、1 か所だけに書く値・並びの入れ替え・広げる方の変更・どこも読まない札・DB の確かめが断る SQL と、開いている所 1 つ (下の `after`)。**これは決まりを足して閉じた物で、構造で閉じた物ではない**: 下の「開いている所」を見る |
| 契約と図が、同じ事を言っている | 操作の契約と、全体契約 1 枚から、全体図 4 枚を出し直して、置かれた図と丁度同じでなければ、承認一式も承認署名も作らない。見本 2 つの、図の値の書き換え 971 件・1,206 件のうち、承認署名まで通るのは、注記 (56 件・66 件) と、並びだけが違う物 (15 件・20 件) だけ: **それ以外 0** (この検査の前は、153 件・172 件が通った)。図を変えずに、全体契約 2 つを書き換えた 361 件: 断った 351・出し直した図が元と同じに成る並びの入れ替え 10・図が違うのに通った 0 |
| 核の周りの破り | 契約の複製の攻め 300 件・重なる経路の攻め 255 件: 違う操作プログラムに届いた / 承認署名まで通った 0。契約に書いた役の確かめを、DB 問い合わせを呼ぶ手前に生成器が出す: binary 236 個で 944 回流して、契約に無い役で呼ばれた 0 |
| package の自己検査 (`python -m bled selftest`) | PASS 17・FAIL 0 (任意の `cryptography` の有る形と無い形の両方)。登録した関門 21 個の、どれにも、その関門だけが止める誤りが在り、1 つを見えなくすると、自己検査が赤に成る。DB の要らない試験 170 本が通る (30 本は飛ばす)。PostgreSQL 16 に当てる DB 防御の試験 23 本が通る |
| DB 防御 (まっさらの PostgreSQL 16) | 攻め 267 種を、続けて 2 回: **通った 0**・崩れ 0。権限の防御規則を外すと 84 が通る。誤りを入れた版 32 個を 32 個とも見つける (ここまでは 2026-11-29 朝・commit b6d31f6d。DB 防御の SQL は同じ)。確かめは、全部の DB 問い合わせを組み立ててみて、成り立たない物も断るように成った。DB つきの見本: notes は攻め 248 で通った 0。tickets は要求 60 本 (成功 14 / 14・拒否 29 / 29)・ほかの組の行に届いた 0 |
| 処理手順を Python で読み、戻す (`python -m bled.decompile`) | 見本の処理手順 20 個: 処理手順 → Python → 同じ処理手順。`run` は、生成器と基準実行系を通る (2 つ目の解釈系は無い)。[64ケースの再現試験](docs/decompile_forms.ja.md)では64件を逆変換照合し、生成した55件を実行。`bled emit` で同じ55件をファイルに書き出せた |
| 既存コードの取り込み (C と CPython 3.12.10 の本体。今は WebAssembly を取り込む元の言葉にした道) | 命令 188 種の全部を、端の値 294,908 組で比べて、食い違い 0 (`repro/wasm_entry_ops.py` が、この repository だけで流す)。本体が、実行の時に Python の居ない 1 つの実行 file で動き、Python の式 45 個の出力 3,342 byte が、WebAssembly の実行系と同じ。library の試験 163 行のうち、元と同じ結果 125 行。<br>**速さ (この README で速さの数を書くのは、この欄だけ)**: 一番遅い行は、元の CPython の 0.26 秒に対して、この書き出しで 1.3 秒 (約 5 倍遅い)。機械語の生成器の版 28 (2026-11-29 に合流) を入れた後は 約 0.7 秒† (Windows x64 の 1 台)。実の Rust の app は、最適化した Rust の 2〜3 倍遅い |

### 分かっている、開いている所 (隠さない)

- **正しさが、まだ code に寄り掛かっている。** 承認署名に至る判定は、手で書いた決まり (契約の検査 42・処理手順の検査 33) で決まり、生成器・基準実行系・DB 防御の SQL が正しい事に寄り掛かる。2026-11-29 に見付けた食い違い 8 種は、決まりの書き漏れで、決まりを足して閉じた。これは設計の形ではない: 正しさを出すのは契約と図だけで、合否は、契約と図 (と、それへの人の署名) から出し直した物と binary が byte で同じかだけ。それを、Bled の binary で書いた独自の判定ポートが出す。ほかに正しさを出す所が在れば、それは誤り。そこへ作り直している: (1) どの値も 1 か所にだけ書き、残りはそこから出す (食い違いを書けなくする) (2) 判定 = 契約と図から全部を出し直して byte で比べる (3) その小さな核を、別々に 2 回書き、両方が合う事を要る (4) binary を、生成器と code を分けた査読役で、契約と処理手順に逆変換照合して比べる。
- **呼ぶ順 (`after`)。** 契約から `after` を 1 つ消しても通り、DB の防御規則だけが弱まる (壊れた操作プログラムが、書く前の読みを飛ばせる)。順は、分岐の `must` と処理手順も言っている。
- **機械語の生成器。** この版は、生成器の版 28 (2026-11-29 に合流) を含む。その速さと受け入れの流しは実装役の数†で、再検証役はこの書き出しで流し直していない (上の命令の比べ 294,908 組は、流し直した)。速さの数は、上の表の「既存コードの取り込み」の欄に。
- **破りの試み。** 別々に頼んだ攻撃役による破りの試みを 4 回当てて、38 件が見つかった。1 件ずつでなく、根の原因で閉じている途中。全部の一覧と数を載せた技術報告を、準備している。
- **契約と図。** 図は、どの機能群がどの表を読む / 書くかを言い、どの DB 問い合わせが、とは言わない: 操作の契約の、図に写る欄の書き換え 158 件のうち、断った 115・通った 43 (出し直した図が同じ物。どれも、1 つの DB 問い合わせから表を消したが、同じ機能群のほかの DB 問い合わせが、その表に触っている)。全体契約の置き場は仮 (project の `figures/world.json`。見本は `examples/notes/figures/world.json`) で、形の定義の file と専用の誤りの code が、まだ無い。`bled figures emit` で 4 枚を生成し直し、差分を確認できます。
- **DB 防御。** 管理者の側の変更 (設定・付与・組み込みの関数の差し替え) は、見付けて入口を閉じるが、防ぎはしない。監査の行の、自由な欄の key は、まだ縛っていない。詳しくと、手で書いた一覧の残りは [`docs/guard.ja.md`](docs/guard.ja.md)。
- 登録した関門 21 個のうち 10 個は、まだ、出し直しとの比べでなく、形や一覧の照合。
- **動く所。** 機械語の HTTP 実行系の対象は Windows x64 と Linux x86-64 です。ARM や macOS では基準実行系を使えます。単一実行ファイルへの変換には別の要件があります。
- **再検証。** テストは手元でオフライン実行できます。過去の実行結果と制約は[状況の記録](docs/status.ja.md)にあります。
- source の注記の一部は日本語です。利用者に出る文は、`BLED_LANG` で英語 / 日本語を選べます。
- 例外の命令の変換は、まだ無い。thread は、共通の入口が、まだ受けない。

日付つきの全部: [`docs/status.ja.md`](docs/status.ja.md)。問いと答え: [`docs/faq.ja.md`](docs/faq.ja.md)。数を出し直す: [`docs/reproduce.ja.md`](docs/reproduce.ja.md) と `repro/`。

## 今どこまで出来ていて、どこを手伝ってほしいか

土台は動きます: 契約と図を正本にする事・正本から出し直して丁度同じ binary だけを通す事・承認署名をした置き場・DB 防御・既存の C の code (CPython を含む) を、決まった規則の変換で取り込む事。出来ていないのは、主に、最適化と、広さです。そこを、手伝ってほしいです。

- **速さ。** 変換した CPython は、一番遅い試験の行で、まだ元より遅い (数は上の表の「既存コードの取り込み」の欄)。機械語の生成器の受け入れの検査は、2 つが開いています ([`docs/status.ja.md`](docs/status.ja.md) を見る)。
- **既存の backend の全体。** 変換した code は、まだ、thread・process・socket を持ちません。Rust で書かれた拡張は、一部しか通りません。
- **生成器**が拒否したのは公開した64ケースのうち9件です。[形式別の対応表](docs/decompile_forms.ja.md)に入力と結果があります。
- **ほかの機械。** 性能値は Windows x64 の 1 台で測りました。Linux と macOS で同条件の性能測定が残っています。
- **破る事。** 今までに見付かった破れを、全部、数と一緒に載せた技術報告を、準備しています。出るまでは、[`docs/status.ja.md`](docs/status.ja.md) に、開いている所を書いて在ります。新しい破れが、一番役に立つ貢献です。報せ方は [`SECURITY.md`](SECURITY.md) に。
- **比べる相手と、人。** 契約と図が、code より確かめやすいかを、まだ誰も測っていません。同じ操作を、普通の言語で書いて、同じ DB 防御の後ろに置いた物との比べも、まだです。

最初に読む物: [`docs/status.ja.md`](docs/status.ja.md) (開いている所と、その原因) と [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## 目指す所

Bled を 1 つ採れば、今のインターネットの上で成り立つ物 (server の側・wearable・ゲーム・application・金融の様な堅い system・IoT) を何から何まで、安全に・最適に・速く・書きやすく作れる、IT の基盤に成る事を目指します。AI の力も使います。

物差しは、他の言語との比べではありません。今の計算機の作り (ノイマン型・今の OS と network) の上で、原理的にこれ以上削れない所です。新しい chip を作るのではなく、既に在る物の最適化を、OS・network・memory・CPU の中まで突き詰めます。使う人は考えずに使えて、memory・速さ・正しさ・意図しない動き・security を基本的に心配しなくてよい物にします。「超効率化した Python」は一例で、ゴールではありません。範囲は全部です。

なぜ届くと考えるか:

1. 正しさが契約と図に固定されるので、機械は実装をどれだけ大胆に組み替えても、契約と図に当てて確かめられます。最適化の歯止めが外れ、安全と極限の最適化が両立します。
2. 合否は、その仕事・その機械の下限 (命令・memory の行き来・待ち時間・電力) からの距離で測ります。
3. 全体図は、層を跨いだ最適化の入力でもあります。
4. 契約は、資源と時間 (間に合う・収まる・電池) も持ちます。
5. 使う人が調整しないので、選ぶのは全部機械です。
6. 既存コードを解釈系ごと取り込む道は橋渡しに限り、本当の道は Bled 自身の code に訳す道です。

Bled は全部を自前で持ちます。C・Rust・CPython などの中身 (code と知恵) を受け継ぎ、Bled の翻訳コンパイルで Bled 自身の形に訳して取り込みます。外の物は取り込む元で、立つ土台ではありません。

- Bled の binary は独自の形に固定し、WebAssembly の上には作りません。WebAssembly は、C や Python と同じく、取り込む元の言葉の 1 つとしてだけ読みます。C や CPython の取り込みは、source から翻訳コンパイルで直に Bled の binary にする道へ移します。
- DB を PostgreSQL に固定しません。PostgreSQL は今の対応先の 1 つです。まず Bled の問い合わせの言葉を作り、各 DB (PostgreSQL・MySQL など) の方言に訳します (DB が足りない所は Bled の側で埋めます)。先で、data を持つ DB そのものも Bled で作ります。
- 道具も Python に寄りません。Python は、Bled が自分自身を組み直せるまでの足場です。

これは方向で、この repository の説明ではありません。今在る物とこれからを、表に分けます。

| 領域 | 今 (この repository) | これから |
|---|---|---|
| Web の backend (HTTP の操作) | 契約・処理手順・生成器・承認署名をした置き場・DB 防御 (今の対応先は PostgreSQL)・見本 2 つ | 実の製品 1 つを、全部の操作と定期実行ごと、端から端まで移す。Bled の問い合わせの言葉と、各 DB の方言への訳 |
| 既存コードの取り込み | C と CPython 3.12 を、WebAssembly を取り込む元の言葉にした道で (命令 188 種を 294,908 組で比べて食い違い 0)。82 の形式の小さな関数を読んで動かす (層 1〜3) | source から翻訳コンパイルで直に Bled の binary に。native の部品を持つ外の Python の package。訳した code の thread・socket・DB の driver |
| 言語の間で訳す | Rust と C の関数を、単独で動く Python と JavaScript に出し、元と比べる (層 4 の見本) | module 全体を、状態と誤りごと |
| 速さ | Windows x64 の機械語。数は「何が確かめて在って」の表の「既存コードの取り込み」の欄 | 入れ替えの線は、置き換える元より遅くなる操作 0。その先は、その仕事・その機械の下限からの距離で測る |
| 動く所 | 機械語の HTTP は Windows x64 と Linux x86-64。基準実行系は Python 3.12 以降 | 機種を増やした検証、ARM の機械語 |
| 基盤・機器・通信の規格 | まだ無い | OS の service・通信の規格・wearable・IoT。どれも、時間・memory・故障・電池の契約つきで |
| AI の処理 | この repository には無い | model と、その入出力を、同じ契約と承認署名の下に |

### 一段ずつ、言う前に確かめる事

- **正しさ。** 合否が、契約と図から出し直した物と binary の byte の比べだけで決まり、手で書いた確かめの決まりに寄り掛からない事。作り直している途中です。「分かっている、開いている所」を見てください。
- **実の製品で同じ振る舞い。** 移した製品を、元と同じく触ると、記録した要求の全部で同じ結果に成る事。
- **速さ。** 置き換える code と同じ入力で、Linux と Windows で測り、元より遅くなる操作が 0 である事。
- **外からの見直し。** 独立した監査か、破りへの公開の懸賞を通す事。
- **書く手間。** 契約を書いて見直すのに掛かる時間を、同じ変更の code の review と比べて測る事。
- **新しい領域ごとに。** その領域の故障 (実時間・memory の上限・機器の故障) を、code より先に契約として書く事。

## どの命令が、どこで動くか

| 命令 | Windows x64 | Linux x86-64 | macOS |
|---|---|---|---|
| `new --run`・`build`・`run`・`demo --no-db`・Python の検査 | 動く | 動く | Python の経路。今回の版は実機未確認 |
| `dev up` と機械語の HTTP 実行系 | x64 | x86-64 (WSL で実行)† | 対象外 |
| `guard`・DB つきの `demo` | 動く (PostgreSQL 16) | 流し直していない | 試していない |

## Bled とは

1. **正本は、code でなく、契約と図。** 正しさを出すのは契約と図だけ。識別子は機械が振る。`docs/concept.ja.md`。
2. **操作の本体は、操作プログラム。** 契約から機械が作る binary で、契約が宣言した DB 問い合わせしか呼べない。誰が書いた code かに依らない。`docs/architecture.ja.md`。
3. **契約と図に合う binary だけが動く**: 検査工程の終わりに承認署名が在り、実行系が機械語で確かめる。`docs/guarantee.ja.md`。
4. **DB 防御** は、今の対応先の DB (PostgreSQL) の中でも、契約に無い読み書きを断る: 操作プログラムの役に表の権利が無い・署名した利用者証を DB の中で確かめる・組の境は行の policy・確定の時に、状態の変化を監査の記録と比べる。`docs/guard.ja.md`。
5. **翻訳コンパイルと逆コンパイル**で、既存の code の中身を Bled 自身の形に訳して取り込む。移植版は、同じ入力で同じに動く時だけ受ける。`docs/translate.ja.md`・`docs/inherit.ja.md`・`docs/decompile.ja.md`。
6. **測り方の決まり**: 線を結果の前に決める・実装役の確かめを信じない・検査に、わざと誤りを入れて確かめる。`docs/measurement_rules.ja.md`。

保証の形:

- 承認署名の無い承認一式は起こしません。
- 試験で触らなかった分岐は、確かめていないと書き添えます。
- ここで言う「保証」は、検査工程と署名の事で、証明ではありません。
- 署名の方式は Ed25519 (公開の標準の署名) です。
- 最低版数は、署名の中と実行 file の中の 2 か所に持ちます。

## 置き場

| file | 中身 |
|---|---|
| `docs/install.ja.md`・`docs/quickstart.ja.md`・`docs/tutorial.ja.md` | 今日流せる物を、1 段ずつ |
| `docs/concept.ja.md`・`docs/architecture.ja.md`・`docs/guarantee.ja.md`・`docs/guard.ja.md` | 作り |
| `docs/translate.ja.md`・`docs/inherit.ja.md`・`docs/decompile.ja.md`・`docs/whole_figures.ja.md`・`docs/gpu.ja.md` | ほかの道具と測り |
| [元の言語の取り込みと実行結果](docs/layer1-inputs.ja.md) | 82件の入力例、元の処理系とBledの比較結果、再現手順 |
| [レイヤー3の分野別変換表](docs/layer3-matrix.ja.md) | 82入力×82出力の生成と独立した処理系での観測結果 |
| [レイヤー2の任意最適化](docs/layer2-native.ja.md) | 規則の採否と、元処理系・従来版・採用版の82件の実行時間 |
| `docs/reference_*.ja.md` | 欄・段・規則の番号・終了 code・命令の全部 |
| `docs/measurement_rules.ja.md`・`docs/playbook.ja.md`・`docs/for_agents.ja.md` | 数の出し方と確かめ方 |
| `docs/status.ja.md`・`docs/faq.ja.md`・`docs/reproduce.ja.md` | 状態・問い・出し直し |
| `examples/notes/`・`examples/tickets/` | 6 操作と 14 操作の見本 |
| `repro/` | 出し直せる数ごとに 1 本の脚本 |

主な文書には、日本語の対 (`*.ja.md`) が在ります。英語が正本です。`CONTRIBUTING.md`・`SECURITY.md`・`examples/` の下の README・`bled/wasm_entry/PROFILE.md` は、英語だけです。`docs/` の下の文書は、まだ前の語 (口・封・流れ など) で書いて在る所が在ります。

## 引き方と credit

- **この software を使う・配る時** (そのまま、または変えて。商用も含む): Apache License 2.0 の下で、条件を守れば、私たちの許しを取らずにしてよい。条件: 写しと、そこから作った物の全部に `LICENSE` と `NOTICE` を付ける・credit を消さない・変えた file には変えた事を書く。`NOTICE` に「Based on Bled by Blendix Inc. M&K」の 1 行が在り、license の 4 節 (d) が、その帰属の表示を、一緒に運ぶ事 (NOTICE の file・文書・または、作った物が第三者の表示を出す所) を求めています。条件を守らずに配る事は license の違反で、止めます。
- **特許**: 料金は取りませんが、権利は守ります。Apache-2.0 の特許の許しは Bled の code と一緒に付く物で、Bled の code を使わずに同じ仕組みを作った相手と、Bled を特許で訴えた相手には及びません。
- **論文や記事で触れる時**: この repository を引いてください (形は [`CITATION.cff`](CITATION.cff))。技術報告 (Shunichi Matsuda・Keigo Kakizawa、"Admitting Only Re-Emittable Binaries: Contracts and Whole-System Diagrams as the Single Source of Truth, So That No Code Needs Review") は準備中です。出た時に、`CITATION.cff` が、それを指す様にします。
- **技術報告** は、出た時に、software とは別の license、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) にします (credit を書けば、再利用できます)。

## 作り方

構想・設計・基準・判断は、全部、著者が行いました。AI は、著者が決めた設計の実装と、確かめ・実験・測りを手伝いました。code の大半は AI の担当が書き、この文書の最初の下書きも AI の担当が書きました。AI の担当は、役ごとに別の文脈で動きました: 数字を流し直す再検証役は Claude Fable 5.2、実装役・攻撃役・査読役は Claude Opus 5.5 と Claude Sonnet 5.5 の agent です (Anthropic の模型)。これらの役の全部が、同じ系統の模型です。これは、証拠の限りです (準備中の技術報告に、その事と、やり方を書きます)。内容の責任は、著者が負います。

## license と連絡先

Apache License 2.0: [`LICENSE`](LICENSE) と [`NOTICE`](NOTICE) を見てください。穴の報せ: [`SECURITY.md`](SECURITY.md)。連絡先: info@blendix.net。repository: https://github.com/kakizawa-k/bled。貢献した人: [`CONTRIBUTORS.md`](CONTRIBUTORS.md)。

作った者: Blendix Inc. M&K。会社: https://blendix.net 。GitHub: https://github.com/kakizawa-k ・ https://github.com/msblendix 。
