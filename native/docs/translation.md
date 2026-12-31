# Emit an observation in another language

[日本語](translation.ja.md) · [Usage](../README.md) · [Reading fragments](grammars.md) · [Target profiles](../library/targets.json)

Run the following in a distribution directory to translate a JavaScript function testing whether an amount is at least 100 to a SQL fragment with the same comparison. The compiler never executes the source or generated text.

```powershell
.\bin\bledc.exe translate list
.\bin\bledc.exe translate javascript tests\fee.js.txt --targets
.\bin\bledc.exe translate javascript tests\fee.js.txt --to sql --out fee.sql.txt
Get-Content -Encoding utf8 -LiteralPath .\fee.sql.txt
```

The result is `SELECT :amount >= 100;` and a newline. Each destination must be a new file. A requested, unsupported conversion exits with code 2. To use the portable build, replace the initial executable with `.\bin\bledvm.exe .\bin\bledc.bto`.

## Conditions on inputs and outputs

- `list` lists all 82 target profiles. `--targets` reports only those available for this source and these operands. Integer ranges, comparison operators, bindings and precision can affect the result.
- `ingest` reads the source and uses the same observation plan as `observe`. The 33 basic operations are extended with 10 others including currency totals, signed rounding, sample quantiles, curvature, byte order and register fields. The [alternate input forms](../library/patterns.json) cover 99 shapes across 54 languages. A `bled-pattern` tree records a full match of fixed surrounding text and typed, range-checked parameters. CRLF and LF and a single final newline are supported. Equivalent whitespace or rewrites can fall outside the profile.
- Specialized writers run in the order set by `src/target_order.bled`. A default syntax or a bounded alternative may apply if none match. Coverage is limited to the stated observations. No general cross-language runtime or type equivalence is claimed. Bled also handles requests for Python output itself.
- Translation uses no database connection, shell, external compiler or equipment control. Review generated text and its input contract in isolation before considering its use with any live data or equipment.

## Multiple requests

```json
[
  {"language":"javascript","source":"function free(amount) { return amount >= 100; }","targets":["sql","xslt"]},
  {"language":"cmake","source":"set(WORKERS 8)","targets":["ruby","perl"]}
]
```

`translate --batch requests.json --out results.json` writes `language`, `kind`, `args` and `outputs` for each record in order. Omitting `targets` tries all 82 profiles. A known target lacking a representation is omitted from `outputs`. Invalid sources and unknown or duplicate target names reject the entire batch before producing any output. Limits are 1–256 requests, 2 MiB of input, 256 KiB per source and about 16 MiB of output.

## What the tests compare

The `translations` CTest compares the native and portable tools using [164 basic cases](../tests/translation.inputs.json), [180 alternate cases](../tests/patterns1.inputs.json) and [144 additional cases](../tests/patterns2.inputs.json). The reference hashes cover output presence and every output string from the original Bled writers supplied with prespecified observation plans. Across 488 inputs and 82 target profiles, 20,109 pairs had output and 19,907 were unsupported. Another check compares 190 observed values for [24 additional examples](../tests/collections.inputs.json). This test does not run external parsers, execute the target output or provide independent third-party verification.

## Move an observation into Bled

`lower` creates an editable standalone Bled program or a BTO1 file for the Bled VM. Subsequent compilation needs neither a C++ compiler nor Python.

```powershell
.\bin\bledc.exe lower javascript tests\fee.js.txt --out fee.bled
.\bin\bledc.exe build-tool fee.bled --out fee.bto
.\bin\bledvm.exe fee.bto tests\amounts.json
```

The result is `[false,false,true,true]`. The start of `fee.bled` includes this function.

```text
fn observe(x) {
    return obs_int(x, 0, 2147483647) >= 100;
}
```

Edit `>=` to `>`, then use `build-tool fee.bled --out revised.bto`. The result at 100 changes. Use `direct.bto` as the first command's destination to generate and compile in a single invocation.

Here is a set of computations originally written in different languages. Keep the [definitions](../tests/pricing.sources.json) separate from the [inputs](../tests/pricing.inputs.json).

```powershell
.\bin\bledc.exe lower --group tests\pricing.sources.json --out pricing.bto
.\bin\bledvm.exe pricing.bto --list
.\bin\bledvm.exe pricing.bto eligible tests\amounts.json
.\bin\bledvm.exe pricing.bto --batch tests\pricing.inputs.json
.\bin\bledvm.exe pricing.bto --licenses
```

The `--group` JSON object maps 1–256 names to records containing exactly `language` and `source`. Names are ASCII identifiers of up to 96 characters, beginning with a letter or underscore. Limits are 2 MiB of combined definitions, 256 KiB per source and 2,048 observed values per name. The generated program accepts an input file up to 1 MiB for a single observation, or 2 MiB for a group, with an output budget of about 4 MiB. A single program takes an input list. A group's `--batch` mode accepts a map of names to lists.

The compiler selects the required functions and their dependencies from five of its own library files, including input checks, output and license support. Running a generated program requires only `bledvm.exe`, the new `.bto` and an input file. Only execute tools built from trusted sources. BTO1 is the tool format. It cannot serve as a BLEX 3 HTTP application or an approved release.
