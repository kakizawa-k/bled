# Check a COBOL integer calculation with Bled

The sample takes a gross amount, a discount and a delivery area. Bled reads the source into editable JSON and generates a Bled project with tests, Windows and Linux apps, a flow diagram and an offline WebAssembly page. The saved reference rows come from running our own example under GnuCOBOL 3.1.2. The compiler, tests and packaging use Bled.

## Run the example

Start at the root of a trusted development kit. Use `.\bin\bled-dev.exe` on Windows or `./bin/bled-dev` on Linux in place of `bled-dev`. Use new names with `--out`. Regenerate and compare saved content using `--compare`.

~~~text
bled-dev run convert sample --out Orders
bled-dev run convert sample --compare Orders
bled-dev run convert cobol Orders/shipcalc.cob --out plan.json
bled-dev run convert run plan.json --inputs Orders/inputs.txt --against Orders/reference.txt --out check.json
bled-dev run convert emit plan.json --out back.cob
bled-dev run convert cobol back.cob --compare plan.json
bled-dev run convert build plan.json --inputs Orders/inputs.txt --against Orders/reference.txt --source Orders/shipcalc.cob --variant Orders/variant.json --out Shipping
bled-dev convert-check Shipping NativeRun
~~~

Open `Shipping/index.html` in a browser with WebAssembly enabled. The example starts at 5,999 yen with a discount of 1,000 in area 1. The shipping charge is 850, made up of the base charge of 600 and the area supplement of 250. The 5,000 yen preset removes the base charge. Select a decision to see its source line. The page indicates when there is no reference record for a custom input.

The Japanese page can switch to the 5,500 yen threshold. Select 照合結果 and 差分のみ to inspect the 18 changes. Return to the original version, then select 1円の差を試す to change one expected amount in memory. Select 比較元を戻す to undo it. The page uses local JavaScript for the interface and Bled-generated WebAssembly for the calculation. It needs no server.

## Edit a plan

Save a copy of `plan.json` and edit a condition or assignment. The `bled.integer-flow/1` format lists unsigned decimal widths in `fields` and uses the order in `inputs` and `outputs`. Each entry in `body` is a `set` assignment or an `if` with an operand, comparison and operand in `test` and blocks in `then` and `else`. A read requires a declared field assigned on every path.

The first two commands below return status 1. They detect 18 different rows for the edited threshold and one difference on row 11 for a one-yen edit to the reference. The last command returns 0 against a separate run of the edited COBOL. Invalid data and a failed build precondition return 2.

~~~text
bled-dev run convert run Orders/variant.json --inputs Orders/inputs.txt --against Orders/reference.txt --out differences.json
bled-dev run convert run plan.json --inputs Orders/inputs.txt --against Orders/one-yen.txt --out one-yen.json
bled-dev run convert run Orders/variant.json --inputs Orders/inputs.txt --against Orders/variant.txt --out edited.json
~~~

`convert build` requires a matching reference. The optional `--source` must translate to the same plan and will be included verbatim in the bundle and page. Otherwise the page shows generated COBOL. The optional `--variant` supplies a different plan with identical field declarations and input and output lists. Only precompiled versions can be selected in the page. Use source and test cases you intend to share.

## Compare native and browser records

Run the same steps on each OS. `convert-check` reconstructs the bundle, compares its contents, generates a copy of the local executable in a new run folder and launches it. An additional malformed batch must return 2 without partial output. Use separate direct children of a controlled kit root with no concurrent writers.

With the original version and unmodified reference selected, use 照合結果 and 結果を保存 to save `browser-results.json`. Collect the two `NativeRun` directories as `WinRun` and `LinuxRun` in the same kit, then run the following command.

~~~text
bled-dev run convert compare Shipping WinRun LinuxRun browser-results.json
~~~

This verifies agreement between recorded files, outputs and branch traces. It does not authenticate their origin or constitute an independent audit. Run `bled-dev test --only data` to check the conversion components without a browser.

## Format and limits

Write one order per line as fixed-width decimal fields separated by single spaces. Include a final newline. The outputs use colons. The standalone invocation `bled-app 005999 001000 1` prints `00:004999:0850`. Code 11 means an excessive discount, code 12 an unknown region. Code 11 takes priority.

- One free-format program with identification, data, working-storage and procedure sections. Use level 01 unsigned `PIC 9` fields of one to eight digits.
- Leading `ACCEPT` statements, `MOVE`, `ADD`, `SUBTRACT`, two-operand addition or subtraction with `COMPUTE`, `IF` with optional `ELSE` and explicit `END-IF`, one numeric `DISPLAY` and `STOP RUN`. Assignment keeps the low decimal digits of the absolute value.
- Up to 14 fields, one to six inputs and outputs each, 64 statements, 24 tests, six nesting levels and 256 cases. Files supplied as input are limited to 64 KiB each. Generated tests and virtual executions must also fit the existing execution budgets.
- Fixed-format source, signed or fractional fields, file operations, SQL, COPY, loops and external calls are outside the subset. Supply new reference results from the original environment for each program. Agreement for these examples gives no general guarantee for arbitrary COBOL programs.
