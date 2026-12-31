# Write unit tests in the Bled tool language

[日本語](tool-tests.ja.md) · [Static checks](lint.md) · [Edit an operation](parts.md) · [Overview](../README.md)

`bledc bto test` reads the same language used to implement the compiler. A test is a zero-argument function whose name begins with `test_`. The runner starts at the test functions, even when the program has its own `main`. Use `bledc test` or `bledc replay` to exercise a service.

Save the following as `cost.bled`.

~~~text
fn cost(count,price) {
    require(count>=0,"negative count");
    return count*price;
}
fn test_total() {
    require(cost(4,125)==500,"total");
    require(cost(0,125)==0,"empty");
}
fn test_invalid() {
    let r=attempt cost(-1,125);
    require(!r["ok"] && r["error"]=="negative count","expected a refusal");
}
~~~

~~~text
bledc bto test cost.bled --list
bledc bto test cost.bled --out summary.json
bledc bto test cost.bled --compare summary.json
bledc bto test cost.bled --only test_total
~~~

Listing discovers two tests and executes zero. Running the suite passes both with three successful direct assertions. `--only` takes a single full function name. Pass several source files in order or use `--source-dir DIR` to collect the immediate `.bled` children in name order. Keep paths and order the same when comparing reports.

## Test with files

Use this content for `inputs.json`.

~~~json
{"items/name":"bread","number.bin":{"hex":"0001"}}
~~~

Save these functions in `files.bled` and run `bledc bto test files.bled --files inputs.json`.

~~~text
fn test_create() {
    require(read("items/name")=="bread","wrong input");
    write("result","done");
    require(read("result")=="done","missing result");
}
fn test_fresh() {
    require(!exists("result"),"other test leaked a file");
    require(unpack(read("number.bin"),0,2)==256,"little endian");
}
~~~

Each test starts with its own copy of the virtual input files. Guest reads, writes and path operations stay in this namespace. Reports omit the contents of created files and printed output. Failure messages can appear in reports, so keep sensitive material out of them. The host compiler reads the specified sources and fixture file and writes a fresh JSON report if requested. An instruction budget does not provide operating system isolation. Use small tests you trust.

## Outcomes and limits

The `details` array of the `bled.tool-tests/1` report contains names, declaration lines, statuses and reported errors.

| Status | Meaning |
|---|---|
| listed | A name was listed. No test passed or ran. |
| passed | A direct check succeeded in the test body and the test ended normally. |
| failed | Failed assertion, explicit failure, incorrect return value or missing direct assertion. |
| invalid | A discarded `attempt`, a possible path to an exit before a check, or an assertion with a literal boolean in the test body. |
| error | The evaluator caught a failure such as a missing virtual file or depleted instruction budget. |
| exhausted | The suite ran out of instructions before this test could start. |

- Return no value, `null` or the integer zero. Run at least one direct `require`. Checks in helper functions do not increment `assertions`. The test body is subject to `TL04`, `TL05` and `TL06`. These checks cannot establish the truth of arbitrary expressions.
- Use 1 to 1,024 tests in at most 4,096 input files totalling up to 8 MiB. The fixture file is limited to 2 MiB. Virtual file contents may occupy up to 8 MiB.
- `--fuel` sets a per-test budget from 1 to 1,000,000 instructions. The default is 100,000 and the suite has a maximum of 10,000,000 instructions. You cannot combine `--list` with `--files` or `--fuel`.
- Exit 0 indicates that all selected tests passed or listing completed. A failing suite exits 1. Input, option, compilation and comparison errors exit 2. A runtime abort may prevent a report. `--compare` checks exact report bytes including the final newline.
