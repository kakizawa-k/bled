# Review an existing contract and flow before migration

[日本語](migration-review.ja.md) · [Individual checks](commands.md) · [Contents](../README.md)

Use the original JSON files for one operation. No preliminary translation of the project is needed. Supply two files for the same operation and revision.

~~~text
bledc flow review op_0000000a01.contract.json op_0000000a01.flow.json --lang en
bledc explain N02x --lang en
~~~

Each entry in `findings` gives the rule number in `type`, the location in `at`, and the former repair classification in `fix`. Array indexes start at zero. For example, `main[4].then[0]` is the first statement on the true arm of the fifth statement in main. The `rules` section gives an explanation and a hint in the selected language. Open the original file to inspect the detail. The JSON report omits expression arguments and SQL text.

| Class | Meaning |
|---|---|
| `auto` | The previous implementation recognizes a mechanical repair candidate. This command makes no changes. |
| `ask` | Decide after checking the purpose of the input or operation. |
| `redo` | Both arms of a condition are empty. Check what the original operation did here. |
| `inspect` | Inspect consistency of the contract or flow. |

`normal_check` reports whether the ordinary `flow check` passes. `first_error` gives the first rule that stops the ordinary check, or `other` for an unclassified error. The review does not approve, sign, issue BLEX or update data. Exit 0 means the ordinary check passed with no migration findings. Exit 1 means a finding or ordinary rejection. Exit 2 means the review could not complete, for example due to arguments, file access or input format.

## Scope

This structural check identifies migration work around row counts, auditing, declared gates and inputs, exception handlers and nullable rows. It cannot guarantee reproduction of all dependencies across procedure calls, iterations or exception paths. It preserves the usual BLEX issuance and symbolic comparison conditions. For example, inspecting an `operator` scope leaves the executable HTTP dialect restricted to `login` and `role`.

## Compare the generated figures

~~~text
bledc figures emit shop --out next
bledc figures check --figures next shop/op_0000000001.contract.json
bledc figures emit shop --compare next
bledc measure figures --out evidence.json
bledc measure figures --compare evidence.json
~~~

Here `shop` is the directory created by `bledc new shop`. Supply all contracts when checking a project with more operations. `emit` writes the four figures and `world.json` to a fresh directory. `--compare` rebuilds them from the current inputs and compares names, counts and every byte. It leaves edited directories alone. `measure figures` uses its own starter data to test authorship, notes, order, duplicates and references.

Unchanged values retain their previous attribution and annotations. Changed values keep only the note and get new provenance. In-place updates, a writer lock and multi-file rollback from the previous implementation are not available. An I/O failure can leave a partially written new directory.

`advisory_operator` is true when the contract has an operator gate. The public `common.json` lacks an `operator` definition. In that case the native review provides `S33` as an additional advisory check and does not count it as a match to the stock configuration.

## Compare the 20 public examples and 67 changes

~~~text
bledc measure review examples/notes.bled examples/tickets.bled --out cases.json
bledc measure review examples/notes.bled examples/tickets.bled --compare cases.json
~~~

The command makes transient copies of the standard examples and changes declarations, row counts for auditing, handlers, permissions and unreachable steps. `stock_matches` counts matches to the selected diagnostics under the original public settings. `with_advisory_matches` counts matches including the optional operator rule. Only `operator-mismatch` and `operator-other` should have an advisory diagnosis absent from the stock profile, so `stock_identical` is false. The tests compare selected S and F rules and inheritance diagnostics. They do not cover all previous validations or compare message wording.
