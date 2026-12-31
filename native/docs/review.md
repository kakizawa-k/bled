# Review an operation and try a change

[日本語](review.ja.md) · [Service sources](services.md) · [Getting started](../README.md)

Start in the distribution folder. `PROJECT` can be a JSON project directory or a `service 1;` source file. Use a fresh path for each output.

## Inspect the steps supplied by a contract

```powershell
.\bin\bledc.exe ir show examples\notes op_0000000a03
.\bin\bledc.exe ir export examples\notes --out before.json
.\bin\bledc.exe ir verify examples\notes.bled before.json
```

For note deletion, look at `gate` in `main` and the `list_in` check before the write. The first selects a decision produced by `authz`. The second checks ticket roles against the contract. Follow `apperr` to the 403 response and its message, then follow the permitted path to `dbwrite` and the category and action in `audit`. At runtime the role checks use values cached at entry. This is a semantic view. It omits instruction layout and runtime values.

Each operation in `bled.ir/1` has `main`, `procs`, `authz`, `gates` and a non-default success `status` or null. `source` is the SHA-256 of canonical JSON for the contract, flow, expression numbers and common definitions. `image` is the SHA-256 of the operation's BLEX. All operations pass through project checks first. Verification compares JSON values, types and array order and reports the location of the first difference. Exit 0 means a match, 1 a difference and 2 invalid input. This representation is read-only. Signing, approval and full package comparison are separate operations. The record contains names and literals.

## Try one edit in the mock runtime

```powershell
.\bin\bledc.exe view extract examples\notes op_0000000a01 --out list.txt
.\bin\bledc.exe view run examples\notes op_0000000a01 list.txt
.\bin\bledc.exe view replay examples\notes op_0000000a01 list.txt --cases tests\notes.cases.json
```

Change `"items": rows` at the end of `list.txt` to `"items": flow.sl(rows, 0, 1)`. Then run these commands.

```powershell
.\bin\bledc.exe view run examples\notes op_0000000a01 list.txt
.\bin\bledc.exe view apply examples\notes op_0000000a01 list.txt --out edited.bled
.\bin\bledc.exe run edited.bled --db examples\notes\dev.db.json
.\bin\bledc.exe ir verify edited.bled before.json
```

Only the first of two fixture rows is returned and the comparison reports a difference. Changing just the key to `documents` violates the contract and compilation stops with `F51`. With `view run` the route must select the operation being edited. Give an actual path such as `--path /notes/5` for routes with parameters. `view replay` exercises the entire service with the edit applied. The compiler checks both the original service and every operation in the edited service. The mock runtime uses the regenerated BLEX. Mock fixtures stay outside the `.bled` file.

## Exchange text with the legacy editor

```powershell
.\bin\bledc.exe view export examples\notes\op_0000000a01.flow.json --out editable
.\bin\bledc.exe view import editable\flow.py.txt --meta editable\meta.json --out result.flow.json
```

`view export` and `view import` exchange a single flow. The text uses a bounded Python-like grammar from the original Bled editor. Reading it never invokes a Python interpreter. `view apply`, `view run` and `view replay` derive metadata from the original checked project and reject external metadata. No database, key or network is involved. Use `--trace` only for synthetic data as it records call arguments.

## Compare a generated operation

```powershell
.\bin\bledc.exe compile examples\notes.bled --out notes-out
.\bin\bledc.exe explain paths examples\notes.bled notes-out\op_0000000a01.blex
.\bin\bledc.exe explain paths examples\notes.bled notes-out\op_0000000a01.blex --also notes-out\op_0000000a02.blex --json
.\bin\bledc.exe compare examples\notes.bled notes-out
```

`explain paths` reloads the contract and flow and matches the BLEX operation by ID. Paths and events on a path start at 1. Array positions such as `contract.exprs[0]` start at 0. An event index counts observations, independently of source lines. The first mismatch is classified by branch, input, permissions, expression, audit, response or another event. The diagnostic omits the actual conditions and argument values.

Exit 0 requires both modeled path equality and identical bytes. Exit 1 reports a difference. Exit 2 means invalid input or an inconclusive check. With `--json`, repeat `--also` for up to 128 files including the first. Reports preserve input order and any mismatch yields exit 1. Paths model zero and one loop iteration. Even if paths agree, a different re-emission gives `bytes`. Use `compare` to check every file. These commands confer no approval or signature.

`explain seal 34` describes the original signature verifier's status. The catalogue covers 31, 33, 34, 35 and 36. It does not open a store or key. JSON always includes `checked: false`.
