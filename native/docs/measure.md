# Build a local test plan

[日本語](measure.ja.md) · [Getting started](../README.md)

Start with a new copy of public fixtures. Save reports outside the directory. Keep private test groups, keys and deployed stores separate.

```powershell
.\bin\bledc.exe measure init trial --example
.\bin\bledc.exe measure freeze trial
.\bin\bledc.exe measure freeze trial --check
.\bin\bledc.exe measure run trial --seed 1 --out first.json
.\bin\bledc.exe measure run trial --seed 2 --out second.json
.\bin\bledc.exe measure compare first.json second.json
.\bin\bledc.exe measure mutants trial
.\bin\bledc.exe measure selftest
```

This example checks the format and entire contents of `fixture.txt` and tests a stable sort. Two seeds used by the same person still constitute a self-test. The commands always set `independently_verified` to false and do not grant approval. No Python installation is required.

## Criteria and execution

`init` creates `INSTRUCTIONS.md`, `LINES.md`, `notes.md`, `HANDOFF.md`, `checks.json`, `mutations.json` and `fixture.txt` in a new directory. Without `--example`, L1 through L3 are pending and fail. Write the criteria and prerequisites before measuring. Use matching identifiers in the plan.

```json
{
  "version": 1,
  "lines": [
    {"name":"P0","place":"fixture","check":"exists","file":"fixture.txt","require":true},
    {"name":"L1","place":"format","check":"pattern","file":"fixture.txt","value":"^item-[0-9]{3}$"},
    {"name":"L2","place":"content","check":"equal","file":"fixture.txt","value":"item-108\n"},
    {"name":"L3","place":"sort","check":"sort","slow":true}
  ]
}
```

- At most 1,024 checks. Each `name` is unique. Failures are grouped by `place`. Put prerequisites marked `require` first. They are mandatory and a failed prerequisite blocks subsequent passes.
- `exists` needs a regular file. `equal` compares the entire text including line endings. `contains` and `absent` check literal substrings. `pattern` requires a matching line. `sha256` checks all file bytes. `same` compares all bytes with another file named by `other`. `sort` generates 96 values from the seed and checks order, stability and counts. `pending` always fails.
- `--seed` accepts an integer from 0 through 99,999,999, default 1. Only `sort` uses it. `--quick` skips `slow` lines. `--only L1,L2` selects lines by prefix. Both are partial runs. An empty selection cannot succeed.
- Use `/` in relative names. Parent traversal, links and names associated with private files are rejected. The limits are 32 MiB per file, 64 MiB in total and 128 MiB of cumulative file references per test session. Text from plans and fixtures is never executed.

## Records and change detection

`freeze` records sorted relative names, SHA-256 values and a combined digest compatible with the Bled convention, creating a new `FROZEN.json`. There is no clock read. `frozen_at` is `null`. Keep `total` separately and specify `--check --expect VALUE` to detect replacement of the record itself. This relies on a trusted copy of the value. No signature is produced.

Text uses LF after CRLF normalization. Binary data keeps every byte. The default adds `bled blib blexasm blg cmake cpp c hpp h bto blex blx4 wasm bin exe` and `NOTICE LICENSE` to the original `py json sql md txt toml sh`. Specify `--legacy` on both commands to select just the original seven types. Exclusions include `.git __pycache__ .pytest_cache node_modules`. Unlisted types are outside the comparison.

`compare` reads standard original records or native ones. It checks verdicts and missing identifiers without printing messages or the actual seeds. Differences, equal seeds or partial results yield exit 1. Invalid data, inconsistent totals or duplicate identifiers yield exit 2. Two reports may agree on the same failures. In that case `no_failures` is false.

`mutants` reads `file` and applies `rules` from `mutations.json`. A rule is `[name, old, new]`. Exactly one occurrence changes in memory per trial. The limits are a 1 MiB public fixture, 128 rules and 1,024 variants. The unchanged fixture must pass. Missed changes appear in `survivors` and unused rules in `unused`. Either yields exit 1. The original fixture remains unchanged. `selftest` also confirms that removing a check causes a missed change.

## Assign trials and plan resources

```powershell
.\bin\bledc.exe measure split ids.json --seed 42 --out groups.json
.\bin\bledc.exe measure memory --now
.\bin\bledc.exe measure memory sample.json --warn-gb 4
.\bin\bledc.exe measure ports workers.json --out allocation.json
```

Supply public synthetic identifiers with optional strata in `ids.json`. No case contents or paths are needed.

```json
{"items":["a","b","c","d","e","f"],"strata":{"a":"x","b":"x","c":"x","d":"y","e":"y","f":"y"}}
```

`split` deduplicates and sorts the strings, then shuffles them per stratum. The split is 60/20/20 with the last two sizes rounded per stratum. Use 1 through 50,000 entries and a seed in 0 through 99,999,999. MT19937 and the integer draw are implemented in Bled to reproduce assignments from the earlier tool. The swap order is adapted from Blood `std/rand.blood`. Never use this generator for secrets. The output path must be new. The console summary includes only counts and seed information. There is no command to open a private group, mark a sealed group as used or force a split.

`sample.json` provides available physical memory, available commit (`null` if unknown), a pressure flag and input strings or byte counts. Memory figures use GiB.

```json
{"avail_gb":6,"commit_free_gb":11,"pressure_flag":false,"limit_bytes":16,"inputs":["日本語",12]}
```

`pressed` means that available memory is below the threshold or available commit is below twice that threshold. A flag, a pressure warning or an input above the per-item UTF-8 byte limit returns 1. `--now` reads the OS values and checks for `PRESSURE` in the working directory once. Specify an alternate location with `--flag FILE`. The command never runs a background watcher, changes a flag, starts a process or applies a memory cap. Enforce process limits separately.

In `workers.json`, `owners` holds existing assignments and `busy` is an explicit snapshot of unavailable ports. Releases precede allocation requests.

```json
{"low":45000,"high":45010,"busy":[45000],"owners":{"A":45000},"release":[],"take":["B","A","B"]}
```

B gets 45001, A gets 45002, then B reuses 45001. This command computes a plan only. It never probes the network, reserves or binds a port, or locks or changes a shared registry.

## Bled templates

```text
bledc measure init experiment --lang en --bled --example
bledc bto test experiment/run_checks.bled
bledc measure freeze experiment
bledc measure run experiment --bled --seed 111 --out first.json
bledc measure run experiment --bled --seed 112 --out second.json
bledc measure compare first.json second.json
bledc measure mutants experiment --bled
```

Omit `--example` for a five-file starter. Supply a public fixture and replace the pending lines before freezing. The generated `test_structure` checks the shape only. The runner compiles the source locally and reads just `measure_plan()`, a literal map with `checks` and `mutations` using the schemas above. No branches, host primitives, loops or calls are allowed in that function. Other functions, including `main` and tests, do not run during measurement. The source limit is 1 MiB and the plan limit is 100,000 instructions. Keep reports outside the frozen directory. Do not mix Bled and JSON plans.

F1 is mandatory even with `--only`. An absent or changed freeze fails, and a failed F1 or different totals prevent a comparison match. Retain the original total separately and add `--expect TOTAL` to run and mutants to detect a replaced freeze record. A local rerun with another numeric seed remains a declaration. This command does not choose a secret seed, run external probes or perform independent verification.

## Stable sort from the measurement self-test

Run `bled-dev measure selftest --sort --seed 11 --out Sort11.json` for the Bled merge sort and the independent built-in ordering check. Repeat with another seed. Replace `--out` with `--compare` to recompute a saved run with the original seed. `--quick` reports S6 as skipped. `--equivalent` runs S6 with the alternate split point.

S1–S5 use 660 cases for order, counts, stability, input integrity and aliasing, and edge cases. Twelve individual changes are tried. Splitting at the upper midpoint also receives all 364 inputs of length 0 to 5 over three keys. S6 tests 3,000 lists of lengths 0 to 299. Nine changes in the checker are evaluated on S1–S5 against the original and seven known bad subjects. The report retains checker changes that escape detection in `survivors`. No external interpreter or existing private group is used.
`bled-dev measure selftest --controls` tests file changes, additions and removals, a deterministic 60/20/20 split of 100 synthetic IDs, skips and failed prerequisites, and comparisons with a repeated seed or an unstable sort. The single read is simulated in memory with fresh IDs. No existing non-public group is opened. The comparison uses S1–S5 with S6 explicitly skipped. Append `--out Checks.json` or `--compare Checks.json` for recorded checks.
`isolated` exercises each of the nine changed checks separately. For instance, comparing lengths misses swapped items with equal keys. The isolated test uses the original check before and after the changed one. Its results are separate from those for seven known bad subjects. `bled-dev test --only measure` includes the isolated tests and the `--controls` checks.
## Check limits in child processes

Run `bled-dev measure selftest --limits` from the development kit root. Four fixed Bled children run with a reduced 200 MiB cap. They hold 30 MiB, attempt 300 MiB and hit the allocator limit, reach a 1.5 second timeout with exit 124, and hold 30 MiB again. The driver checks the start marker, output, diagnostic and status. Unrelated failures cannot satisfy these checks. A local `PRESSURE` file blocks execution. There are no user-selected commands, inputs or sizes.

`bled-dev measure selftest --lifetime` checks the original arguments and the reply from a child it has just started. It rejects an incorrect marker, checks the same child is still running, then stops it with the matching marker. It checks the exit code within the child's Windows job or the wait status of its own unreaped Linux child. A second fixed child must hold 30 MiB. The test accepts no process ID or program name.

## Run the measurement self-tests together

From a development kit root, allow several minutes for each command.

~~~text
bled-dev measure selftest --all --seed 4087544 --out Run.json
bled-dev measure selftest --all --seed 4087544 --compare Run.json
~~~

1. `--limits` and `--lifetime` start six fixed child processes in total.
2. The compiler runs S1 through S6 and the fault tests with seed 11 and the requested seed. Supply an integer from 0 to 99999999 other than 11. Self-selected seeds are declarations.
3. It also runs S6 for the changed midpoint with seed 11, checks the input and output summaries, and runs `--controls`. Every sort is checked element by element.
4. By default the driver prints a single JSON record. `--out` creates a new file. `--compare` repeats the work and compares all result bytes. A different failure in a child or reuse of the same inputs cannot count as success.

`bledc measure selftest --pair --seed 4087544` runs only steps 2 and 3. It reports no process limits or child termination checks. This exercise uses no private inputs or externally selected processes. Matching the legacy sample counts makes no claim of identical random streams.

## Recording use of newly partitioned public IDs

Use public case IDs in a local directory. This is bookkeeping for evaluation. Anyone who can read the directory can recover the IDs and partition. It does not provide access control, secrecy, or protection against copying or deletion. This format is separate from older `split` output and private evaluation records.

~~~text
bled-dev measure selftest --files Trials
bled-dev measure selftest --check-files Trials
~~~

`--files` creates a new directory, splits 100 synthetic IDs, records a single use of the final sample and checks six refusals including reuse and replacement. `--check-files` reads the resulting synthetic example without changing it.

The input format is the same `items` and optional `strata` as for `split`. Every group must be nonempty. Each output must fit in 1 MiB including the newline. Save the reported `sha256` and substitute it for `HEX`.

~~~text
bled-dev measure groups prepare public.json --seed 11 --out Groups
bled-dev measure groups check Groups --sha256 HEX
bled-dev measure groups show Groups seen --sha256 HEX
bled-dev measure groups show Groups blind --sha256 HEX
~~~

Use `seen` during development and `blind` after freezing the criteria. **Only when ready to use the final sample**, run `bled-dev measure groups consume Groups --sha256 HEX --by local-test`. Supply a non-personal public label of 1 to 64 ASCII letters, digits, hyphens or underscores.

The plan in `groups.json` stays unchanged. Bled exclusively creates `used.json` and verifies the write before returning any final IDs. The record uses `null` for `at` because no clock is read. Even a partial use file blocks retries in that directory. No force-overwrite option is provided.
