# Rewrite a literal floating-point addition in a separate operation

[Operations and warnings](expressions.md) · [日本語](fold.ja.md)

`operation fold` can replace an addition that triggers exception 9 in the historical shared library with its literal sum. **This changes runtime behavior.** Ordinary compilation never applies this edit automatically. Review the changes and run the service checks before using the new operation.

## Try the example

Use fresh output names in the extracted kit. Use `bin/bledc.exe` on Windows.

~~~sh
bin/bledc operation example examples/notes.bled float-add --out original.bled
bin/bledc operation inspect original.bled --strict
bin/bledc operation fold original.bled
bin/bledc operation fold original.bled --out changed.bled
bin/bledc operation fold original.bled --compare changed.bled
bin/bledc operation inspect changed.bled --strict
bin/bledc operation example examples/notes.bled methods --compare changed.bled
bin/bledc operation replace examples/notes.bled changed.bled --out changed-notes.bled
bin/bledc replay changed-notes.bled --cases tests/notes.cases.json
~~~

The first `inspect --strict` exits with 3 for one warning. Without an output option `fold` previews the edit in memory. The `edits` array gives the path, original expression, resulting value, residual and binary representation. The `little_endian` string gives the result as eight hexadecimal bytes starting at the low end. The `input_sha256` and `sha256` fields refer to the original and new BLEX programs. The `unit_sha256` field refers to the new operation file.

Here `1.5 + (-0.5)` becomes `1.0`. The `methods` example writes `1.0` directly. Even a one-byte mismatch fails `--compare`. Use `operation replace` and `replay` to integrate and check the new operation with the same 18 public requests.

## Scope and limits

- Both sides of `bin("+", left, right)` must be numeric constants, possibly with sign reversal. At least one must use floating point. The scan covers the handler and helper procedures. It leaves variables, integer-only sums and function calls alone.
- The check concerns binary64 values after parsing. The input must already compile as BLEX. Its integer constants range from -2147483648 to 4294967295 before any sign reversal. When reconstructing the expression BLEX reads this field as a signed 32-bit integer. An ordinary positive constant above 2147483647 cannot round-trip and fails the path comparison before this edit. Writing 4294967295 there gives a reconstructed value of -1. The binary64 check also limits integer magnitude to 2 to the power 53. Floating-point magnitudes must be below 2 to the power 1022. The [TwoSum](../src/number_sum.bled) implementation adapted from Blood computes a residual. The check rejects a sum such as `0.1 + 0.2` that requires rounding in binary arithmetic. It cannot detect rounding of the original decimal text during input. Use integers in the smallest unit for monetary amounts.
- No eligible addition, an out-of-range operand, a rounded sum, an edit that exposes another nested addition, or a validation failure causes exit 2 before writing the result. The input remains in place.
- Bled validates the contract, expression numbers, regenerated BLEX, control paths and serialized operation. It preserves contract and expression numbers. Regeneration can affect whitespace, comments and ordering. The fold command executes no request and does not approve the operation.

See [NOTICE](../NOTICE) for origins and changes and [Blood-MIT.txt](../licenses/Blood-MIT.txt) for the license.
