# Reproduce source changes in Bled

Run from an extracted kit containing `bin`. On Windows, use `.\bin\bled-dev.exe`. The following POSIX examples use a fresh output directory.

~~~sh
./bin/bled-dev test --only repro
./bin/bled-dev run dev repro plan --out plan.json
./bin/bled-dev run dev repro source notes/op_0000000a01 --quick --out sample.json
mkdir reports
./bin/bled-dev run dev repro binding notes/op_0000000a01 --limit 300 --out reports/a.json
./bin/bled-dev run dev repro binding notes/op_0000000a01 --from 301 --out reports/b.json
./bin/bled-dev run dev repro merge binding reports --only notes/op_0000000a01 --out result.json
~~~

The kit includes the contract, flow and expression numbers of 6 Notes, 14 Tickets and 3 body-range examples. `dev repro export --root CHECKOUT --compare tests/reproduction-ops.json` compares this snapshot with the public checkout. To prepare a new snapshot use `--out NEW.json`. The input keeps member order and normalizes CRLF to LF. No operation binary is supplied. `plan` checks the original source, emits and reads back each operation, checks paths, and reports how many controls it found. It does not execute those controls.

Choose an operation key from the plan, including the group. `--quick` takes the legacy sample of up to 50 controls per operation, using a step of at least 1 and otherwise the control count divided by 50, rounded down. `--from` is a one-based position in the selected list. `--limit` caps its length. The report preserves the original numbers. Without either option a batch covers the entire selection. Subdivide a long run to keep each child within the driver limits. Existing outputs are refused.

- `binding` edits one side at a time and compares the input after dropping notes. With no note fields it can compare entire structures directly. `--canonical` renders every control. A control that produces no change is counted separately.
- `source` keeps the original binary and expression numbers, validates each changed source, and re-emits accepted inputs. Matching bytes must also pass structural and path comparison. An unexplained match returns 1. These results identify the first blocking stage. They cannot measure how many changes would pass the old full chain with an individual check removed.
- `merge binding|source DIR` reconstructs the plan, requires exact coverage without overlap, compares source, binary and plan digests and recomputes counts. Supply only the relevant batch JSON files and put the summary outside the directory. Use the same `--quick` selection. Omit `--only KEY` to require all 23 operations. A summary checks local records, does not rerun their trials and cannot authenticate their origin.

This is a partial port of the public reproduction workflow. It does not sign or approve a build. It does not use live systems. Keep independent checks and the original admission criteria in force.

## Measure consistent edits

`dev repro rewrite KEY --quick --out variants/edit.json` uses the same sample after excluding annotation controls. Prepare the empty directory first. It validates the changed contract and flow, keeps the supplied statement numbers, emits the binary again, reads it back, compares paths and checks the four original figures with the replacement contract. A successful edit is an observation. It does not authorize the old binary. `dev repro merge rewrite variants --only KEY --quick` summarizes changes by path, with array indices replaced by `*`. It marks contract strings also found at a different location in the original contract. Repeated values do not imply contradictions.

The first refusal is reported in Bled's validation order, which differs from the older emitter-first measurement. The operation and figure checks do not replace all of the legacy gates. The range cases use the main Tickets figures. If a complex operation needs more time, split it by position. A timeout or a missing batch leaves the measurement incomplete.

## Run all 23 operations with the Bled driver

~~~sh
./bin/bled-dev repro binding input01 --quick
./bin/bled-dev repro source source01
./bin/bled-dev repro rewrite changes01
~~~

Use a separate new local folder name for each run. `--quick` takes the deterministic sample before partitioning. The driver runs only the compiler in the trusted kit, one child at a time. It stops on the first unexpected status. A page is written into `reports` before the next position is returned. The compiler reads the page back and the driver checks that the cursor advances. At the end, the driver invokes the compiler again to verify all 23 operations and write `summary.json`. Each child retains the existing time, memory and output limits. There is no wall-clock guarantee for the complete run.

A complete closure run reads the 23-operation fixture and builds its library once per group of at most eight pages in one child. Each page keeps its own control limits, byte-for-byte readback and progress check. The child retains the original 360 s, 5120 MiB limits. Quick runs, explicit portions and ordinary single-page requests are unchanged. For continuation pages only, the unedited baseline can reuse equal intermediate states from symbolic interpretation within a page. A separate merge replays all paths and checks the resulting counts against the segmented calculation. Changed inputs still go through all the existing checks.

Source pages contain at most 1,200 controls. For rewrites each page stops after 600 controls or 96 emission attempts, whichever comes first. The range examples stop after four emission attempts or 32 controls because their path exploration can be expensive. The last page can be shorter. A missing summary indicates an incomplete run. Keep any partial records separate. Manual batches are supported through `dev repro`. The summaries check coverage of this plan and do not grant approval.

## Comparing reports with different batch boundaries

~~~sh
./bin/bled-dev run dev repro compare source first/reports second/reports --out compared.json
~~~

Use `binding`, `source` or `rewrite`. Both runs must use the same public inputs, selection (`--only KEY` or all operations) and sample size (use `--quick` for the short run). The comparator validates both sets, checks the result at every selected control, including the first byte offset or the nested rewrite details, and preserves both input trace hashes. It tolerates different batch boundaries and ordering. It rejects a changed result even if the totals remain the same. It does not rerun the experiments, verify who produced the reports or authorize a release.

## Documented forms

`bled-dev run dev repro forms --out forms.json` reads 64 fixed text fragments as data. The published English and Japanese tables agree on the expected outcomes. All 64 must read back to the same typed flow. For 55 of them the emitter and the preparation step used by the CLI must produce identical bytes and expression numbers. A simulated request then checks the status, two calls and the typed response. The other nine must be refused at emission. The command reports a difference with exit 1 and records diagnostics. Use `--compare forms.json` to compare a fresh run. This in-process check is separate from launching the emit command. No text is executed by a host interpreter.

## Editable text

`bled-dev run dev repro roundtrip --out views.json` checks typed round trips for all 20 operations. It removes comments from a marked copy and folds the lines using Bled, with no external syntax tree library. It checks that keys stay with statements through deletion and rejects malformed wrappers. The smaller cases include role checks, negative zero, a single exception name and five invalid parameter or binding forms. These are parser tests. They do not execute host code or reproduce a separate interpreter's request corpus.

## Structural edits

Run `bled-dev run dev repro edits --out edits.json` in a developer kit. Use
`--quick` for 15 trials per operation or `--only notes/op_0000000a01` for
one operation. The full matrix covers the 20 public views, with 120 edits
each. It records the position and digest of every input, including repeats.
The expected flow is edited separately from the text. A moved annotation,
unexpected refusal, accepted ambiguous text or changed typed value fails
the run. The counts describe grammar and tree comparisons, not authorization
or the validity of all possible changes to a service.

This deterministic Bled matrix uses its own formatter and identifier rules.
It does not replay the random edits or external syntax tree of the historical
reference program.

## Changes to an unsigned build

`bled-dev run dev repro store trial-1 --out store.json` creates local
test directories under a new path. Use `--quick` for 17 changes per project
or `--only notes` for one project. Each full set includes five changes to
each of 11 files and six extra entries. The test uses the strict comparator
from `build --compare`, checks the reported file and byte offset for same-size
changes and rechecks the original. It refuses an estimated test data size over
120 MiB. Repeat with `trial-2 --compare store.json`.

Leave the copies under `fault-*` out of any deployment. They are deliberately
inconsistent. There are no real signing keys, signed stores or signature tests
here. Platform-specific stream and filesystem link tests are outside this count.

## Four diagrams

`bled-dev run dev repro figures --out trials.json` performs all 79 single
changes from the public Notes test. First, reconstruct the world from the
diagrams and compare it with the contracts. Second, use the original stored
world and the modified diagrams. The report lists the changes which survive
either comparison. More than five in either list fails the test. These are
checks on paired source data and do not verify signatures.

## Diagram rule explanations

`bledc explain figures` lists all 22 whole-figure rules and the contract
shape check. Include a rule name to select one, for instance
`bledc explain figures R1_op_listed --lang ja --json`. These explanations
are independent of the 132 existing operation diagnostics in `explain list`.
Looking up a rule does not validate a project.

## Running part of the plan

`bled-dev portion binding notes/op_0000000a01 1 316 first` and
`bled-dev portion binding notes/op_0000000a01 317 647 second` create
two directories containing complementary records. The positions are
one-based and inclusive. Use `bled-dev run dev repro merge binding first/reports --also second/reports --only notes/op_0000000a01`
to verify the complete range. Repeat `--also` for more folders. For
all 23 operations omit `--only`. No folder may be empty or contain
overlapping or unplanned records. A portion on its own has no coverage
claim. All previous inputs stay read-only.

The same method works for `source` and `rewrite`. Large range fixtures
use at most 32 edits or four emission attempts per rewrite process.
The per-child time, memory and output limits stay in force.

## Diagnose a mismatch between diagrams and contracts

On an expanded project run `figures diagnose --figures DIR CONTRACT.json ...`. The directory holds `world.json` and four diagrams. Supply every contract. A subset leaves other routes without a matching contract. English is the default. Use `--lang ja` or `--json` as needed. Exit 0 indicates a match, 1 a failed comparison and 2 an input or invocation error.

The verdict comes from the same checker as `figures check`. After a mismatch, the tool looks for missing routes, block membership, table ownership and link direction and offers fixes. The advice may be incomplete. Existing exit codes for `figures check` and build decisions are unchanged. `dev repro figures` removes a route and tests a missing link together with an unused block, comparing the findings in both languages.

## Compare paths with input checks

`dev repro paths` compares full replay of the public range example with sharing a suffix only after both interpreters reach equal entry states for that suffix. `--short` removes the length bounds on the second body field and reads the body twice.

`--plan` prints the prefix count and fingerprint for the double body. `--branch N --out paths/N.json` runs full replay from the beginning for the Nth prefix of the first body, starting at 1. Store the planned `prefixes` results together in a fresh directory. Compare them with `--merge paths`. Total limits are 60,000 paths and 12,000,000 instructions, with 65,536 steps for each interpreter per path and 192 decisions. On a limit rejection `complete` and `within_limits` are both false. The counts cover the prefixes needed to exceed the budget. Agreement may therefore confirm a rejection. The records are local test data to be kept in a trusted workspace.

Only rewrite trials may share work across identical states after input validation. Events and decisions must agree at every split. No relevant audit history or mutable builders can cross the boundary. Other cases use ordinary replay.

## Run ten public regression checks

Run `bled-dev regression run01` from the kit root. Use a fresh name with `bled-dev regression run02 --against run01` to execute all checks again and compare them with both the earlier reports and the earlier summary. Each child is limited to 360 seconds, 5 GiB and 1 MiB each of output and diagnostics. The total can exceed 360 seconds.

- Prepare the list of 35,459 possible changes across 23 operations. This step enumerates changes. Use `bled-dev repro` separately to apply them.
- Check 64 forms, the round trip of 187 steps in 20 operations, 2,400 edits, 79 figure changes, 122 changes to stored files and three conformance diagnostics.
- Compare full path replay with prefix sharing for both the regular and short cases.
- Exercise the 29,104 integer cases and repeat the full comparison with the regular verifier.

Find ten JSON reports in `reports` and the store fixtures in `store`. The last check writes `summary.json` only on success. `bled-dev run dev regression run01/reports --compare run01/summary.json` compares stored records only. To exercise the store again, run the suite under a new name.

This is a Bled self-test on public examples. It covers parts of the seven checks in the former `repro/all.py`. It makes no claim of full legacy parity, signing, live database execution or independent verification. Do not edit inputs or outputs while a run is active.

## Public test migration

Use `bled-dev run dev coverage` to count the mappings for 219 public tests in 26 files at 08be9c29. Add `--out report01` to write `tests.csv` and `tests.json` with one entry per method, plus `summary.json`. Use `--compare report01` to compare all files. The kit contains a pinned inventory of names, original line numbers and file hashes. The previous runtime is unnecessary.

If the original tree is available, point `--original-tests DIR` at its `tests` directory. This reads source files as data and compares their hashes and declarations, including line endings. `bled-dev test --only coverage` also checks eight faults such as a modified index, an unknown test or missing evidence.

`adapted` indicates a mapped native check, `partial` indicates partial coverage and `pending` indicates outstanding work. These mappings do not establish that the older tests ran, that every behavior is equivalent or that another party verified them. The `suite` column names the corresponding source-tree suite. Some comparisons remain outside the kit.

## Check editable views for conversion faults

Run `bled-dev run dev repro view-faults --out check.json` at the developer kit root. Repeat with `--compare check.json`. The test submits different parseable documents to the comparison boundary. It checks seven rendering faults, five readback faults, a changed scalar type, the sign of zero and inputs at the binary64 limit. Editable text is parsed as data. Only validated BLEX can run. The source check inspects direct calls in the Bled view modules.

The reader keeps identifiers distinct without normalization. It accepts ASCII and selected Greek, Cyrillic, Japanese, Han and Hangul letters. There is no general Unicode normalizer. The writer preserves assignment targets such as full-width Latin letters inside `flow.raw_step` data. Typing those letters directly in an identifier produces a line diagnostic. Execution also reports the line and a suggested rewrite for `try` and a `return` in the main flow.

## Compare execution after reading back a view

Run `bled-dev run dev repro view-runs --only op_0000000a01` to compare twelve distinct requests for one public operation. The original flow and the flow read back from editable text compile separately. Compare the BLEX bytes to one another and check the published sample digest. Compare responses, stops, call traces and instruction use. Omit `--only` to cover all twenty operations. The fixed inputs include branch values from the public examples and deterministic fill cases. They do not reproduce a particular Python random stream.

Use `--only columns` for correct, extra and missing columns and `--only shapes` for sixteen range and enumeration cases. `--only levels` checks responses and stops at depths 3, 60, 200 and 500, then compares split and uninterrupted machine states. The original shared-list response fails regular validation with F51. The isolated emitter test is restricted to one pinned public example and cannot export its images. A separate case checks a response matching its contract.

## Duplicate operations and route identity

Use `bled-dev run dev repro duplicates --out variants.json` for five changes on each of 20 public operations and three body-range variants. The default makes three draws per kind. Use `--quick` for one draw or `--compare variants.json` to regenerate and compare. The tests vary insertion order and check contract IDs, binary identifiers, route overlaps and authored figures. They do not attempt signing.

## Overlapping route prefixes

Use `bled-dev run dev repro prefixes --out prefixes.json` to append a literal or argument or change a segment on the 20 public operations. The full run chooses IDs on either side of the original, updates the figure, and checks the serialized bundle and a mock run. Use `--quick` for one draw. Use `--only w|p|v|l` to select literal append, parameter append, literal to parameter, or parameter to literal. There is no live DB or signing.

## Role checks with simulated data

`bled-dev run dev repro roles --part control --out control.json` checks 24 requests with normal role lists, 15 with malformed values and stale binary rejection after a contract change. Use `--part fixed` for 37 fixed cases and `--part 1` through `--part 4` for four sets of 50 generated flows. Save each part to its own file. `--part quick` covers the fixed 37 and an additional 30 cases. The tests use local fixtures without a live database, user credentials or a server.

The default `--part all` uses 237 flows, rejects one reserved name before emission and runs the remaining 236 images with four role lists each. Calls are checked against the contract. HTTP results and guest bounds stops are counted separately. `--part boundary` pauses two fixed public comparisons one instruction before a stop and resumes for one instruction to check the stop site and call history. Stop 102 indicates a guest bounds check and is counted separately from HTTP refusal.

## Paired gate controls

`bled-dev run dev repro gates --out gates.json` checks one positive and one negative example for each of 14 aspects of an ordinary build. It then changes one recorded failure to success, removes it, or changes its reason. Each trial must lose exactly that one check. Recompute with `--compare gates.json`. The compiler has no switch to turn off checks. Some cases share a checker. This covers part of the original 21-stage test. It does not knock out each original stage individually. Seven cases involving sealing and stored artifacts are pending.

### Initial collection lengths

`bled-dev run dev repro roles --part pairs` keeps two operation images fixed and assembles four in-memory builds of the library. They use the original constructors, explicit zero length for a list, explicit zero length for a dictionary, or both. The two public examples reuse temporary storage after comparison. Each initialization changes just its corresponding guest stop. One resulting response is still an HTTP 500 for an invalid output. `--part initialized` exercises all 237 cases with both changes. These tests leave the standard compatibility library unchanged.

## Input lengths and re-emission

`bled-dev run dev repro limits --out lengths.json` sets the note title limit to three and checks that four emitted flows return 422 without a write for a four-character query. It also checks a three-character request and a fresh image after changing the limit to 99. For each of the two ticket body length checks, six edits must be caught both by path comparison and by re-emitting the bytes.

The same run checks a starter project with its figures and a misspelled call, followed by mock database success, error and truncated frames. It uses neither sockets nor signing.

## Separate re-emission from path comparison

`bled-dev repro closure run01 --quick` keeps the original binary and edits its source. When re-emission changes the bytes, it also compares the paths of the edited source against the original binary. `byte_only` denotes matching paths with different bytes, `path_and_bytes` denotes differences in both, `audit_and_bytes` records an audit failure on a path with different bytes, and `path_limit` records a path calculation that could not finish. A byte difference always refuses the input.

Prepare a source run with the same coverage using `bled-dev repro source baseline --quick`. Run `bled-dev run dev repro paired baseline/reports run01/reports --quick --out comparison.json` to check every operation, edit number, verdict and first differing byte. Omit all three `--quick` options for the full plan. Merging rejects gaps and overlaps. It does not rerun mutations. The experiment uses fixed public fixtures and leaves production checks in place. It does not claim to reproduce the entire original chain or signing.

## Run the public comparisons together

From a kit root, run `bled-dev repro all run01 --quick`. This samples 50 controls per operation across 23 operations, then runs eight reports, 38 commands and ten regressions. Omit `--quick` to examine all 35,459 controls and run 26 additional view reports covering 240 requests across 20 operations. Each child has a limit of 360 seconds and at most 5 GiB. The whole run takes considerably longer. Use a fresh destination after an interruption.

Use `bled-dev run dev repro all run01 --quick --times` for results and elapsed milliseconds per group. Add `--against run02` to compare stored reports, control indices, outcomes and coverage across batches. Timings are excluded from equality. Reading a run does not repeat it or authenticate the records. The `passed` field in `summary.json` applies to the selected public checks. Several parts of the original seven scripts, including signing and disabling individual gates, remain outside this scope.
## Whole figures and shared procedures

Use `bled-dev run dev repro whole run01 --out score.json` for the six notes operations. Eight changes across the four figures must trigger the intended rules in both languages. The test reads the figures back, checks missing fields and directories, and requires a build to stop if figures are absent. The cycle uses two tasks in the diagram, reached from a real operation. All 59 imports of the legacy emitter are checked for name, argument and result counts against 143 shared procedures. Use `bled-dev run dev repro whole run02 --compare score.json` to check the results again. Each execution requires a fresh directory.
## Writes to locals and F22

Use `bled-dev run dev repro roles --part origins` to check argument origins after writes to local values. This includes 15 public F22 refusals, two valid flows and seven local and alias controls. Both `--part quick` and the default full run compare ordered records from the public seed 1 fixture at 08be9c29. Records include flow and emitted image hashes, the build decision, and the status and sequence of calls for each of four requests. A refusal before emission is counted separately. These fixed role examples do not approve a service.
## Stage times

Run `bled-dev timing notes run1` or `bled-dev timing tickets run2` at the kit root. The destination must be new. `bled-dev run dev repro timing run1 --times` checks the six reports again and regenerates the eleven unsigned candidate files for comparison. Add `--against OTHER_RUN` to compare results for the same example without comparing elapsed times.

The driver starts separate bounded children for `contract`, `flow`, `conform`, `audit_flow`, `whole` and `store`. The elapsed milliseconds include launch, input and prerequisites. They do not add up to a single build or reproduce legacy `--timing` measurements. `elapsed.json` stores six nonnegative integers in the order above. Rechecking validates the work and the format of the time samples. It cannot authenticate the clock readings.

## Check local development settings

`bled-dev ports` checks `BLED_PORTS`, `BLED_PORT` and `BLED_DB_PORT` without opening a socket. The default range is 8720 through 8724, with 8720 for HTTP and 8723 for the mock database. Explicit arguments take precedence, as in `bled-dev ports --port 8721 --db-port 8724 --workers 2 --tag sample`. The plan only accepts loopback. It cannot tell whether a port is busy.

A range may contain up to 100 ports from 1024 through 65535. Set 1 through 64 workers. Use ASCII decimal settings up to 64 characters each. An invalid individual port setting produces a warning and falls back to the default. Collisions and disallowed pairs return 1. Malformed ranges, tags and worker counts return 2. Run `bled-dev run dev ports --self` for the built-in cases.

## Platform and imports

`bled-dev platform` selects the executing Windows x64 or Linux x86-64 ABI and inspects the two files in `bin`. The compiler and driver have separate import allowlists. Check the file format, section permissions and exact imports, and reject swapped roles, a mismatched target and a broken machine tag. `bled-dev run dev platform --self` builds the two drivers in memory and checks their layouts. Both commands inspect nine caller modules for OS-specific calls. The result describes the executing ABI and does not authenticate the physical CPU or the publisher. Use `verify` to compare a rebuild from source.

## Check the published execution comparisons

`bled-dev run dev published --out report1` evaluates the original and changed inputs for 82 profiles in Bled. It checks 164 inputs and 768 values across 33 kinds of observation. The result contains English and Japanese tables and a machine-readable record. Use `bled-dev run dev published --compare report1` to compare all three files again. `--self` checks twelve deliberate changes.

The report separates the historical CI results from the workstation records. It does not run external implementations or count missing evidence as a match. Labels and comparison rules come from Bled 08be9c29, `repro/layer2_docs.py`, `repro/layer2_host.py` and the accompanying public records.

`bled-dev run dev published --docs ../bled/docs` checks all 82 execution cells and the 33-entry appendix in both `layer1-inputs.md` and `layer1-inputs.ja.md` from a separate checkout. It normalizes CRLF to LF and preserves the order of object members in the appendix. Other columns and the introduction are outside the comparison. Normal kit checks do not require the checkout.

## Check each diagram rule in isolation

Run `bled-dev run dev figure-matrix --out matrix.json` for the 79 single changes to the four public Notes diagrams. After shape validation the matrix omits one of nine conditions from scoring at a time. Every omission must increase the number of accepted changes. The `witnesses` lists identify the additional cases admitted by each omission, using zero-based indices into `cases`. The ordinary comparison against the stored world must reject every additional case.

Use `--compare matrix.json` to recompute the entire result. This exercise measures detection on the published inputs. Production checks have no option to omit a rule.