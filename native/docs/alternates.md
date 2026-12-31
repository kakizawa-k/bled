# Directions covered by additional examples

The [primary report](directions.md) checks one behavior per profile. Use the following commands in the extracted kit to examine further examples and see which behaviors have recorded matches. Use `bin/bledc.exe` on Windows.

```sh
bin/bledc measure variants tests --out pairs.json
bin/bledc measure directions tests --all --out directions.json
bin/bledc measure directions tests --all --from javascript --to sql
bin/bledc measure directions tests --all --from rpg
bin/bledc measure directions tests --all --compare directions.json
```

The `fixtures` in `pairs.json` have 68 recorded source pairs. The three `pending` pairs lack source runs. Each pair changes an operand from 7 to 8. Six earlier batches supply 12 other pairs in areas including science, embedded code and documents. Bled rebuilds the source and syntax fingerprints, input vectors, observations and both outputs. Target evidence must agree on language, behavior, test inputs and both output fingerprints. No external runtime is launched.

## Reading the report

The primary examples show matches in 3,457 directions. The six batches bring this to 3,460. The 68 additional pairs add 2,469 matches. None of the last three pairs adds a match. The table includes same-language output.

| State | Directions | Meaning |
| --- | ---: | --- |
| ✓ | 5,929 | Both runs agree for at least one example pair |
| S | 280 | Source evidence missing |
| T | 220 | Target evidence missing |
| B | 13 | Evidence missing for both sides |
| – | 282 | No output pair |

Inspect `confirmed_kinds` to see the behaviors with matching records. For instance the JavaScript to SQL direction includes `query-values`. The `non_predicate` flag identifies 1,304 directions with a confirmed behavior other than a predicate. This is evidence about specific examples. It cannot establish coverage of every behavior or arbitrary programs. The pending rows give reasons for missing observations. Both `--from` and `--to` filter after the complete check. A supplemental `layer3-net-runtime` directory lies outside this snapshot and causes the check to stop.

## Historical syntax

```sh
bin/bledc ingest syntax tests verilog example.v --out tree.json
bin/bledc ingest syntax tests --batch inputs.json --out checked.json
```

For `example.v` use the first fixture's `sources[0]` saved as UTF-8. Batch input takes the form `[{"language":"verilog","source":"…"}]` with actual source text. Supply 1 to 2,048 entries, up to 256 KiB per source and 1 MiB of source text overall.

`tests/template-syntax.json` describes the node shapes and terminal spans of 99 forms in 54 profiles. Terminal values are read from the given bytes. The `backend` field uses the historical parser name for compatibility. This command requires no Python, Tree-sitter or Lark installation. The regular `ingest read` keeps its compact Bled tree. These bounded forms cannot parse arbitrary programs. See [NOTICE](../NOTICE) for origins and generation notes.
