# Export a saved source unit

[日本語](input-units.ja.md)

Try these commands from the standard distribution. The sample JavaScript fragment tests whether an amount is at least 100. Choose new filenames for outputs.

~~~powershell
$c = ".\bin\bledc.exe"
& $c ingest read javascript tests\fee.js.txt --output fee.json
& $c ingest check fee.json
& $c ingest verify javascript tests\fee.js.txt fee.json
& $c ingest export fee.json --to sql -o fee.sql.txt
& $c translate javascript tests\fee.js.txt --to sql --out from-source.sql.txt
(Get-FileHash fee.sql.txt).Hash -eq (Get-FileHash from-source.sql.txt).Hash
if (Test-Path -LiteralPath fee-input.json) { throw "fee-input.json exists" }
Set-Content -LiteralPath fee-input.json -Value '100' -Encoding ascii
& $c ingest observe javascript tests\fee.js.txt fee-input.json
~~~

The file comparison returns `True`. The final observation returns `true`. Select a single output option from `-o`, `--output` and `--out`. Bled evaluates the supported amount comparison. It does not execute JavaScript. Each source and single observation input is limited to 256 KiB.

| Command | Result |
|---|---|
| `ingest read` | Creates a `bled.source/1` unit from source text |
| `ingest verify` | Parses the actual source and compares the saved tree including scalar types. A mismatch returns `NG` and exit status 1 |
| `ingest check` | Reconstructs a spelling of a saved tree and compares it with a fresh parse. The original source is outside this check |
| `ingest export` | Reconstructs and checks the tree, identifies a supported observation and writes target text |
| `ingest observe` | Prints the result for one JSON input. Use `observe` for a batch of inputs |

`check` and `export` accept up to 8 MiB of input. This edition reconstructs `bled-fragment` from ordered tokens with the required line breaks, `bled-pattern` from registered templates and their operands, `bled-flow` from an editable flow and `xml` from the supported XSLT and Ladder Diagram namespaces. Reconstruction can change whitespace and comments. A tree alone cannot prove where the source came from. Use `verify` first when the original is available.

Trees from other parsers and forms that cannot be reconstructed can be rejected. Use `ingest read` on the original with this edition. Supported observations and target combinations are bounded. These translations do not cover arbitrary programs. Review output before use.

In `translate --batch REQUESTS.json --out RESULTS.json`, give either `language` and `source` together or `unit` with the complete saved JSON object. Optionally supply `targets` as an array of target names. Batch input is limited to 2 MiB and 1 to 256 entries. The compiler rechecks operation names and operands in saved units before using them.
