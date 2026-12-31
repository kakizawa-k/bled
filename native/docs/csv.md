# Read and write CSV and TSV

Convert a CSV file with a header to JSON in column order. Every field stays a string, including identifiers such as `001` and very large integers.

```text
bledc text csv prices.csv --header --out prices.json
bledc text csv prices.csv --header --compare prices.json
bledc text csv-write prices.json --header --tsv --out prices.tsv
bledc text csv prices.tsv --header --tsv --compare prices.json
```

For example, start with the following input.

```csv
id,name,note
001,apple,"red,green"
002,orange,"about 3"" across"
```

The result in `prices.json` includes the header.

```json
[["id","name","note"],["001","apple","red,green"],["002","orange","about 3\" across"]]
```

- `--header` requires unique, nonempty column names and a consistent row width. Omit it to accept rows of different lengths.
- The default delimiter is a comma. Use `--tsv` for a tab. CR, LF and CRLF end records and remain unchanged inside quoted fields. Double an internal quote to escape it. A blank record is `[]` and one empty field is `[""]`. The reader skips a single leading UTF-8 BOM. The writer quotes a first field that starts with a BOM.
- The writer ends records with LF. `--compare` checks the exact output bytes. Conversion preserves values and order but may change the original quoting and record endings. Outputs must be new files. To generate CSV or TSV from JSON, supply an array of rows with only string fields.
- Supply UTF-8 input up to 16 MiB. The output limit is 32 MiB. Each decoded field can hold up to 1 MiB. Limits are 65,536 rows, 4,096 fields per row and 524,288 fields in total. CSV diagnostics count lines and file byte offsets from one. Split output over 16 MiB before using it as input again.

The converter does not evaluate field contents. Import columns as text in spreadsheets that might interpret values as formulas.

[Adaptations from Blood](../NOTICE) · [Text locations](text-locations.md) · [Contents](../README.md)