# Edit an operation as three Bled source files

[日本語](parts.ja.md) · [Add an operation](editing.md) · [Check and run](operations.md) · [Overview](../README.md)

A whole service begins with `service 1;` and an extracted unit with `unit 1;`. Split a unit to work with one part at a time. A standalone flow starts with `flow 1 {` and uses the same Bled syntax as the service. It carries its own metadata. These commands do not need Python.

## Try the packaged examples

Replace `bledc` with `.\bin\bledc.exe` on Windows or `./bin/bledc` on Linux. Use fresh names for all outputs.

~~~text
bledc operation extract examples/notes.bled op_0000000a01 --out list.bled
bledc source split list.bled --out parts
bledc source join parts --compare list.bled
bledc contract check parts/contract.bled
bledc flow check parts/contract.bled parts/flow.bled
bledc decompile run parts/flow.bled --contract parts/contract.bled
~~~

| File | What it contains | What to review |
|---|---|---|
| `contract.bled` | HTTP entry, inputs, expressions, branches, audit and outputs | Check the route and output fields in `contract 1`. |
| `flow.bled` | Main procedure, helpers, contract ID and revision | Edit `main` inside `flow 1`. |
| `numbers.bled` | Names and numbers of the contract expressions | All numbers in `numbers 1` must match the values calculated from the contract. |

`source split` and `source join` compile the operation. Both run the contract, flow and inheritance checks, read the image back and compare execution paths. Splitting also rereads the parts and compares types and BLEX bytes with the original operation. `--compare` checks an existing output without writing. For split it checks the exact part bytes, including comments and spaces. For join it compares the regenerated unit with the destination.

## Change a two-item response to one

Save this simulated data as `two.json` outside `parts`.

~~~json
{"list_notes":{"status":0,"cols":["","[{\"id\":\"1\",\"title\":\"a\"},{\"id\":\"2\",\"title\":\"b\"}]"]}}
~~~

~~~text
bledc decompile run parts/flow.bled --contract parts/contract.bled --db two.json
~~~

Near the end of `parts/flow.bled`, replace `end "ok", dict([[c("items"), $rows]]);` with the following statement.

~~~text
end "ok", dict([[c("items"), sl($rows, c(0), c(1))]]);
~~~

~~~text
bledc decompile run parts/flow.bled --contract parts/contract.bled --db two.json
bledc source join parts --out shorter.bled
bledc operation replace examples/notes.bled shorter.bled --out updated.bled
bledc check updated.bled
~~~

The response now contains one item instead of two. Comparison with the original `list.bled` should fail after this edit. `operation replace` rechecks the whole project. Simulated execution does not connect to a database or sign the result.

For just the flow, use `view extract examples/notes.bled op_0000000a01 --out list-flow.bled` followed by `view apply examples/notes.bled op_0000000a01 list-flow.bled --out revised.bled`. `view run` and `view replay` can read the same Bled flow.

## Convert older files

~~~text
bledc source contract old.contract.json --out contract.bled
bledc source numbers old.exprno.json --out numbers.bled
bledc decompile to-bled old.flow.json --out flow.bled
bledc source flow flow.bled --out recovered.flow.json
bledc operation prepare contract.bled flow.bled --exprno numbers.bled --out rebuilt.bled
~~~

`source contract`, `source flow` and `source numbers` choose JSON or Bled by file extension. Conversion alone checks the shape, typed values and round trip. `decompile to-flow flow.bled --out recovered.json` needs no template. Continue to supply `--like` when reading the legacy editable text.

- Keep exactly the three files in a join directory, up to 16 MiB each and 32 MiB combined. An I/O failure during output can leave a partly written folder.
- `decompile run` checks `numbers.bled` next to a file named `contract.bled` when present. Use `--exprno` for other names. Conflicting tables are rejected.
- `emit` and `conform` accept contracts and flows in Bled. `conform` also accepts Bled in `--exprno`. The library name table is still JSON.
- Run `bledc measure parts examples/notes.bled examples/tickets.bled --out result.json` to exercise all 20 public operations and 60 parts. `typed_equal` compares values and types, `paths_equal` compares path reports, `binary_equal` compares BLEX bytes and `view_equal` checks the legacy text round trip. This is a local test with no independent verification or deployment approval.
