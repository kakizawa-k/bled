# Check rule IDs against the public examples

[日本語](rules.ja.md) · [Migration review](migration-review.md) · [Overview](../README.md)

`bledc measure rules` changes copies of the public examples and records which check returned which diagnostic. Pass notes first, then tickets. The command reads all six and fourteen operations, checks the two projects and compares digests of the combined operation records and the notes figures to pinned values. Use `check` or `flow review` for your own projects.

~~~text
bledc measure rules examples/notes.bled examples/tickets.bled --out summary.json
bledc measure rules examples/notes.bled examples/tickets.bled --compare summary.json
bledc measure rules examples/notes.bled examples/tickets.bled --corpus inputs.json
~~~

Use `examples/notes` and `examples/tickets` in the source checkout. Pick at most one option and use a fresh path for output. `--compare` checks the report byte for byte, including its final newline. `--corpus` writes 109 inputs to a separate JSON file and adds its digest to the report. The corpus incorporates material from the public examples. Check the license when sharing it.

## Interpret the results

Each of the 132 rule IDs has a row in `details` in the `bled.rule-exercises/1` report. The 109 planned inputs cover 24 figure checks, 35 contract checks, 32 flow checks, 16 inheritance checks, one schema check and one library name check. The last removes the final library name and calls the usual name table comparison function. These are calls to specific validators. Running the entire command line for each rule would exercise additional stages.

| Status | Count | What the test establishes |
|---|---:|---|
| primary | 106 | The first diagnostic matches the target. This is the value of `matched`. |
| component | 3 | F32, S18 and S11 reject the N03, N05 and N12 samples first, respectively. The test verifies those earlier refusals and calls the inheritance checker separately. |
| advisory | 22 | The rule was observed during 87 migration reviews. This does not establish enforcement by the regular compiler. |
| supplemental | 1 | S33 needs the additional operator assumption in the review. |

Exit 0 means the expected outcomes were observed. A changed distribution, including a `different` result, returns 1. Invalid inputs, option errors and report comparison failures return 2. `satisfied` refers only to the test expectations. This command does not run a service, sign a result or grant approval. Compare with the earlier implementation and test unfamiliar inputs separately.
