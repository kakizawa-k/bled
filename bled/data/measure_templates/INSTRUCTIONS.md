# {{NAME}} -- instructions

Fixed on {{DATE}}, **before any result**. The lines below are not changed, added to or moved after this point.
If a line cannot be met, report "not met, and what would have to be added to meet it". Never reword a line to get a pass.

Read first: the common rules of this measurement set (`docs/playbook.md`, `docs/for_agents.md`). Output language: English.
You have 30 minutes. Return at 30 minutes with what you reached; the rest is the next round.

## The requester's own words (this is the root; everything below serves it)

> (paste the requester's words here, unedited. If you cannot quote them, say so and ask before building.)

## What already exists (read only; do not change)

- (paths of the materials, tools and earlier results the builder may read. Name what must NOT be read, e.g. the sealed group.)

## What to make (place: this folder only)

1. (the thing, in one sentence each. Say what it takes as input and what it gives back.)
2. `run_checks.py`: runs the lines in LINES.md, prints one `PASS / FAIL / FINDING / INFO` line each and a summary; exit code 1 when anything FAILs. Takes `--seed N|fresh`, `--quick` (finishes in 15 minutes at most), `--only`.
3. start / stop scripts (pid files; stop only your own processes, by pid).
4. `LINES.md` (copy the table below verbatim; put your own extra checks in a separate section "added").

## Lines (fixed)

How a count is made is fixed here too, before any result: (say what one unit is, e.g. "one field = one attribute of one element").

| line | what | pass when |
|---|---|---|
| L1 | (what is measured) | (a number or a yes/no; fixed now) |
| L2 | (a check that its own checks can fail: planted faults) | every planted fault is caught, or shown equivalent with a reason |
| L3 | (held-out groups: seen / blind / sealed; tools frozen; sealed used once) | (the allowed drop between seen and blind) |

## Do not

- Do not move, add to or reinterpret a line after seeing results.
- Do not open the blind or sealed group before the tools are frozen (`python -m bled.measure freeze .`).
- Do not take your own run as the verdict: the coordinator re-runs with a seed you have not seen.
- Do not stop processes by name. Do not start a child without a memory cap (`bled.measure.memcap.run_capped`).
- Do not write outside this folder.

## Return

Rule breaks first (anything you did that these instructions forbid, even by accident) -> result per line (failed ones first) -> numbers -> what is still open and the steps to continue -> how long it took. Separate **declared** (what you ran, with your seed) from **verified** (what someone else re-ran with an unseen seed): you can only declare.
