# Self-tests with the public examples

[日本語](selftest.ja.md)

Run in an unpacked kit. On Windows use `.\bin\bledc.exe` for `bin/bledc`. For a source build use `--root` with the Bled checkout that contains the examples and reference results.

```sh
bin/bledc selftest
bin/bledc selftest examples --root . --out examples.json
bin/bledc selftest shapes examples/notes.bled --out shapes.json
bin/bledc selftest shapes examples/tickets.bled --operation op_0000000c01
bin/bledc selftest changes examples/notes.bled op_0000000a01 --from 1 --limit 8 --out changes.json
bin/bledc selftest changes examples/notes.bled op_0000000a01 --from 1 --limit 8 --compare changes.json
```

- `selftest` remains the quick startup check. `examples` rebuilds notes and tickets. It checks the shared library of 143 procedures, all 20 operations and their bundles, 150 paths, 74 simulated requests and 194 calls. It tests for a missing assignment in bulk delete and a changed length limit from 50 to 51. It also edits a private copy of the library to return 400 for validation errors and checks that only the four expected responses out of 18 in notes change.
- `shapes` puts `unknown_x` into one object at a time in each contract and flow and checks that the schema rejects it. The public examples contain 319 and 749 locations. The SHA-256 for `locations_sha256` covers the list of paths in traversal order with sorted object keys. Use `--operation` to restrict the check.
- `changes` applies candidates in `conform plan` order. It recalculates the digest of the contract, flow, expression numbers and procedure names with annotations removed. It checks the original digest against the operation bytes. Both `from` and `through` are inclusive and start at 1. The default is the first 100 candidates. Continue at `through + 1` until `total`. Annotations and edits with no effect have separate counts. The SHA-256 in `results_sha256` covers the ordered array of [candidate number, lowercase hexadecimal digest] for effective edits, encoded as UTF-8 JSON without spaces or a final newline.

Input files stay unchanged. Reports go to stdout or `--out`. Use `--compare` instead of `--out` to check a previous report including the final newline. A pass returns 0. A missed case or a range with no effective edit returns 1. Invalid input, an execution error or a comparison mismatch returns 2. Narrow the operation or range if the work limit is reached. These checks use no database or signing key. Independent review and approval remain separate.
