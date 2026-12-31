# Write a service in one source file

[日本語](services.ja.md) · [Getting started](../README.md)

A UTF-8 `.bled` source starting with `service 1;` contains operation contracts, flows, expression numbers, the world and its figures. This research format is separate from the `fn main(args)` tool language. Services have no file imports, macros or access to tool functions.

## Try one operation

From the distribution directory, choose new output names.

```powershell
.\bin\bledc.exe new store.bled --resource products --run
.\bin\bledc.exe check store.bled
.\bin\bledc.exe compile store.bled --out store-out
.\bin\bledc.exe compare store.bled store-out
.\bin\bledc.exe paths store.bled
```

The first command defines `GET /products` with a login gate and tries it with temporary mock replies. The main flow reads as follows.

```text
main {
  set user = ctx();
  set rows = rows("list_products", [ga($user, "tenant_id")], ["text", "text"]);
  end "ok", dict([[c("items"), $rows]]);
}
```

`$user` and `$rows` refer to locals. `c("items")` is a string constant. Put SQL in the `list_products` expression of the contract. The flow supplies the expression name, arguments and column types. Both source formats use the same checks for outputs, branches, audit, permission gates and figures. The mock data from `--run` is transient. To repeat the request with editable mock replies, use the following.

```powershell
.\bin\bledc.exe new store-data --resource products
.\bin\bledc.exe run store.bled --request store-data\request.json --db store-data\dev.db.json
```

## Add a second operation

Run `bledc operation recent store.bled --out both --run` to add a recent-products list for the same tenant and try the new project. To work with other handlers follow [Edit and test operations](editing.md).

## Exchange existing definitions

```powershell
.\bin\bledc.exe source export examples\notes --out my-notes.bled
.\bin\bledc.exe compile my-notes.bled --out notes-out
.\bin\bledc.exe compare examples\notes notes-out
.\bin\bledc.exe source import my-notes.bled --out restored-notes
.\bin\bledc.exe compare restored-notes notes-out
.\bin\bledc.exe replay examples\tickets.bled --cases tests\tickets.cases.json
```

`source export` validates, serializes and re-parses the definitions and figures. `source import` writes a new directory, recompiles it and checks the bundle, index and figures. Whitespace, comments and JSON key order may change. Requests, mock databases, runtime files and signatures are excluded. Definitions, including SQL and note fields, are preserved. Review them for sensitive information before sharing.

## Syntax

- After the header, write `operation op_0000000001 { contract { … } numbers {…}; flow { … } }` for each operation. Omit `numbers` to use default expression numbers. Finish with `world {…};` and `figure name {…};` entries. To update figures use `figures emit` on a JSON project.
- Ordinary contract and flow fields take the form `name JSON;`. Line comments start with `//` between terms. Embedded JSON values follow strict JSON. Quote names containing punctuation as JSON strings.
- A flow has `main { … }` and `procs { proc name(parameters) { … } }`. Expressions use `function(…)`, `$local`, arrays and JSON values. Include the final `;` in `if condition { … } else { … };` and `for name in expression { … };`. Supply extra metadata with `with {…}` after a step or before the body of a procedure.
- Limits are 16 MiB of source, 4,096 operations, 100,000 steps in total, 48 levels of block nesting and 64 of expression nesting. Other stages have additional limits. All output remains unsigned.

[Reader](../src/service_read.bled) · [Writer](../src/service_write.bled) · [Starter](../src/new.bled)
