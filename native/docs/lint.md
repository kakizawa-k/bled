# Check tool source before execution

[日本語](lint.ja.md) · [Build the compiler](system.md)

Run `lint tool` on a collection of Bled tool files containing a single `fn main(args)`. Alternatively, give a directory containing the `.bled` files as direct children. For contracts and flows use [migration review](migration-review.md). This analysis does not execute the program. It treats `embed assets` as a declaration and skips the asset contents.

~~~text
bledc lint tool example.bled --out lint.json
bledc lint tool example.bled --strict --compare lint.json
bledc lint tool --source-dir src --entry hw_mock --entry wi_arg --entry wi_product --entry wi_signed --entry wi_shift --entry wi_rotate --entry wi_count --strict
~~~

Run the last example from the `native` source root. The seven additional roots are functions used by generated HTTP simulations and Wasm tools. Provide one `--entry` per extra root. Duplicate or undefined names are errors. With just `main` those seven functions appear as TL07.

| Code | Finding | What to check |
|---|---|---|
| TL01 | A statement follows an exit | Inspect the first unreachable statement in that block |
| TL02 | No read of a binding | Check the parameter, local or iterator. Prefix an intentionally unused name with `_` |
| TL03 | A computed value is discarded | Consider using the result. Calls with unknown effects are excluded |
| TL04 | The result of `attempt` is dropped directly | Decide how to handle captured failures |
| TL05 | A path through a `test_` function can skip a check | Check that each path executes a direct `require` statement |
| TL06 | The condition passed to `require` is a boolean literal | Identify what should be tested |
| TL07 | A function is unreachable from the specified roots | If another program uses it, add the corresponding entry |

With `--strict` the exit status is 1 for findings and 0 otherwise. Without it a completed inspection exits with 0. Bad syntax or options and report mismatches produce status 2. `--out` requires a new `.json` file. `--compare` requires identical bytes including the final newline. Findings include the input path and a one-based line number. String literal contents are omitted.

These are advisory checks. The analysis considers both branches and allows zero loop iterations. It does not infer constant conditions or the effects of a callee. TL05 gives no credit for checks inside helpers. A return or direct `fail` ends a path. Sequential and alternative path composition use logic adapted from [Blood test checks](../NOTICE). This command neither evaluates the tests nor authorizes a service.
