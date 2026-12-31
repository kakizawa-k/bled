# Review contracts and test one change at a time

[日本語](faults.ja.md)

A valid contract can differ from its reviewed version. In tickets, deleting a ticket follows the deletion of its messages. A change that drops the ordering can still be valid contract syntax. A baseline shows the exact expression and field that changed.

## Compare two contracts

Start in the extracted standard distribution. Keep the earlier contract intact. The example compares a copy. Use new names for `REVIEW.json` and `result.json`.

~~~powershell
$c = ".\bin\bledc.exe"
$old = ".\examples\tickets\op_0000000c0b.contract.json"
if (Test-Path -LiteralPath REVIEW.json) { throw "REVIEW.json exists" }
Copy-Item -LiteralPath $old -Destination REVIEW.json -ErrorAction Stop
& $c contract check REVIEW.json --against $old --out result.json
& $c contract check REVIEW.json --against $old --compare result.json
& $c impact examples\tickets examples\tickets --contracts
~~~

`contract check NEW.json --against OLD.json` validates both contracts and compares all fields of the same operation ID. It ignores object key order and formatting whitespace while preserving array order and scalar types. It matches `exprs`, `gates` and `branches` by key and records order changes under `$sequence`. The exit status is 0 for identical contracts, 1 for valid changes and 2 for an invalid contract or mismatching IDs. Previous approvals never carry over.

| Path | Area | Review question |
|---|---|---|
| `exprs → delete_ticket → after` | `order` | Does the required deletion order still hold? |
| `idempotency` | `retry` | How will the operation respond to a repeated request? |
| `gates`, `enforces` | `access` | Who can perform the operation? |
| `reads`, `writes` | `storage` | Which storage objects changed? |

The report gives field paths, change types and SHA-256 digests of the normalized contracts. It includes selected details for ordering and retries. It omits SQL text and request bodies. `impact BEFORE AFTER --contracts` builds both projects and adds `contracts` to the existing impact report. New or removed operations remain under `added` and `removed`. Changes to the contracts of shared operations appear under `contracts.modified`.

## Run the 38 public checks

~~~powershell
& $c measure faults examples\tickets tests\tickets.faults.json --out faults.json
$LASTEXITCODE
& $c measure faults examples\tickets tests\tickets.faults.json --from 28 --limit 1
~~~

In single-file or direct kits, set `$c` to the appropriate executable and use `examples\tickets.bled` in place of `examples\tickets`. The individual-contract example above uses the standard distribution.

The first invocation returns **1**. Of 38 changes, 36 are rejected at the requested stage. `EX3-28` changes deletion order and `EX3-32` changes retry policy. Both pass the ordinary contract check. Comparing the original binary and rebuilding the project catch them. The 38 fixed checks are scored independently of the optional `--against` comparison.

An unmodified control must pass first. Each change gets its own in-memory copy. The five probes are `contract`, `flow`, `conform`, `figures` and `chain`. The last probe uses the same shared library, rebuilds all operations, paths, the bundle and figures and compares all operation binaries to the originals. It performs no store writes or approval checks. SQL, external commands and the changed binaries are never executed.

- `OK` means the intended stage caught the change, `OTHER` means only other stages caught it, and `HOLE` means no stage did. A deliberate edit to an annotation can yield `HOLE`. Use public test data only. Results include the start of each rejection reason.
- Exit 0 means every selected change earned `OK`. Exit 1 reports any `OTHER` or `HOLE`. A failed precondition, a failed control, a broken plan or a report mismatch returns 2. `selected_ok` describes the selected range. `complete` means the entire set ran. `ok` requires full coverage and every intended detection. Use `--compare FILE.json` to check a previous report.
- A `bled.faults/1` JSON plan can contain 1 to 128 entries in `changes` within 1 MiB. Each entry has a unique `case`, an operation `id`, a descriptive `label` and the intended `stage`. Choose `contract`, `flow`, `figures` or `binary` for `part`. A `path` contains up to 64 field names or zero-based array positions.
- `replace` needs both `before` and `after`. `remove` checks `before`, then deletes an item. `swap` verifies two neighbours against `before` and reverses them. Binaries accept only `toggle` with a byte position, a negative offset from the end or `"middle"`. The compiler checks every precondition before selecting a window with one-based `--from` and `--limit`.

The public Bled example `examples/tickets/run_faults.py` supplies the cases. This implementation uses a data plan and needs no intermediate project directories or Python processes. Its results are self-tests. Independent verification and approval remain separate.

## Run 26 public example tests in Bled

~~~powershell
.\bin\bledc.exe measure examples examples/notes.bled examples/tickets.bled --out report.json
.\bin\bledc.exe measure examples examples/notes.bled examples/tickets.bled --compare report.json
~~~

Choose a new output name. Omit it to print the result. Supply `notes` followed by `tickets`. The original directories work as well. Use `check`, `contract check`, `flow check` and `conform` for your own services. The `measure examples` command depends on data in the public examples.

[Contracts and roles](../src/example_contracts.bled) and [user context](../src/example_context.bled) cover 43 conditions from 26 methods in Bled's `tests/test_contract_figure_consistency.py`, `tests/test_role_consistency.py` and `tests/test_ctx_role_shape.py`. They exercise response shapes, columns, types, expression numbers, write roles, auditing, unbuilt branches, role values and actual expression calls. The original inputs stay unchanged.

- Exit 0 means all 43 conditions match. Exit 1 means a completed check disagrees with its expectation. Invalid inputs and a `--compare` mismatch exit 2. An `expected` field other than `ok` identifies the rule that should reject an input.
- The tests give no approval or independent verification. Permission checks use in-memory fixtures only, without real users or databases. The build test `example_checks` introduces one incorrect expected rule and checks for 42 matches and exit 1.

## Test reports in the full source tree

`tools/test-results.bled` checks CTest logs against the inventory from the full development build. Each log may contain up to 8 MiB of UTF-8. Test names must have no whitespace. This Windows example assumes that `native` has been built in `out`.

~~~powershell
ctest --test-dir out -C Release -N | Set-Content -Encoding utf8 plan.txt
ctest --test-dir out -C Release --output-on-failure | Set-Content -Encoding utf8 tests.log
.\out\Release\bledc.exe build-tool native\src\core.bled native\src\json.bled native\tools\test-results.bled --out results.bto
.\out\Release\bledvm.exe results.bto plan.txt tests.log
~~~

When running batches under time limits, pass all logs after `plan.txt`. The tool rejects missing, duplicated, skipped or failed tests, unexpected names or numbers and incomplete totals. Use it to review logs you collected locally. It does not authenticate logs or verify their origin.
