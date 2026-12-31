# Check and emit individual operations

[日本語](operations.ja.md) · [Guide](../README.md) · [Service builds](store.md) · [Instruction map](runtime.md)

Start with an individual contract while editing a service. These examples use the first operation of the public sample in the standard distribution. In PowerShell, replace `bledc` with `.\bin\bledc.exe`. In the small distribution first run `bledc-direct source import examples/notes.bled --out notes` and replace `examples/notes/` with `notes/` for the directory inputs. Use `bledc-direct` as the command.

~~~sh
bledc contract check examples/notes/op_0000000a01.contract.json
bledc flow check examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json
bledc emit examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json --out one
bledc conform examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json one/op_0000000a01.mouth.blex --names one/lib.names.json --exprno one/op_0000000a01.exprno.json --verbose
~~~

- `contract check` validates the contract shape, supported HTTP rules and expression numbering. `flow check` also checks the operation identity and revision, flow, role gates and audit requirements. The commands stop at the first problem.
- `emit` writes and reads back the operation binary, expression numbers and shared name table in a new directory. The default name is `mouth_out`. Existing directories are refused. `--compare` checks the entire file set and its bytes.
- `conform` checks names and expression numbers, compares paths on the given image and requires byte equality against a fresh emission. `--verbose` includes path and instruction counts and coverage. Paths model zero and one loop iteration. These checks do not imply approval.

## Check all operations

~~~sh
bledc emit --all examples/notes --out emitted
bledc emit --all examples/notes.bled --compare emitted
bledc lib --out shared.blex
bledc chain build examples/notes --emitted emitted --figures examples/notes/figures --lib shared.blex --out review
bledc build examples/notes --compare review
~~~

`emit --all` checks every contract and flow in its input directory. The directory form does not require figures at this stage. Refusing any operation prevents output from starting. A single service `.bled` input also checks the figures. Supplied expression numbers must match the assigned values. For notes the result has thirteen files for six operations.

`chain build` checks the original flat file layout or a separate `--emitted` directory. Keep contracts and flows together, with the world and four figures in `figures` or an explicit `--figures` directory. `--lib` requests comparison of a separate library with the one rebuilt from embedded sources. The compiler rebuilds the library even if the option is absent. A separate directory must contain exactly the emitted files. A flat layout allows unrelated files while refusing extra `.mouth.blex` or `.exprno.json` files.

`chain build` produces the same eleven unsigned files as `build`. It checks every operation again without reusing tags or earlier decisions. `--since` reports changes from previous pack data. `--verbose` adds path totals. See the [example commands](compatibility.md). Signing, production store issuance and per-operation subdirectories are unavailable. These commands do not contact a database or run external generators.

## Reusing an empty folder from a legacy workflow

`bledc emit --all examples/notes.bled --out empty --legacy-output` accepts a new name or an empty directory. It emits six operations, checks all 13 files and prints `emitted 6 mouth(s)`. A missing companion flow in an input directory gives exit 2. Existing files, links and nonempty folders are refused as output destinations. This option is valid only after an explicit `--out DIR` on `emit --all`. Default JSON output and byte comparisons with `--compare` are unchanged.
