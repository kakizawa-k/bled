# Build a shipping calculator in Bled

[日本語](shipping.ja.md) · [Build a tool project](tool-project.md) · [Guide](../README.md)

Enter an order subtotal and a discount in yen. The discounted subtotal stops at zero. Shipping is free from 5,000 yen and costs 600 yen below that threshold. `--shipping` uses the rule from the public `examples/shipping` in Bled. The default starter keeps its 7,000 and 500 yen settings.

## Run it

Start in the unpacked kit. Use either the Windows or Linux commands and choose fresh directories. On Linux, use an extractor that preserves executable permissions.

~~~powershell
.\bin\bledc.exe new orders --tool-project --shipping
.\bin\bledc.exe test orders --tool
.\bin\bledc.exe build orders --tool --out dist
.\bin\bledc.exe build orders --tool --compare dist
Expand-Archive -LiteralPath .\dist\win64.zip -DestinationPath .\receipt
.\receipt\Bled-executable\bled-app.exe 5100 101
~~~

~~~sh
bin/bledc new orders --tool-project --shipping
bin/bledc test orders --tool
bin/bledc build orders --tool --out dist
bin/bledc build orders --tool --compare dist
unzip dist/linux64.zip -d receipt
receipt/Bled-executable-linux/bled-app 5100 101
~~~

The last command prints `fee_yen=600 total_yen=5599`. A discount of 101 yen leaves 4,999 yen. Adding 600 yen for delivery brings the total to 5,599 yen.

| Subtotal and discount arguments | Output |
|---|---|
| `5100 99` | `fee_yen=0 total_yen=5001` |
| `5100 100` | `fee_yen=0 total_yen=5000` |
| `5100 101` | `fee_yen=600 total_yen=5599` |
| `5100 5101` | `fee_yen=600 total_yen=600` |
| `4294967295 0` | `fee_yen=0 total_yen=4294967295` |

Enter two decimal integers in 0..4,294,967,295. Each argument is limited to 11 bytes including an optional leading `+`. Fullwidth digits, fractions, whitespace and minus signs are rejected. The original form `native 5100 100` is also available. `--amounts 4999 5000` prints one fee per line with no discount. `--orders 5100 101 5100 100` takes successive subtotal and discount pairs. A batch holds at most 128 amounts or 64 orders. A single bad value prevents any receipt output.

## Edit the project

- `src/fee.bled` validates amounts, applies the discount and computes shipping. `src/receipt.bled` builds receipts and `src/main.bled` parses arguments. `bled.json` lists the source and test files.
- Five tests in `tests/prices.bled` check 74 public subtotals and 142 orders with a separate calculation. They also cover input limits, argument forms and a receipt with a 17 yen charge. The inputs are fixed and expected results are recomputed. Test functions stay out of the executable.
- Change `return 600;` to `return 17;` and the tests fail. Keep the input data, check the affected prices and totals against the intended change, and update the tests before building to a fresh directory. With a 101 yen discount on 5,100 yen, the new line reads `fee_yen=17 total_yen=5016`.

Bled compiles fee and receipt logic into one program. This example omits the legacy Python worker bridge. It does not build Rust or C, load external modules, store orders or collect payments.

## Public regression tests

`bled-dev run dev shipping --self` recomputes charges and receipts from 74 subtotals and 142 discounted orders shared with the public Bled tests. It checks the digests of the recorded reference results. Bled parses a 484-byte Wasm input built from the public Rust example without executing that module. It projects the two arithmetic exports to Bled, runs five project tests and 18 virtual invocations, and checks that an incorrect fee rule blocks execution. This needs no original tools, Rust or Python process.

In a trusted private directory on each host, use `bled-dev shipping Orders` with a new directory name. This runs the real CLI for extraction, bindings, project creation, tests, builds, repeat comparisons and input rejection. The driver checks both target archives against fresh builds. Only the fixed example regenerated for the local OS can run, with 18 invocations among 30 actions.

- Recheck saved records with `bled-dev run dev shipping win64 --verify Orders`, substituting `linux64` for a Linux run.
- With both runs accessible, use `bled-dev run dev shipping compare WIN_ORDERS LINUX_ORDERS`. This repeats each host's checks and compares input, projected unit, bindings, build manifest, both ZIPs and native results. Saved programs are never launched during comparison.

`dev shipping --self` also changes both 600-yen constants to 599 and requires the original project tests to stop the build. Separate prefixes allow both versions in one program, producing totals of 5,599 and 5,598 yen. It checks duplicate rejection, original input preservation and the `calc_sub_floor(5100,101)` example returning 4,999.
## How the receipt is computed

The built-in price example computes the net subtotal once per order, then supplies it to `shipping_fee` and `receipt_from_net`. The existing `receipt(subtotal,discount,fee)` still accepts a caller-supplied fee. With `--rates` the projected discount function receives the original subtotal and discount separately. Its result determines the fee, even if it differs from `shipping_fee(net)`.
