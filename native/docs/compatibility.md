# Request inputs, editing and change reports

[日本語](compatibility.ja.md) · [Command migration](commands.md)

Run these examples from an extracted single-compiler kit. Use `.\bin\bledc-one.exe` on Windows or `./bin/bledc-one` on Linux in place of `bledc-one`. Use fresh output names. The commands do not contact a database or service.

## Try mock data

~~~sh
bledc-one new shop --run
bledc-one run shop --calls
bledc-one run shop --input shop/request.json --calls
bledc-one run shop --method GET --path /unknown
~~~

`new` accepts a new path or an empty directory. A `.bled` destination creates one new service source. The first three examples return status 200. The last one returns 404. `--calls` includes a `call_summary` array with expression numbers (`number`) and argument counts (`arguments`) in execution order. The response body may include fixture data. Use `--trace` only with synthetic data because it includes argument contents.

- `run shop` uses `request.json` and `dev.db.json` if present. Without a request file, the default method and route come from the first operation. Use `--db` to override mock replies. A single service source keeps request and fixture inputs separate.
- `--input` accepts a file or inline JSON such as `{"method":"GET","path":"/items"}`. Use letters for the method and start the path with `/`. Header names must be HTTP tokens. Case-insensitive duplicates are rejected. The earlier research option `--request` takes a file only and defaults missing method and path fields to `GET` and `/`.
- Choose one of `--input`, `--request` or explicit route options. Use at most one of `--calls` and `--trace`. The `run` command accepts `--fuel` from 1 through 30,000,000. Generated mock programs and `replay` also accept 0 for stop tests. A run exhausting its fuel reports a JSON stop and exits with code 3. An ordinary HTTP refusal still exits with code 0.

## Compare contracts, flows and generated outputs

~~~sh
bledc-one figures check --figures shop/figures shop/op_0000000001.contract.json
bledc-one emit --all shop --out emitted
bledc-one lib build --out shared.blex
bledc-one run emitted/op_0000000001.mouth.blex --project shop --lib shared.blex --input shop/request.json --db shop/dev.db.json --calls
bledc-one chain build shop --emitted emitted --out first
bledc-one chain build shop --emitted emitted --since first --compare first --verbose
~~~

Provide the full list of contracts to `figures check --figures` in any order, without duplicates. `run` treats a supplied operation and library as comparison inputs. It checks the full `--project`, requires byte equality with new emissions, checks any adjacent expression numbers and name tables, and requires the request to select this operation. Only the new emission runs. A true `matched_binary` grants no approval. Running a sealed store is unavailable.

The default `chain build` destination is a fresh `store`. `--since` reads the previous `store.pack.json` to report additions, removals, changed fields, hashes and recheck counts. The previous data and decisions carry no authority. Every operation is checked again. This command makes no claim about the validity of the previous data. The comparison covers operations and their name tables. To compare all eleven output files, including the figures and shared library, use `--compare`.

## Try an editable view

~~~sh
bledc-one decompile to-python shop/op_0000000001.flow.json -o edit.txt
bledc-one decompile to-flow edit.txt --like shop/op_0000000001.flow.json --out next.json
bledc-one flow check shop/op_0000000001.contract.json next.json
bledc-one decompile run edit.txt --contract shop/op_0000000001.contract.json --req shop/request.json --db shop/dev.db.json
~~~

`to-python` renders a Python-like view for editing. `to-flow` takes the identifier and revision from `--like` and reads the edited text as data with the supported grammar. Omit the output path to print the result. No Python evaluation takes place.

`decompile run` validates the contract and flow, emits BLEX, checks instructions and paths, then simulates only the specified operation. It uses metadata from an adjacent matching flow when available. Otherwise it derives the ID and revision from the contract and assumes the `http_tx1` frame. Adjacent expression numbers must match the assigned numbers. Omitting `--db` uses built-in mock replies. Use `view run` or `run` for project-wide route and figure checks. A syntactically valid edit such as a change to a required response name can fail the contract check.
