# Wrap a long line and check the result

[日本語](wrap.ja.md) · [Edit a contract and flow](parts.md) · [Contents](../README.md)

`source wrap` splits long lines after commas. It reads both versions in memory and checks that they produce the same code or data before writing. It never runs the input program. Keep your original file.

## Try the bundled examples

Replace `bledc` with `.\bin\bledc.exe` on Windows or `./bin/bledc` on Linux. Give `--out` a fresh file name. To check an existing file against the exact output bytes, use `--compare`.

~~~text
bledc new fee.bled --tool
bledc source wrap tool fee.bled --columns 50 --out narrow.bled
bledc source wrap tool narrow.bled --columns 50 --compare narrow.bled
bledc operation extract examples/notes.bled op_0000000a01 --out list.bled
bledc source wrap unit list.bled --columns 48 --out readable.bled
bledc source wrap service examples/notes.bled --columns 80 --out notes-new.bled
bledc source split list.bled --out parts
bledc source wrap flow parts/flow.bled --columns 40 --out short-flow.bled
bledc operation prepare parts/contract.bled short-flow.bled --exprno parts/numbers.bled --compare list.bled
~~~

| Source kind | What gets compared |
| --- | --- |
| `tool` | The complete BTO1 image of one self-contained tool with `fn main(args)` |
| `unit` | Operation data and its BLEX 3 bytes |
| `service` | Service data and complete bundle bytes |
| `contract`, `flow`, `numbers` | The parsed data for that kind. A part on its own gives `compiled: false`. Use `operation prepare` with all three to check the program. |

The result includes `added_breaks`, `remaining_long_lines`, the source and output SHA-256 digests, and `stable` for a repeat pass. `unchanged` is true when the original file already matches. A passing comparison gives no approval or guarantee about program behavior.

## Width and line breaks

The default width is 88. Choose 32 to 320. The count uses Unicode scalar values. Screen columns can differ. UTF-8 input and output must each fit in 8 MiB. The formatter leaves quoted text and line comments intact. Deep indentation or a long literal can leave lines above the target. Inserted breaks follow the local LF, CRLF or CR convention. A file with no trailing newline still has none after conversion. A new break and indentation replace any spaces or tabs immediately after the comma.

In the optional text view, `view export` wraps lines longer than 100 characters inside brackets only. `view import` reads the supported syntax as data. For example, inserting `while` on line four triggers a refusal naming line four and `While`. This does not use a Python runtime.
