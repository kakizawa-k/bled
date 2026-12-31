# Extract Wasm functions that do not access globals

[日本語](wasm-extract.ja.md) · [Shipping example](shipping.md) · [Guide](../README.md)

`wasm extract` reads a local WebAssembly file and creates a Bled BLX4 unit of integer functions. It keeps the function export names and indices. The report lists the excluded globals, exported memory names and SHA-256 of both the source and output. Omit the destination to inspect the report first. Extraction does not execute the input.

For a `shipping.wasm` built from `examples/shipping/shipping.rs` at Bled 08be9c29, try the following commands. On Windows use `bin/bledc.exe`. The final `eval` executes the generated Bled program.

~~~sh
bin/bledc wasm extract shipping.wasm
bin/bledc wasm extract shipping.wasm --out shipping.blx4
bin/bledc wasm extract shipping.wasm --compare shipping.blx4
bin/bledc wasm verify shipping.blx4
bin/bledc wasm run shipping.blx4 shipping_fee 4999
bin/bledc wasm run shipping.blx4 discounted_shipping_fee 5100 101
bin/bledc wasm compile shipping.blx4 discounted_shipping_fee --out shipping.bled
bin/bledc eval shipping.bled -- 5100 101
~~~

`shipping_fee` takes a subtotal. `discounted_shipping_fee` takes a subtotal and a discount. Both fees in this example are 600 yen. Use a fresh output name. `--compare` checks the extracted BLX4 bytes. Two modules differing only in excluded declarations can produce the same unit. Compare `source_sha256` as well to distinguish the original files.

## Scope

- Input size is limited to 1 MiB. The existing `wasm profile` integer checks apply to every function. Even one unsupported function prevents extraction.
- Extraction also accepts up to 128 i32 globals initialized with a single `i32.const` and `end`. It records mutability and initial value. Exported globals need a valid index. All export names must be unique ASCII identifiers up to 96 bytes, using letters, digits and underscores with a non-digit first character.
- The reader rejects global reads and writes, memory instructions, a start function and imports. Global values, memory export names and custom sections are left out of the BLX4 unit. Memory page limits are retained. The unit cannot reproduce the entire source module.
- `wasm translate` continues to reject section 6. Use `wasm extract` only for an explicit projection of the functions. Extraction carries no assertion of trust or behavioral equivalence for the original module.
