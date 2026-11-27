# Measurement playbook

How to measure a thing so that the measurement is able to disagree with whoever built it. Written for people; the same text works for an AI doing the work (the instruction templates for AIs are in [for_agents.md](for_agents.md)). The tools are in `bled/measure/` (standard library only, Python 3.12).

A measurement here is a loop of rounds. In each round someone builds, someone else measures, the reasons for every failure are sorted by the part at fault, and the sorted result is the input of the next round. The point is not the numbers. The point is that a number was produced by a process that could have said "no".

## 1. The ten rules

| # | Rule | Why | With the tools |
|---|---|---|---|
| 1 | **Fix the lines (pass conditions) before you see any result, in a file. Never add to them or move them.** If a line cannot be met, report "not met" and what would have to be added to meet it. | A line moved after the result is a line chosen to pass. | the templates in `bled/data/measure_templates/` (the instructions file and the lines file); the counting rule for one unit is fixed there too. |
| 2 | **Do not trust the builder's own check.** A separate party (the coordinator) re-runs everything from a clean start with a seed the builder never saw, and only then says "verified". Keep the builder's *declaration* and the coordinator's *verification* apart in every report. | Builders measure on the cases they tuned for. In our own rounds the re-run differed from the declaration several times (see measurement_rules.md). | `run_checks.py --seed fresh`; the lines file has a "declared" and a "verified" block per round. |
| 3 | **Show the checks can fail: put one fault at a time into the thing under test, and into the check script itself.** Every fault must be caught, or be shown equivalent (same behaviour, with the reason), or be named a hole in the check (a concrete input that exposes it, then a new check). | A check that never failed has not been shown to work. | `python -m bled.measure mutants`, `bled.measure.mutants`. |
| 4 | **Keep groups nobody looks at.** One group is not looked at while rules are written (blind). One sealed group is used once, at the end. Freeze the tools (hash them) first, then run the sealed group once. | Rules written while looking at the cases fit those cases. | `holdout`, `freeze`. |
| 5 | **Have someone who did not build the tool read the same question, without seeing the tool's output, and measure the agreement.** Do the same with an attacker whose job is to break it. | The builder reads their own tool's output as correct. | Reader template in `for_agents.md`. |
| 6 | **Do not add stop conditions one at a time as they appear.** Count first what is needed, in total; tie it to a root; fill the whole table. If adding still does not finish, change the design. | One-by-one patching never converges and hides the root. | the instructions file: "How a count is made". |
| 7 | **One measurement takes at most 30 minutes.** A check script has a `--quick` version that finishes in 15 minutes at most. The one who does the work also has 30 minutes, then returns what was reached. | Long runs hide mistakes and block the others. | `Lines(... --quick)`, `slow=True`. |
| 8 | **Do not take the machine down.** Memory cap and time limit for every child process, a limit on the size of machine-made input, a watcher, never stop a process by its name (only your own, by pid, after reading its command line), hand out ports from a table. | Several measurements share one machine; one runaway stops them all. | `memcap.run_capped`, `guard_input`, `stop_own`, `memwatch`, `ports`. |
| 9 | **Sort every failure by the place at fault** (which part is wrong), and hand the sorted table to the next round. Report the count and what is left, every round. | "N failed" does not tell the next round where to work. | `Lines.line(..., place=...)` prints `FAIL-BY-PLACE`. |
| 10 | **Write down what you did every 10 minutes. Write the hand-over so the next one can continue from it alone.** | A cut-off or a crash must lose minutes, not hours. | `notes.md`, the hand-over file. |

Two small rules that come with them: a pass is printed only when the check really ran (a skipped line is reported as skipped; a check that was not written is a FAIL, not silence), and a result is not accepted while the system under test is not running (`Lines.require`).

## 2. One round

1. **Write the lines** (coordinator, with the requester). Quote the requester's own words first; the lines must serve them. Fix how one unit is counted. Fix the allowed drop between seen and blind groups. Save as the instructions file + the lines file (`python -m bled.measure init <name>`).
2. **Make the groups** (`holdout`), without looking inside blind and sealed. Decide the 15-minute `--quick` version.
3. **Build** (builder, 30 minutes). Builds the thing and `run_checks.py`; writes `notes.md` every 10 minutes; reports a line it cannot meet as failed.
4. **The builder measures** (declaration). Own seed. Reported as *declared*.
5. **Freeze** the tools (`freeze`). From here, a change to a tool must be listed with the numbers before and after.
6. **The coordinator re-runs**, from a clean start, with `--seed fresh`, and the sealed group once. Reported as *verified*. Differences from the declaration are listed one by one with a reason; they are the most useful output of the round.
7. **Faults**: the coordinator (or an attacker) plants faults one at a time in the thing and in the checks. Survivors are classified (equivalent / hole).
8. **A reader who did not build it** answers the same questions from the source alone; agreement is measured.
9. **Sort the failures by place** and write the table. Count what is met and what is left.
10. **Hand off** (the hand-over file). Next round starts from the table in step 9.

## 3. Roles

| Role | Does | Must not |
|---|---|---|
| Requester | Gives the root words; decides what is wanted; stamps results. | Receive numbers that were not re-run. |
| Coordinator | Writes and fixes the lines; splits the groups; re-runs with unseen seeds; plants faults; sorts failures; writes the hand-over. | Build the thing it verifies. Move a line. |
| Builder | Builds within the 30 minutes; writes the check script and the notes; reports rule breaks first. | Open the blind or sealed group; edit lines; stop processes by name; claim "verified". |
| Reader | Reads the source (not the tool's output) and answers the same questions; reports where it disagrees and why. | Look at the tool's output before answering. |
| Attacker | Tries to break the thing or its checks (a forged input, a path no check covers); reports a concrete exploit or says none was found. | Fix what it breaks without saying so. |

A person can play several roles in turn, but not the builder and the coordinator of the same result. With AIs: separate contexts and separate inputs. Note the limit (section 6).

## 4. What usually goes wrong, and the guard

| Failure | Guard |
|---|---|
| The line is moved after the result ("the line was too strict") | Lines are in a file fixed before; the lines file fixed table is never edited, additions are marked "added" and kept out of the verdict. |
| The builder's number is used as it is | Report *declared* and *verified* in two blocks; `--seed fresh` for the coordinator. |
| The blind group was looked at before the rules were written | `holdout.write` refuses to re-split; open blind only after `freeze`; the sealed group opens once (`open_sealed`). |
| The check can never fail | Planted faults (rule 3), including faults in the check. A line that is "not written" prints FAIL, not nothing. |
| A pass is printed although the system was down | `Lines.require("system running", probe())`; everything after a failed require fails. |
| The measurement takes hours | 30-minute rounds; `--quick`; tell the builder to return at 30 minutes with what was reached. |
| A child process eats the machine (a huge integer power, a runaway print) | `run_capped(cmd, mem_gb, timeout_s)` (output also capped); `guard_input`; `memwatch` flag; time limits kill the whole tree, not just one thread. |
| A process of someone else is stopped | Never stop by name. `stop_own(pid_file, marker)` reads the command line first; after a reboot a pid file is stale. |
| Ports clash / the OS runs out of temporary ports | `ports.allocate`; reuse connections (keep-alive); no more than about 50 new connections per second for more than 30 seconds. |
| Stop conditions are added one by one forever | Count the whole need first (rule 6); fill the whole table; change the design if it does not close. |
| The same test is run twice by two parties | Decide one place that watches and merges; the other works on the next item. |

## 5. Tool reference

```
python -m bled.measure init <name> --dir <where> [--lang en|ja]   # instructions, lines, run_checks.py, notes, hand-over
python -m bled.measure freeze <dir>                                # FROZEN.json: sha256 of every tool file
python -m bled.measure freeze <dir> --check                        # lists changed / missing / added files; exit 1
python -m bled.measure holdout cases.txt --seed 20261201 --out split.json
python -m bled.measure mutants --source thing.py --cmd "python check.py --subject {file}"
python -m bled.measure memwatch --flag <work>/PRESSURE --warn-gb 4   # or --once
python -m bled.measure selftest
```

`PYTHONPATH` must contain the folder that holds the `bled` package (or install it). In code: `bled.measure.lines.Lines`, `freeze`, `holdout`, `mutants`, `memcap`, `memwatch`, `ports`.

A check script written on `Lines`:

```python
from bled.measure.lines import Lines, NotImplementedLine
L = Lines("what this checks")                 # gives --seed N|fresh  --quick  --only  --json

@L.line("L1", place="parser")                 # place: which part to blame when it fails
def l1(ctx):
    xs = [ctx.rng.randrange(100) for _ in range(50)]   # ctx.rng is seeded by --seed
    return my_sort(xs) == sorted(xs)

raise SystemExit(L.finish())                  # summary, FAIL-BY-PLACE, exit code 1 on any FAIL
```

## 6. A first measurement in ten minutes

1. `python -m bled.measure init mine --dir work` and read the instructions file in `work/mine`.
2. Replace the quoted words with the real request. Write 3-6 lines that a stranger could run. Fix how a unit is counted.
3. Put the cases in a text file, `holdout`, do not open blind and sealed.
4. Write `run_checks.py` lines (each docstring = the line's text). Run it until the lines run (they may fail).
5. Plant faults: `mutants --source thing.py --cmd "python run_checks.py --subject {file}"`. For every survivor either show why it is equivalent or add a check.
6. `freeze`, then run the sealed group once with `--seed fresh`. Write the result in the lines file as *verified*.
7. Fill the hand-over file: declared vs verified, failures by place, what is next.

To see all of it working on a toy: `python -m bled.measure selftest` (a sort function, 12 planted faults of which 11 are caught and 1 is equivalent, a frozen folder, a split, a memory cap, a meta-check on the check script).

## 7. Limits (read before relying on a result)

- "Independent" means a separate context and separate inputs, not a different kind of mind. If builder, coordinator and reader are all the same family of AI, they can share blind spots.
- Every "zero" is a count over a finite list. The faults were chosen by the people (or AIs) who could imagine them; detection rates are biased toward those.
- Probes that decide "equivalent" are only as wide as you make them. An exhaustive probe over a small domain is stronger than random samples; say which you used.
- A measurement shows what it measured. A missing baseline (the obvious alternative, attacked with the same lists) means the result does not isolate the effect of your idea.
