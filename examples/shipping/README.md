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

## Compare the discount in Rust and C

The Rust [shipping.rs](shipping.rs) and C [shipping.c](shipping.c) files implement the same `discounted_shipping_fee` function. Deduct the discount from the subtotal and apply the free-shipping threshold to the balance. A discount exceeding the subtotal leaves a zero balance and a 600-yen fee.

| Subtotal | Discount | Balance | Shipping fee |
|---:|---:|---:|---:|
| 5,100 | 99 | 5,001 | 0 |
| 5,100 | 100 | 5,000 | 0 |
| 5,100 | 101 | 4,999 | 600 |
| 5,100 | 5,101 | 0 | 600 |

With Node.js (CI uses 22), Clang for the native and wasm32 targets, and the WebAssembly linker installed, run:

```sh
python -X utf8 -B repro/discount_shipping.py --clang clang
```

For each source, both writers consume the flow lifted from the same verified Bled unit. The script runs the four generated files in separate CPython and Node.js processes and checks each against its native source, the Bled VM and the expected fee. It reports a count for each route. The [five-layer status table](../../docs/translate.md) records the scope.

To keep the files, run these commands from the repository root. Use the Rust compilation line or substitute the commented Clang line for C. The remaining commands apply to both.

```sh
rustc --edition=2021 --crate-type=cdylib --target wasm32-unknown-unknown -C opt-level=s -C panic=abort examples/shipping/shipping.rs -o shipping.wasm
# clang --target=wasm32-unknown-unknown -std=c11 -Os -ffreestanding -nostdlib -Wl,--no-entry -Wl,--export=discounted_shipping_fee examples/shipping/shipping.c -o shipping.wasm
python -m bled wasm translate shipping.wasm -o shipping.unit
python -m bled wasm to-python shipping.unit --entry discounted_shipping_fee -o fee.py
python -m bled wasm to-javascript shipping.unit --entry discounted_shipping_fee -o fee.mjs
python -c "from fee import discounted_shipping_fee; print(discounted_shipping_fee(5100, 101))"
node --input-type=module -e "import {discounted_shipping_fee} from './fee.mjs'; console.log(discounted_shipping_fee(5100, 101))"
```

## What the bridge accepts

The adapter reads the selected export from the verified unit. It takes its constants, operands, comparison and branch destinations from the instructions. The Python writer checks that its output reads back to the same flow. Rust 1.94.1 compiles this threshold to `4999 < arg0`, which explains the spelling in the generated Python.

Pass one or two Python integers in the unsigned 32-bit range (0 through 4,294,967,295). The caller chooses the export name and this unsigned interpretation. The adapter supports argument-slot reads and writes, constants, wrapping subtraction, unsigned less-than, equality, and the binary instruction sequence for selecting one of two values. Subtraction is reduced modulo 2³², preserving the intermediate value even when the discount exceeds the subtotal. Other layouts, including loops, calls and memory accesses, are refused. Source variable names and comments cannot be recovered.

## Layer 4: place an order through the generated shipping module

[The Rust order CLI](order.rs) accepts a subtotal and a discount in whole yen. The native mode calls the existing Rust fee function. The Python mode starts a fresh isolated CPython process for one order and calls the function generated from that same Rust source. Both modes use the same Rust code to calculate the invoice: subtract the discount with a floor of zero, then add the returned fee. The receipt is printed only after the fee call succeeds. Bled is needed at generation time. The Python worker runs with its site packages disabled.

| Subtotal | Discount | After discount | Fee (both modes) | Invoice (both modes) |
|---:|---:|---:|---:|---:|
| 5,100 | 99 | 5,001 | 0 | 5,001 |
| 5,100 | 100 | 5,000 | 0 | 5,000 |
| 5,100 | 101 | 4,999 | 600 | 5,599 |
| 5,100 | 5,101 | 0 | 600 | 600 |

On Windows x64 with Rust 1.94.1 and CPython 3.13.12, all 142 input pairs produced the expected fee **and** invoice through both modes. With a missing Python executable the order returned exit code 1, wrote `shipping_python_start_failed` to stderr and left stdout empty. A missing module and an invalid fee reply also produced no receipt, with distinct errors. A test module returning 17 yen changed the receipt to a 17-yen fee and a 5,016-yen invoice on the 101-yen discount case. This checks that the Rust caller uses the worker's actual reply.

Run `python -X utf8 -B repro/order_shipping.py` from the repository root with the Rust `wasm32-unknown-unknown` target installed. It rebuilds the order CLI and generated Python module in a temporary directory. To place one order manually, first generate `fee.py` with the Rust commands above, then run:

```sh
rustc --edition=2021 examples/shipping/order.rs -o order
./order native 5100 101
./order python 5100 101 python fee.py
```

A separate clean checkout of implementation commit `6c46162` rebuilt the module and checked 82 independently selected orders on Windows x64. Both backends matched its independent oracle on all 82. The check detected both an incorrect worker fee and a changed threshold in the comparison rule.

This example covers a synchronous local subprocess and one receipt per invocation. It does not measure checkout throughput or exercise payment, persistence or recovery.

[日本語](README.ja.md)
