# Edit operations in Bled and test the service

[日本語](editing.ja.md) · [Service sources](services.md) · [Operation checks](operations.md) · [Overview](../README.md)

Use `unit 1;` for one operation and `service 1;` for the whole service. Both formats are UTF-8 `.bled` files in this research edition. Run these commands in `Bled-x64` on Windows. In the small kit use `.\bin\bledc-direct.exe`. Always choose a fresh destination.

## Add the five most recent items

~~~powershell
.\bin\bledc.exe new store.bled --resource items --run
.\bin\bledc.exe operation recent store.bled --out shop --run
.\bin\bledc.exe run shop --request shop\recent.request.json
.\bin\bledc.exe operation recent store.bled --compare shop
~~~

The first service has only `GET /items`. The next one adds `GET /items/recent` with the same tenant check and up to five results by descending ID. `--limit 3` is one possible override in the range 1 to 100. The fixture returns just the second item. Both operations can use expression 10000 since expression numbers belong to each operation. For a modified starter follow the general editing procedure below.

`recent` adapts the `examples/add_operation.py` tutorial. A new folder also receives three built-in fixtures named `request.json`, `recent.request.json` and `dev.db.json`. Extra input files stay at the source. `--run` uses mock data.

## Edit one operation

~~~powershell
.\bin\bledc.exe operation extract shop op_0000000002 --out recent.bled
.\bin\bledc.exe operation check recent.bled
.\bin\bledc.exe operation add store.bled recent.bled --out both.bled
.\bin\bledc.exe operation recent store.bled --compare both.bled
.\bin\bledc.exe check both.bled
~~~

`recent.bled` starts with `unit 1;` and contains a single `operation` block. Contract, expression numbers and flow use the syntax of a service. The compiler derives omitted expression numbers from the contract. A unit excludes the world, diagrams, mocks, file imports and tool functions. Its checks include schema and semantic rules, the generated image and bounded paths. The compiler also checks the whole project when integrating the unit.

For example, save a copy of `recent.bled` as `edited.bled`. Change the title and set both contract `rev` and flow `contract_rev` to 2.

~~~powershell
.\bin\bledc.exe operation replace both.bled edited.bled --out revision.bled
.\bin\bledc.exe impact both.bled revision.bled
.\bin\bledc.exe run revision.bled --request shop\recent.request.json --db shop\dev.db.json
~~~

- `add` requires a fresh ID. `replace` requires an existing ID. Before writing, the compiler updates four diagrams against the existing world and checks contracts, diagrams, routes, expression numbers and binary output. It compares every other operation's contract, flow, number table and emitted bytes with the original.
- Unchanged fields of retained elements keep provenance and annotations. Obsolete elements leave the diagrams. Additions to the world, such as tables and owners, require separate edits.
- A `.bled` destination gets the entire service. A directory gets the operation sources and diagrams. The editor orders object keys consistently. Comments, whitespace and arbitrary sidecars stay at the source. `--compare` reproduces the output and compares exact bytes and filenames, including unexpected files. The input stays untouched. An OS write error can leave partial output.

Prepare the same unit from a JSON pair with this command.

~~~powershell
.\bin\bledc.exe operation prepare shop\op_0000000002.contract.json shop\op_0000000002.flow.json --exprno shop\op_0000000002.exprno.json --compare recent.bled
~~~

## Check the case counts for every operation

~~~powershell
.\bin\bledc.exe test examples\tickets.bled --cases tests\tickets.cases.json --min-other 2 --out checks.json
.\bin\bledc.exe test examples\tickets.bled --cases tests\tickets.cases.json --min-other 2 --compare checks.json
.\bin\bledc.exe test examples\notes.bled --cases tests\notes.cases.json --min-4xx 2
~~~

The first two commands cover 14 operations and 56 cases. The last command exits with 1 because some operations have fewer than two 4xx cases. See `shortfalls` for IDs and `missing` for the classes below the target. Invalid input, unexpected behavior and mismatched reports exit with 2.

To extend the original examples, repeat `--cases` for up to 64 files and 32 MiB total in command-line order.

~~~powershell
.\bin\bledc.exe test examples\notes.bled --cases tests\notes.cases.json --cases tests\notes.additional.json --min-4xx 2
.\bin\bledc.exe test examples\tickets.bled --cases tests\tickets.cases.json --cases tests\tickets.additional.json --min-4xx 2
~~~

The new files add eight unauthenticated requests and two incorrect HTTP methods. In these 84 cases, all 20 operations have at least two 4xx and one successful response. The mock context uses the marker `A` in the first column for the signed-out cases. Each new case forbids all application-specific expression calls.

Use an array of 1 to 4,096 cases. Specify a `request` with `method` and `path`, and an expected `status` from 200 to 599. Supply unique names if using `name`. An optional `id` must agree with dispatch. Add `db` for fixture responses, `contains` for a required response substring and `must` or `never` for required or forbidden expression calls in the selected operation. Only `stop` 0 is eligible. Use `replay` for other stops or lower-level tests that directly select a handler.

~~~json
[
  {"request":{"method":"GET","path":"/items"},"status":200,"must":["list_items"]},
  {"request":{"method":"GET","path":"/items/recent"},"status":200,"must":["recent_items"]}
]
~~~

The thresholds count distinct normalized combinations of operation, request and fixture definitions per handler. Distinct definitions can exercise the same path.

| Option | Status range | Default minimum |
|---|---|---:|
| `--min-success` | 200–299 | 1 |
| `--min-other` | 300–599, including server errors as in the two groups of the original tickets example | 0 |
| `--min-4xx` | 400–499, excluding server errors | 0 |

All executions, including repeated definitions, count towards `cases`, `statuses`, `instructions`, `calls` and the counts per expression number. The report includes a fingerprint of the full trace. Requests, responses and fixture values stay out of the report. The budget is 30 million instructions per case, 100 million total, and 16 MiB for the trace. Case counts give no guarantee of branch coverage. This command uses no live database, network, signing, approval or cached verdicts.
