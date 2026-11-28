# Moving a Rust shipping fee to Python

A shop charges ¥600 for orders below ¥5,000 and offers free shipping from ¥5,000. The calculation lives in [shipping.rs](shipping.rs). The example compiles that file twice. One build runs natively. Bled translates the other build from WebAssembly into a binary unit, verifies the unit, lifts the exported function into a flow procedure and passes that flow to its existing Python writer. The resulting function runs in ordinary CPython.

## Reproduce the comparison

From the repository root with Rust 1.94.1 on PATH and Python 3.12:

```sh
rustup target add wasm32-unknown-unknown
python -X utf8 -B repro/rust_shipping.py
```

| Subtotal (yen) | Native Rust | Bled VM | Generated Python |
|---:|---:|---:|---:|
| 4,999 | 600 | 600 | 600 |
| 5,000 | 0 | 0 | 0 |
| 5,001 | 0 | 0 | 0 |

The script checks 74 inputs against all three implementations and the stated fee rule. They include zero, both ends of the threshold, the largest `u32`, and 64 reproducible random inputs. To keep and inspect the generated file, run:

```sh
rustc --edition=2021 --crate-type=cdylib --target wasm32-unknown-unknown -C opt-level=s -C panic=abort examples/shipping/shipping.rs -o shipping.wasm
python -m bled wasm translate shipping.wasm -o shipping.unit
python -m bled wasm to-python shipping.unit --entry shipping_fee -o shipping.py
python -c "from shipping import shipping_fee; print(shipping_fee(4999))"
```

## What the bridge accepts

The adapter reads the selected export from the verified unit. It takes its constants, operands, comparison and branch destinations from the instructions. The Python writer checks that its output reads back to the same flow. Rust 1.94.1 compiles this threshold to `4999 < arg0`, which explains the spelling in the generated Python.

The supported input is a Python integer in the Rust `u32` range (0 through 4,294,967,295). The caller supplies the export name and this unsigned interpretation. The adapter handles one-argument integer functions with the supported comparison and two-way selection instruction sequence. Its inputs and result choices can be constants or the argument. Arithmetic, loops, calls, memory accesses and other compiler instruction layouts are outside this profile and cause a refusal. Source variable names and comments cannot be recovered from these instructions.

[日本語](README.ja.md)
