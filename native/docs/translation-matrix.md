# Find the available outputs for a specific source

[日本語](translation-matrix.ja.md) · [Translation](translation.md) · [82 input profiles](reproduction.md) · [Contents](../README.md)

Work from a distribution folder. Replace `bledc` with `.\bin\bledc.exe` on Windows or `./bin/bledc` on Linux. Choose a fresh name for `matrix.json`.

~~~text
bledc measure translations tests --out matrix.json
bledc measure support matrix.json --from javascript --to sql
bledc measure support matrix.json --case 1
bledc measure support matrix.json --to sql --out sql.json
bledc measure translations tests --compare matrix.json
~~~

The first command parses 577 source snippets and tries each of 82 output writers. It compares the emitted target sets, arguments, actual output text and omissions with previously collected test data. No source snippet or target program is executed.

| One-based case | Input | Emitted | Unsupported |
|---|---|---:|---:|
| 1–164 | Two public examples per profile | 7,446 | 6,002 |
| 165–488 | Additional operations | 12,663 | 13,905 |
| 489–577 | Edited values, operators and names | 2,370 | 4,928 |
| Total | 577 cases × 82 writers | 22,479 | 24,835 |

For example, 21 of 24 JavaScript samples have SQL output. Three do not. In `details`, `case` uses the index above. `emitted_to` lists available targets and `unsupported` lists the rest. Use identifiers from `bledc translate list` for `--from` and `--to`. A single `--case` shows all available and unsupported targets for one example. A result for one case does not establish general language support or behavior in external runtimes.

## Reproducibility and storage

[translation-reference.json](../tests/translation-reference.json) contains the expected counts and digests. These come from the older Bled writers called on plans specified ahead of time. The digest covers sorted-key JSON with one final LF. The input data has a separate digest. In the development source tree, `tools/translation-variants.bled` regenerates the 89 edits. Expected results stay outside the compiler.

In `bled.translation-matrix/1`, `rows` follow input order and `targets` are sorted by identifier. Starting both indices at zero, `row × 82 + column` identifies a cell. `runs` contains the maximal consecutive ranges with output. Each integer stores the start in its low 16 bits and the length minus one in the remaining 16 bits. Bled adapts [six range functions](../src/translation_runs.bled) from Blood. This local report has its own format and cannot be used as a Roaring interchange file.

`measure support` checks order, bounds, overlap, counts and digests before querying a saved result. The digest can catch an editing mistake. It cannot authenticate the publisher. To recompute the result use `measure translations` with `--compare`. Exit status is 0 on success, 1 for differences from the reference groups and 2 for malformed input, a mismatch with a saved report or an existing output destination.

## Seven profiles recorded on a separate host

~~~text
bledc measure recordings tests --out records.json
~~~

The original results include 75 external matches, five environment gaps and two missing references. The separate record covers the seven gaps. The command checks profile order, both source digests, plans and 66 current Bled observations against that public record. DAX and CUDA had a recorded match. Apex and SAS lacked an environment. RPG and PL/I had no external reference. Both VBA inputs were refused. This local self-test makes zero new reference runs. See [NOTICE](../NOTICE).
