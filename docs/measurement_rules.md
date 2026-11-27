# Measurement rules

Every number in this project came from one protocol. The point of the protocol is that it is able to disagree with whoever built the thing.

1. **Lines first.** The pass/fail conditions ("lines") are written into an instruction file before the experiment starts. The builder copies them verbatim, may add checks (kept apart), and reports a line it cannot meet as failed, without rewording it.
2. **The builder's own check is not trusted.** A builder agent gets only the instruction file and the materials it names, and leaves a start script, a check script that prints one PASS, FAIL, FINDING or INFO line per check, and a stop script. A separate party, the coordinator, starts the environment from scratch and runs the checks itself.
3. **Unseen seeds.** The coordinator uses random seeds the builder never saw. Unmarked numbers in these documents were produced this way; numbers marked † were not.
4. **Checks are tested with planted faults.** When a guard or a check changes, faults are put in one at a time, in the binary, the trusted SQL, the runtime or a tool, and every existing check must fail on them. A fault that survives is either a hole (a concrete exploit is shown and a check is added) or an equivalent change (the reason is stated). A change to a trust root is accepted only if faults in the changed area make the checks fail.
5. **Two held-out groups.** One group of cases is not looked at while rules are written; one sealed group is used once, at the end.
6. **Categories.** FAIL is a broken line. FINDING is something that breaks no line but that a reader deciding whether to rely on the design should know. Findings are reported, not hidden in a pass count.
7. **Acceptance fails when the system under test is not running.** After one case in which a check script printed a pass in 38 s by reading stored records while the environment was down, lines require this.

## Where the protocol disagreed with the builder (2026-11-27)

- The core runtime builder reported all lines met. In the coordinator's end-to-end run, 3 lines failed (a leftover worker process held a port) and, after re-running one by one, one seeded machine-code fault was not caught. A reported "27 of 28 caught" was 26 in the coordinator's run.
- The whole-figure tool, round 1: the builder's run (another seed) had candidate-field agreement of 70.6% and passed the line; the coordinator's run with seed 73519 gave 64.7% and failed.
- The translating compiler, round 2: reported 51 mismatches and 5 stops; re-run 53 and 4.
- A negative control that depended on an attack being possible broke when the attack was closed (a control that forged a ticket no longer worked): the controls were rewritten with real tickets, and the attacker keeps its own genuine ticket.
- The guarantee chain: the check bundle exposed 7 mouths that earlier checks never rejected (line G1a fails).
- The builders departed from their instructions in several rounds (looking at group results before splitting, changing rules after the freeze, copying a compiler file from another work tree). These are recorded in the round's report, not hidden.
- The GPU correctness re-run (2026-11-27) found 51 failures where the builder had reported none: 48 are differences between the compared frameworks and the contract, 3 are in our own versions (one intermittent, cause unknown).
- A reader that did not build the guard base read its SQL as an attacker and found a path that the builder's attack table did not contain; the verified log does not report it as closed, so it is not called closed.
- Environment faults also got in: a memory runaway in a builder's child process (a huge integer power) was not seen by the watcher at first.

## Limits

"Independent" means a separate context and separate inputs, not a different model family: builders and the coordinator are language-model agents of one vendor. Every zero is a count over a finite list written by agents of that kind. Fault kinds were chosen by the builders, so detection rates are biased toward faults they could imagine. There is no baseline of the obvious alternative (the same operations written in a conventional language with the same database guards and attacked with the same lists), so these measurements do not isolate what writing binaries directly adds.
