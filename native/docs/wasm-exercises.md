# Check 32-bit integer operations in WebAssembly

Start in an empty directory. Use the actual path to `bledc`. Bled constructs a Wasm module with one pure function per operation. The checks need no external Wasm engine or Python.

```text
bledc wasm test-ops --only i32.div_s --out division.json
bledc wasm test-ops --only i32.div_s --compare division.json
bledc wasm test-ops --module edges.wasm
bledc wasm test-ops --only i32.div_s --cases division-inputs.json
bledc wasm run edges.wasm i32_div_s --cases division-inputs.json
```

The first command checks all 34 × 34 input pairs for signed division. Expect 1,121 values, 34 zero divisors and one overflow from dividing the most negative integer by −1. The instruction is `i32.div_s` and its exported function is `i32_div_s`.

Use `--module` by itself to save all 31 exports. For a single operation, `--cases` saves the arguments, expected stops and values. Replay that file after conversion. A development kit with the BTO interpreter can also check the compiled program.

```text
bledc wasm compile edges.wasm i32_div_s --out division.bto
bledvm division.bto --cases division-inputs.json
```

## Check the whole set

```text
bledc wasm test-ops --out operations.json
bledc wasm test-ops --compare operations.json
```

Omit `--only` to run 29,104 checks across six unary and 25 binary operations. The edge values match `int_edges(32)` in the original Bled `repro/wasm_entry_ops.py`. They include zero, sign and shift boundaries, 8-bit and 16-bit boundaries, and alternating bit patterns. Expect 28,967 values, 136 division or remainder operations with a zero divisor, and one signed division overflow.

Bled converts Wasm to BLX4, reads it back and verifies the structure. It converts each function to a Bled library, runs it in BLEX and compares the result with BLX4 stack evaluation. BLEX stop 106 is reported as 112 only after confirming overflow. Exhausting fuel fails the check. Both paths share some arithmetic primitives.

Each `results_sha256` hashes the concatenated results in ascending argument order, first argument outermost. Each record consists of one stop byte followed by four little-endian value bytes. The value field is zero for a trap. Comparison includes the final newline. Output files must be new.

This covers [WebAssembly instructions](https://webassembly.github.io/spec/core/binary/instructions.html) `0x45–0x4f`, `0x67–0x78` and `0xc0–0xc1`. It excludes i64, floating point, branches and memory access. It exercises a fixed set of functions and inputs. It cannot establish correctness for arbitrary modules or inputs.

[Call converted functions](wasm-bindings.md) · [Contents](../README.md)
## Repeated checks

Each operator uses a fixed library and arity. The test first verifies a BLEX adapter with zero arguments of the required arity. For each input it still emits a binary and checks its header, digest, rows, data and instructions. Only the 32-bit values in the first one or two `push` instructions may differ, and they must match the input. This lets the test reuse the control flow and stack depth checks within that operator.

`wasm test-ops --compare operations.json` also runs the regular verifier on every input and checks the complete parsed representation, values, stops and instruction counts against a second execution. Ordinary `lib run` and verification of imported BLEX or Wasm do not use this optimization.

`bled-dev test --only wasm` checks 15 separate faults in the header, rows, instructions and arguments. Except when testing the digest itself, the test rebuilds the header for the changed data. It requires the intended rejection and then checks the original input again.
