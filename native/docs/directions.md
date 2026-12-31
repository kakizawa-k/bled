# Compare source and target programs with recorded results

[日本語](directions.ja.md) · [Code generation by case](translation-matrix.md) · [Source profiles](reproduction.md) · [Contents](../README.md)

For each of 82 source profiles, take the first program and a second one that changes a single operand. Try each of 82 target profiles. The compiler checks fresh output against published records without launching a target runtime. A result here applies only to these examples.

## Run from the extracted kit

Replace `bledc` with `.\bin\bledc.exe` on Windows or `./bin/bledc` on Linux.

~~~text
bledc measure directions tests --from javascript --to sql
bledc measure directions tests --from plsql --to sas
bledc measure directions tests --from rpg
bledc measure directions tests --to python
bledc measure directions tests --out directions.json
bledc measure directions tests --compare directions.json
~~~

The first example translates a JavaScript threshold test to SQL. Both sides have execution records. The second translates PL/SQL subtraction to SAS and reads the output back into Bled. SAS execution remains unconfirmed. Use a new file for `--out`. Run the same computation with `--compare` to check the exact bytes.

## Results for the first program pair per profile

| Code | Evidence checked | Directions |
| --- | --- | ---: |
| ✓ | Both source and target recordings agree with the fresh observations | 3,457 |
| S | Source execution unconfirmed, target recording matched | 172 |
| T | Source recording matched, target execution unconfirmed | 85 |
| B | Code generated, both runtime records missing | 9 |
| – | This source pair has no output for the target | 3,001 |
| Total | 82 × 82 | 6,724 |

The 3,723 generated pairs give 7,446 programs. Code T includes nine subtraction pairs for RPG, PL/I and SAS. A true `reimport_only` identifies these cases. Bled parses the emitted text and checks the operands 7 and 8, the observations and both source digests.

## Recomputing the table

- Read `reproduction.json`, `observations.inputs.json` and `observations.expected.json`. Parse 164 programs, compute 768 values and require sensitivity to each operand change.
- Check the inventory order, inputs, observations and recorded provenance in `layer3-evidence.json`. Verify a diagnostic for a missing environment or reference.
- Compare 68 additional records in `layer3-domain-evidence.json` and 356 pattern records in `layer3-pattern-evidence.json` and `layer3-workstation-pattern-evidence.json`. Six directions appear in both groups. Check each group and count the direction once. Reject missing, duplicate or unused records and different observations.
- `base` contains the original examples with the 68 additional records. `cells` also includes pattern and reimport results. `routes` identifies the evidence used. `program_pairs_sha256` covers the sequence of source IDs, target IDs and two output fingerprints. Filters `--from` and `--to` select rows after validation.

This table covers the first example for each format. The legacy final count also includes other input programs. Treat the records as read-only comparison data. This procedure does not authenticate their provenance, provide independent verification or approve deployment.

## Recalculate published observations

In a kit root run `bled-dev run dev records --out checks.json`, then use `--compare checks.json` to repeat the calculations. `--self` exercises the built-in controls. A match does not authenticate the old inputs or their publisher.

`--input FILE.json` takes a request with `kind` (`cell` or `rung`), `source` (at most 65,536 bytes) and `inputs` (at most 2,048 entries). For a cell request supply zero-based row and cell pairs. The reader accepts only a literal table in the root template of XSLT 1.0, with tr, td, colspan and limited text markup. Out-of-range coordinates give null. Dynamic instructions are rejected.

For a rung, the C source must match the public form returning Start or Enable. Each input is a list of scans with boolean Start and Enable values. Include an optional `stream` with one 0 or 1 per line to check the observed result, preserving scan order and empty batches. Extra, missing and different values fail. No external language runtime is started.

`posting-round` and `currency-total` handle signed rounding and single-currency totals using the two public source forms in `tests/layer3-banking-examples.json`. Use an integer rate from 1 to 100 and amounts in minor units with absolute values up to 10,000,000. A posting pairs a three-letter uppercase currency with an amount. Up to 128 inputs and 128 rows per ledger are allowed. An optional `stream` takes one signed decimal integer per input. The command assembles both test wrappers in memory and returns their SHA-256 values. No external COBOL or ABAP runtime is started.

## Build settings and recorded values

`dev records` regenerates four output forms for GNU Make and checks them against the published observations. The command reads neither the environment nor a Makefile. With `--input FILE.json` set `kind` to `make-variable`, `source` to one literal declaration such as `WORKERS := 7` or the empty string, and `inputs` to an array of variable names. An empty value differs from an undefined name. Optional `captures` take one string per name containing BLED_BEFORE, BLED_AFTER and BLED_VALUE once each.

For `make-predicate`, `make-fee` and `make-echo-if` provide `settings` in place of `source`, with `op` (> or >=), integer threshold `n` and, for a fee, `yes` and `no`. Supply at most 128 inputs as integers or decimal strings up to ten digits within 0 through 2,147,483,647. Optional `captures` take one `RESULT=[...]` observation per input. Running GNU Make and testing its launch environment remain separate.

## Embedded outputs

`register-field`, `ring-next` and `decode-u16` use the C, C++ and Rust expressions in `tests/layer3-embedded-examples.json`. Five-bit fields start at bits 0 through 27. Ring masks are 1, 3, 7, 15, 31, 63, 127 and 255. The two-byte decoder accepts both byte orders. An optional `stream` supplies one unsigned decimal integer per line.

The reader handles the fixed emitted forms of up to eight instructions for x86, Arm and RISC-V. It models two-byte inputs at page offsets 1 and 4094 and rejects reads beyond those two bytes. This is a Bled calculation. No native machine code, external compiler or emulator runs.

## Quantiles and second differences

Use `sample-quantile` or `grid-curvature` with `dev records --input FILE.json`. Supply `source` in the R or Julia form in `tests/layer3-science-examples.json`. Choose 0, 25, 50, 75 or 100 percent, or a spacing of 1, 2, 4 or 8. The `inputs` array accepts up to 2,048 rows of up to 128 quarter-unit samples each, within ±1,000,000. Only quantiles allow `null` samples. An empty or all-missing sample gives a null quantile.

An optional `stream` contains one number or `NA` per line for R, or one JSON array per line for Julia. Optional `awk` captures contain a string per row. Put each second difference on its own line, or use an empty string for fewer than three samples. Bled checks integer arithmetic on quarter units against its floating-point calculation. The published cases also check the emitted SQL and AWK text. This step does not launch R, Julia, SQLite or GNU awk.

## Row and graph observations

`bled-dev run dev rows` rechecks generated text and published results for seven profiles. Use `--self` for controls without fixtures and `--input FILE.json` for custom checks.

```json
{"kind":"graph-nodes","target":"ruby","settings":{"op":">=","n":7},"inputs":[[{"id":"B","amount":9},{"id":"A","amount":7}]],"stream":"[[\"A\",\"B\"]]"}
```

Choose `filter-rows`, `graph-nodes`, `bindings`, `select`, `awk`, `echo-if` or `outdated`. The first six use `op` and `n`. Add `table`, `field` and `projection` for `select`, or one-based `fieldno` and `printno` for `awk`. For `outdated` supply just `prerequisite`. At most 128 datasets and 256 rows, triples or lines per dataset are accepted.

Targets are `ruby`, `php`, `perl`, `hcl`, `nix`, `python` and `javascript`. The first three kinds also support `sql`. Only `filter-rows` supports `powershell`. Optional `stream` holds recorded output as text, normally a JSON result array. For Terraform, JSON-encode the string once more. For SQL, supply one array of rows per dataset, each row containing a single text column. Bled checks types, order, multiplicity, values and generated source fingerprints. This command starts no database or external interpreter.

### Lua captures

With `target` set to `lua`, the returned `inputs` and optional `stream` use typed frames. The tags `n`, `t` and `f` represent null, true and false. `i7:` is an integer, `d0x1p+0:` a float, `s3:山` a three-byte string, `a2:tf` a two-item list and `o1:s1:xi7:` a one-entry map. Lists preserve order. Duplicate keys fail validation. The input limit is 131,072 bytes and 32 levels of nesting. Bled compares the captured types and signs without executing text.

## Precision, rounding and ranges

`bled-dev run dev amounts` checks 24 published comparisons. Use `--self` for boundary and refusal checks, or `--input FILE.json` for custom data. The `stream` capture is optional.

```json
{"kind":"decimal-fit","target":"ruby","settings":{"digits":3,"scale":3},"inputs":["0","-0.999","1"],"stream":"[true,true,false]"}
```

`decimal-fit` checks precision up to 18 digits, including declarations with zero integral digits. `rounded` checks carry into a new digit. Both require strings, and only `decimal-fit` permits negative amounts. `fee` checks thresholds and fees, `block-store` and `grid-store` check write bounds and `quantum` tests the published example's index limit. All support `javascript`. All except rounding and the index check also support `python`. The precision check additionally supports `ruby` and `php`. Target names select generated text for comparison. No external runtime is used.

### Comparing scalar observations

`bled-dev run dev scalar --out scalar.json` checks source digests and observations for eight operations across 33 languages. Its 206 combinations cover 412 published records before and after a change. Use `--self` for boundary and negative controls, or `--input request.json` with a request such as

```json
{"kind":"derivative","target":"rust","settings":{"n":3},"inputs":[0.1,2],"stream":"0.30000000000000004\n6.0\n"}
```

An optional `stream` usually supplies one observed result per line. Bash and CMake use `BLED_INTEGER=` or `BLED_BOOLEAN=` tags, with an additional leading `-- ` for CMake. These two, T-SQL, Power Query and Modelica integer or Boolean profiles accept up to 128 inputs. Swift, TypeScript and HDL accept 256, Modelica voltages accept 32 and other profiles accept 4,096. Real values must be finite and bounded. Whole real results normalize to integers. Boolean values remain distinct. The comparison runs no generated programs, so it cannot attest to the calling convention or actual compiler behavior.

Register captures use a JSON array of unsigned 32-bit words. HDL uses `BLED_SCALAR=` markers. XSLT accepts a canonical result such as `<result type="integer">2</result>`. SQL represents Boolean values by 0 or 1. XPath numbers use real notation such as `2.0`. Power Query accepts a one-record array with `Status` and `Output`. A Modelica current capture uses CSV with indexed columns starting at `voltage[1]`, `positive[1]` and `negative[1]`. Voltages are multiples of one sixteenth in ±1,024, and the CSV limit is 131,072 bytes.

### XML, lookups, tables and vectors

`bled-dev run dev markup --out records.json` compares both variants of 26 combinations covering ten operations. It starts no external language implementation or GPU. With `--input input.json` you can check a single case such as

```json
{"kind":"nodes","target":"php","settings":{"root":"doc","child":"row","field":"qty","n":7,"op":">="},"inputs":["<doc><row qty=' 007 '> <text>東京</text> </row></doc>"],"stream":"[[\" 東京 \"]]"}
```

XML selectors check direct children, signed decimal attributes, empty elements and descendant text including whitespace. DTDs are rejected. Names in other namespaces do not match. A `variable` returns a string, an `attribute` returns an integer, and absent keys return `null`. A `position` or `pixel` has four numeric components. The `javascript` profile accepts integer tokens for integral components. The `stream` is optional. Lookups accept up to 128 keys and 32,768 bytes. Other inputs accept up to 4,096 items and 131,072 bytes. Expansion is bounded to 65,536 vectors and the result to 1 MiB.

### Threshold comparisons

`bled-dev run dev predicates` compares the recorded inputs, Boolean types, order and generated source hashes for two settings on 32 profiles across 31 targets. `--self` runs internal controls, including injected faults. For `--input case.json` use a request such as

```json
{"kind":"predicate","target":"plpgsql","settings":{"n":9,"op":">"},"inputs":[9,10],"stream":"boolean|f\nboolean|t\n"}
```

Omit `stream` to compute Bled values only. Pass arrays as JSON encoded in the stream string. CSS uses pairs of strings for the computed match and opacity, GLSL and HLSL use four integer channels, SPARQL uses `type` set to `ASK` with `askAnswer` and Cypher uses a single `matched` column. GPU captures include all output words, including one additional workgroup. Inputs are nonnegative signed 32-bit integers, except for CSS `bounded-predicate` in −16 through 15. Limits are 512 for HDL, 4,096 for machine targets, GPUs, graphics, SQL, XPath and AWK and 128 for the others. No generated code or foreign engine runs. Results do not establish reproducibility in a foreign runtime.

### Checking the public evidence validators

`bled-dev limit 120 4096 dev evidence --out evidence.json` recomputes the 82 primary profiles and additional inputs, then changes one field at a time in memory. This covers `>` and `>=`, incompatible targets, emitted Apex without execution evidence, reversed results, input and syntax hashes, and missing runtime names. Each fault must fail for the expected reason in the actual comparison functions. Use `--compare evidence.json` to repeat and compare. The original files are read only. No foreign tools run. The Bled observer also handles the generated Python comparison.

### Preparing Apex, RPG and PL/I probes

`bled-dev run dev vendor all --out probes` generates the `original` and `changed` pair for each of three languages from public fixtures. Use `apex`, `rpg` or `pli` in place of `all` to select one pair. Output uses LF by default. Supply `--crlf` for the previous Windows line endings. `--compare probes` regenerates the files and checks their names and bytes. `--self` tests the calculations, precision constraints and change detection in memory. These probes are never submitted or executed.

### Instruction, circuit and graphics observations

`bled-dev run dev devices` recomputes 136 results across 22 profiles with two public inputs each. An example for `--input case.json` follows.

```json
{"language":"arm","source":"add w0, w1, #7","inputs":[{"w1":4294967295}],"encoding":[32,28,0,17],"stream":"[6]"}
```

Optional `encoding` is a little-endian byte array for the one instruction in the x86, Arm and RISC-V examples. Omit `stream` to compute values only. Most captures are JSON arrays in a string. TLA+ uses a Boolean tuple, Alloy uses `SAT=` lines, ladder and ST use 0/1 lines, Verilog-AMS uses voltage and source current pairs, and Modelica uses an array of CSV strings containing initial derivatives. These are bounded models and capture comparisons. No devices or external engines run.

### Comparing all 82 public input profiles

`bled-dev run dev reference --out refs.json` recomputes 768 values from 164 inputs for the 82 public profiles. A bad capture for each input must also fail. `--compare refs.json` regenerates the result for comparison. The `historical` counts preserve the original gaps, unavailable environments and declined execution.

```json
{"language":"javascript","source":"function free(amount) { return amount >= 7; }","inputs":[6,7,8],"stream":"0\n1\n1"}
```

Save this example to `probe.json` and run `bled-dev run dev reference --input probe.json`. The `stream` field is optional. Most predicates use 0/1 lines, integer results use decimal lines, ABAP uses `hit` and `end`, Apex and Power Query include status in JSON, and Make uses an array of exit codes. The comparator covers the public fixture subsets and launches no external runtimes.
