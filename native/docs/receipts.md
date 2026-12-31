# Project the effect of additional deduction records

[Direction checks](alternates.md) · [日本語](receipts.ja.md)

The bundled direction matrix lacks runtime evidence for certain RPG, PL/I and SAS deductions. `measure receipts` checks supplied observations and shows which cells would change if the records were accepted. **It cannot establish the origin of a record or whether a run occurred.** It starts no external runtime and never updates a publication.

~~~sh
bin/bledc selftest receipts --root .
bin/bledc measure receipts tests receipts.json --out projection.json
bin/bledc measure receipts tests receipts.json --compare projection.json
~~~

Run from the extracted kit. Use `bin/bledc.exe` on Windows. The first command creates test-only records in memory and exercises all eight subsets of the three dialects. It sets `synthetic` to true. The other commands require your own records. You can also supply an empty JSON array `[]`, in which case no cell should change.

## Input

Use a UTF-8 JSON array up to 1 MiB with at most one record per dialect. Keep the original program, version and observation logs separately. Omit any record for which no observations exist. Keep credentials out of the runtime descriptions.

| Field | Contents |
| --- | --- |
| `id`, `kind`, `method` | One of `rpg`, `pli` or `sas`, the behavior `subtract` and the method `separate-run` |
| `source_runtime`, `output_runtime` | Runtime and version used for each side. Names begin with `IBM i ILE RPG`, `IBM Enterprise PL/I` or `SAS` |
| `source`, `output` | Arrays of lowercase hexadecimal SHA-256 values over the original UTF-8 bytes of each program, in deduction order 7 then 8 |
| `inputs_sha256` | SHA-256 over the exact bytes of `[-1,0,6,7,8]` with no whitespace or newline |
| `source_values`, `output_values` | Two rows, for deductions 7 and 8. Each row holds five observed integers. Booleans and floating-point values are invalid |
| `control` | A separate deduction of 9 with the six fields below |

The control contains `deduction`, `inputs`, `source_sha256`, `output_sha256`, `source_values` and `output_values`. Supply the integer 9 and the ordered inputs `[-1073741824,-1,0,8,9,10,1073741824]`. The observations on each side are a flat array of seven integers. Bled reconstructs and reads both the authored program and the output generated from PL/SQL for all three deductions. It checks the bytes, deduction, inputs, values, version labels and exact record fields.

## Results

`original_counts` and `original_sha256` identify the original table. `changes` lists affected directions with their previous and proposed marks. `if_accepted` is the conditional matrix. `paired` gives the directions with paired evidence for this specific deduction. Unrelated behaviors such as selecting rows in SAS remain outside that conclusion.

`conditional` is true. `approved`, `verified_origin` and `publication_updated` are false. Missing required data or unbound source records stop the check before output. Runtime provenance and independent testing remain separate tasks.

## Public SAS batch observation tests

`bledc measure receipts --sas-log LOG SCHEMA VALUES` reads three local UTF-8 files of up to 1 MiB each. It requires a single release, one successful completion marker, no SAS error line, one numeric NET column and one integer. It prints only the release and observation with local status. It has no output option, invokes no vendor runtime and cannot publish a receipt. `bled-dev test --only data` includes positive and negative protocol tests.

`bled-dev test --only data` checks 64 directions across eight synthetic formats with zero, one and two dialects supplied. `bled-dev run selftest receipts` checks eight combinations and 117 refused records. In a separate process `bled-dev run dev receipt-tables` renders both languages before and after the supplemental record in memory and reads all 6,724 directions in each of the four documents. It checks that only 68 directions change and that damaged headings are detected. Neither the synthetic inputs nor the tables are published or counted as new external runs.
