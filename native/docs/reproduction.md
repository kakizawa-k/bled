# Check the public corpus of 82 profiles

[日本語](reproduction.ja.md) · [Source units](input-units.md) · [Translation](translation.md) · [Separate recordings and target matrix](translation-matrix.md) · [Contents](../README.md)

From a distribution folder use `.\bin\bledc.exe` on Windows or `./bin/bledc` on Linux in place of `bledc`. Pick unused output names.

~~~text
bledc measure languages tests --out report.json
bledc measure languages tests --case javascript
bledc measure vectors tests --compare tests
bledc measure vectors tests --out rebuilt
bledc measure languages rebuilt --compare report.json
~~~

`measure languages` takes two versions of each row in `reproduction.json`. Each changes the value at the one `~` in the template. It checks the sources against `observations.inputs.json` and compares the extracted arguments and typed values with `observations.expected.json`. It reads the source programs as data.

- The 13 groups have 82 profiles, two sources per profile, 33 kinds of operation and 768 observations. `--case` limits the selected work after checking the inventory of all pairs.
- It checks a new parse, restores the saved structure and requires exactly one change with the prescribed values in the tree. The two swapped trees and a tree with its contents erased must all differ from the actual parse.
- The operand must occur in the expected scope, and the opposite value must fail that check. The Python sample uses steps. The ladder case also checks contacts, connections and the output. Correct values alone cannot make a misplaced operand pass.

In `bled.public-profiles/1`, `different` lists failed IDs. Each `details` entry gives the changed path in `difference`. `matched_sources` and `matched_values` are separate counts. Exit codes are 0 for success, 1 for a measured mismatch and 2 for inconsistent inputs, an existing output or a mismatch with a saved report.

## Rebuild the fixtures

`measure vectors` reads `reproduction.json` (or `layer1_cases.json` in the older tree) and `layer2-results.json`. It checks saved Bled values, available reference results and totals before creating three files in a fresh directory. `--compare` compares JSON types, values and array order, ignoring object key order and formatting. Use the three files with `measure languages`. Rebuilding them again needs the original public records.

The old records report 75 reference matches. Apex, VBA, SAS, DAX and CUDA lacked their environment. RPG and PL/I had no external reference. This command starts no external runtimes. Results cover only the specified examples and edits. They do not establish general language compatibility or independent verification.

The development suite `language_checks` also rebuilds the 33 kinds separately in `tools/reproduction-vectors.bled`. That test program and its expected values stay outside the distributed compiler. See [NOTICE](../NOTICE) for provenance.
