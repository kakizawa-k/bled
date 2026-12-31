# Compile Bled to WebAssembly

[日本語](wasm-output.ja.md) · [Input language](library.md) · [Windows and Linux targets](objects.md) · [Getting started](../README.md)

## Run a function in a browser

Start in the Windows x64 distribution directory and choose a fresh output folder. `program wasm32` compiles a Bled function and emits a WebAssembly module and an HTML page containing that module.

```powershell
.\bin\bledc.exe program wasm32 tests\invoice.blib invoice --example 120,3,10 --labels subtotal,tax,total --out bill-web
.\bin\bledc.exe program wasm32 tests\invoice.blib invoice --example 120,3,10 --labels subtotal,tax,total --compare bill-web
```

Open `bill-web\index.html` in a browser with JavaScript and WebAssembly multi-value support. The page needs no web server, remote resources or Bled installation. Switch to English with **EN** and enter a unit price, quantity and percentage rate. The initial values 120, 3 and 10 produce a subtotal of 360, tax of 36 and total of 396. Expand **Module details and JSON** to read the result.

```json
{"values":[360,36,396],"stop":0,"fuel_used":40}
```

The calculation uses unsigned 32-bit arithmetic. Overflow wraps and division discards the remainder. This example is unsuitable for billing.

- `--example` takes comma-separated decimal integers in argument order. Each defaults to zero. Enter values from 0 to 4,294,967,295 without signs or extra leading zeros.
- `--labels` sets display names for the results. Supply one distinct Bled identifier per result. The defaults start at `out_1`. Input names come from the Bled declaration.
- `--fuel` limits the BLEX instruction count for each invocation. The accepted range is 0 through 30,000,000 and the default is 1,000,000. Large computations can briefly block the page.
- `--compare` regenerates the complete output from source and options and checks the existing directory file by file. The command does not sign or approve output.

## Embed the module

```powershell
.\bin\bledc.exe object wasm32 tests\invoice.blib invoice --out bill-module
.\bin\bledc.exe object wasm32 tests\invoice.blib invoice --compare bill-module
```

The `module.wasm` file is identical to the module emitted by `program wasm32`. The `layout.json` file records the export name, argument and result counts, function positions and lengths, and the mapping to BLEX instructions. Add the position table's `body_offset` to the function's file offset to find the start of the instruction's fuel check. The body starts with the local declarations.

Save this example as `example.mjs` beside the `bill-module` directory and run it with Node.js. No external package is required. Keep the output directory free of additional files when using `--compare`.

```js
import { readFileSync } from 'node:fs'
const bytes = readFileSync(new URL('./bill-module/module.wasm', import.meta.url))
const { instance } = await WebAssembly.instantiate(bytes, {})
const result = instance.exports.bled_u32_xinvoice(1000000, 120, 3, 10)
const [stop, fuel_used, ...raw] = result.map(v => v >>> 0)
console.log({ values: stop === 0 ? raw : [], stop, fuel_used })
```

## Calling convention and limits

The sole export is `bled_u32_x` followed by the original function name. All values are `i32`. JavaScript exposes a value with its high bit set as a negative number. Use `>>> 0` to recover the unsigned interpretation. Direct callers must check the argument types, count and ranges.

| Field | Meaning |
|---|---|
| Parameters | Fuel limit, then zero to eight inputs |
| Results | Stop code, fuel used, then zero to eight outputs |
| Stop codes | 0 success, 101 fuel exhausted, 106 zero divisor, 120 invalid fuel limit |
| On failure | Output slots are zeroed and the page displays no result. An invalid limit uses zero fuel. |

This backend accepts the same checked `.blib` functions as the [x64 arithmetic targets](objects.md). It excludes data declarations, requests, databases, memory operations and recursion. The module has no imports, start function, linear memory, tables or mutable globals. The compiler partitions each procedure into basic blocks and uses structured loops and conditional branches for control flow. Calls pass remaining fuel and propagate stops without partial results. The code payload is limited to 4 MiB.

The existing `bledc wasm run` input path accepts a separately restricted language. Its reader cannot load the general multi-value, structured control flow emitted here.

[Instructions](../src/wasm_emit.bled) · [Module assembly](../src/wasm_output.bled) · [Browser output](../src/wasm_browser.bled). The binary format follows the WebAssembly Core definitions of [values](https://webassembly.github.io/spec/core/binary/values.html), [instructions](https://webassembly.github.io/spec/core/binary/instructions.html) and [modules](https://webassembly.github.io/spec/core/binary/modules.html).
