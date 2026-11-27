# Whole-system figures, derived by machine

A tool that derives the four whole-system figures from code and execution records. The contract is not an input: it is the party the result is compared with. The tool has a generic part (no product-specific words) and per-language readers (Python with a web framework and an ORM; TypeScript with React, read through its syntax tree; a version-control history reader whose author field is a machine number, never a person's name or address).

Form, version 2: a figure holds only what a figure alone holds (structure, parents, owners, places, personal-data markers, periods). What belongs to a contract (which tables a mouth reads and writes, which outside parties and jobs it touches) is not in the figure; where a view needs it, it is computed from the contract. Reason: code tracing cannot reach enough precision for those fields. When the receiver of a call has no determinable type, almost every mouth gets the same five outside parties attached, and following calls deeper agreed with an independent reader on 0 of 12 items. These fields are to be taken from execution records instead; that recorder is not built yet.

## Contracts and figures are one pair

The contracts and the figures are checked as one pair. The text side (the operation contracts and one world contract, `figures/world.json`) and the four figures have to say the same, or the bundle is neither built nor sealed. Every value of a figure has a place on the text side. Values that only a figure used to hold (the tree of blocks and their owners, the block that owns a table, the personal-data marker, the data an outside party may receive, the limit of a job chain, scheduled jobs) are in the world contract. What is compared, what is left to readers, the canonical order and the line printed for a difference are in `reference_figures`, section "The contracts and the figures are one pair". The tool described on the rest of this page reads code; the pair check does not use it.

## Round 2 (coordinator re-run, seed 73519, 2026-11-27): 19 of 21 lines pass

| Line | Result |
|---|---|
| XF2: fields filled by machine alone | **94.9%** (5,010 of 5,278; line 95%): 5 fields short. Rules alone, with no candidate guessing: 85.2% (line 80%): pass |
| XF4: screens from which at least one mouth can be reached | **87.7%** (200 of 228; line 90%). 27 of the 28 unreachable screens fail because the code that calls the API is not within the reachable range |
| XF3: declarations | 10 of 10 |
| XF3: candidate fields judged by independent readers | 42 of 46 = 91.3% (line 80%; round 1 was 64.7%). No layer scored below 3 of 5 questions (the proximity-candidate layer scored 3 of 5). Screen to mouth 4 of 5 (round 1: 0 of 5); scheduled job to the job it enqueues 5 of 5 (round 1: 0 of 5) |
| XF1: wrong figures | 155 made, all rejected |
| XF5: errors put in | 120, and 13 faults in the checks: all caught |
| XF6: product-specific words in the tool | 0 |
| XF7: groups not seen while writing rules | 90.5% (groups allowed to be seen: 93.2%) |
| XF8, XF9 | pass. XF9: the entry point for the guarantee chain returns exit code 0 (matches), 1 (contradicts), 2 (no figure, wrong form or unreadable contract) |

The independent readers were three language-model agents, started by the coordinator, 64 questions in all, in a directory with no answer key.

## Round 1, for the record (coordinator, same seed): 12 of 14 pass

Coverage by machine 73.9% (line 80%): fail. Candidate fields judged by independent readers 33 of 51 = 64.7% (line 70%): fail; the builder's own run with another seed had said 36 of 51 = 70.6%. By layer the figure-only fields were right; the fields traced from code were wrong (tables a mouth reads 2/5, writes 2/5, screen to mouth 0/5, scheduled job to enqueued work 0/5).

## Open

Screen depth 3 (an estimated 91.7%, agreement with readers not measured); period from default settings (an estimated +10 fields, 95.1%); two wrong "none" answers; proximity-candidate scoring errors; the execution-record source for what a mouth touches; connecting this tool's entry point as the real whole-figure check of `docs/guarantee.md` (the guarantee chain used a stand-in). Departures from the builder's instructions in round 2: a TypeScript compiler file was copied in from another work tree; rules were changed after the dev rounds' results were seen before the freeze; one docstring changed after the freeze.
