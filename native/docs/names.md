# Check public names

[日本語](names.ja.md) · [Compiler guide](../README.md)

`names` checks for collisions against fixed name tables and Bled's spelling rules. It leaves service sources, existing artifacts and deployment destinations untouched. The targets are `bled` (tool language), `c`, `cpp`, `swift`, `wgsl`, `hlsl` and `metal`.

```powershell
.\bin\bledc.exe names check c int size_t item
.\bin\bledc.exe names check bled count index1
.\bin\bledc.exe names project swift examples\notes --out notes.names.json
.\bin\bledc.exe names project swift examples\notes --compare notes.names.json
.\bin\bledc.exe names tool bled src --out compiler.names.json
```

The first example proposes changes for `int` and `size_t`. `names check` prints JSON and returns 3 when a change is proposed, 0 for a clean list, and 2 for invalid input. `project` checks each validated operation ID, input, expression, gate and branch name in a single proposed namespace. `origin` identifies the operation and category. Names in separate scopes may coexist in an actual program. `tool` reads tool-language sources and checks their function names. The entry point is `main(args)`.

## Plan changes for a list

Save this example as a UTF-8 `names.json`.

```json
{"target":"c","names":["int","bled_int","order-id","order_id","order_id"],"occupied":["bled_order_id"]}
```

```powershell
.\bin\bledc.exe names plan names.json --out proposal.json
.\bin\bledc.exe names plan names.json --compare proposal.json
```

The optional `occupied` array lists valid names already in use. Each list is limited to 8,192 items. An input name can use up to 1,024 UTF-8 bytes without NUL. A proposed name starts with an ASCII letter and uses letters, digits and single underscores within 128 bytes. Comparisons are case-sensitive.

The planner reserves all usable originals first, keeping the first occurrence of a duplicate. For empty names, long names, reserved words, invalid characters or collisions it proposes replacements in input order with `bled_` and a counter where needed. The example produces `bled_int_2`, `bled_int`, `bled_order_id_2`, `order_id` and `bled_order_id_3`. A record contains `given` for the original and `symbol` for the proposed name. An empty `reason` marks a name kept unchanged.

`plan`, `project` and `tool` return 0 on a successful plan and print the entire plan if no output option is supplied. `--out` writes a new `.json` file. `--compare` extracts the names again and compares all output bytes.

## Scope

The [tables](../src/name_sets.bled) adapt ten predicates in Blood's `pkg/abi`. They include standard C header names, Swift types and enum members, and selected shader types. HLSL uses widths from 1 to 4 and Metal from 2 to 4 with the corresponding matrix rules. Bled also avoids `attempt`, `embed` and `assets` in addition to its keywords and primitives. The conservative tables cannot guarantee acceptance by an external toolchain or future specification. Check proposals in the actual target context.
