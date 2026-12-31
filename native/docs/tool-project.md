# Test and distribute a Bled tool

[日本語](tool-project.ja.md) · [First tool](first-tool.md) · [Writing tests](tool-tests.md) · [Native compiler](system.md)

Use the native kit from a trusted source. In the examples, replace `bledc` with `.\bin\bledc.exe` on Windows or `./bin/bledc` on Linux. Choose fresh output paths.

~~~text
bledc new delivery --tool-project
bledc test delivery --tool --out tests.json
bledc build delivery --tool --out dist
bledc build delivery --tool --compare dist
bledc package check dist/win64.zip
bledc package check dist/linux64.zip
~~~

The example calculates delivery fees. `new` writes two sources, a file with two tests, and a manifest. `test` should report 2 under `tests.counts.passed`. Each build tests the current sources before writing anything.

| Output | Content |
|---|---|
| `build.json` | Input digests, test results, the size and SHA-256 of each ZIP, and the executable paths |
| `win64.zip` | `Bled-executable/bled-app.exe`, metadata, licenses and notices |
| `linux64.zip` | `Bled-executable-linux/bled-app`, metadata, licenses and notices |

Extract the trusted archive for your OS to a fresh directory. If necessary, restore the Linux execute bit with `chmod +x Bled-executable-linux/bled-app`. On Windows, `.\Bled-executable\bled-app.exe 6999` prints 500. On Linux, `./Bled-executable-linux/bled-app 7000` prints 0. Both examples work on either OS using its executable path. Keep the notices and licenses with the application when distributing it.

## Adjust the fee

1. In `delivery/src/fee.bled` change `amount>=7000` to `amount>=8000`.
2. Run `bledc build delivery --tool --out dist2`. The test expecting free delivery for 7,000 now fails. The command exits with 1 and leaves `dist2` uncreated.
3. Update the three boundary amounts in `delivery/tests/threshold.bled` to 7,999, 8,000 and 8,001. Keep the test for a negative order. Repeat the build. The new application prints 500 for 7,000.
4. `bledc build delivery --tool --compare dist` should report a difference and exit with 2. Using `--compare dist2` should succeed with 0.

## Add more sources

The initial `delivery/bled.json` looks like this.

~~~json
{"format":"bled.tool-project/1","sources":["fee.bled","main.bled"],"tests":["threshold.bled"]}
~~~

List the names directly under `src/` in `sources` and the names directly under `tests/` in `tests`. Each list holds 1 to 256 entries. For example, after writing a discount function in `src/discount.bled`, add `discount.bled` to `sources`. Use unique function names with one production entry point `main(args)`. Only test files may declare `test_` functions. Each test file must have at least one and can define helpers. Extra files in either folder and duplicate names that differ only by case are rejected. The combined size of all `.bled` files must be at most 8 MiB. File names are at most 80 bytes and use ASCII letters, digits, underscores, hyphens and periods. There are no command hooks or embedded assets.

The test and production passes use the same snapshot within one invocation. Each test gets an isolated virtual filesystem and 100,000 steps, with an overall limit of 10 million. No build launches the generated app. When run separately, the app is a normal local executable. `--compare` regenerates all bytes and checks the complete output directory. Publisher identity and approval require separate checks.

## Try edits in memory

~~~text
bled-dev run run delivery --tool -- 6999
bled-dev run run delivery --tool --out run.json -- 7000
bled-dev run run delivery --tool --compare run.json -- 7000
~~~

The outer `run` belongs to the development driver. The second starts the `bledc` arguments. Each invocation reads one source snapshot, keeping production and test code separate. A failed test leaves `executed_main` false. On success only production functions run in a fresh virtual environment. In the first example `result.stdout` is `"500\n"`. This path creates no archive and starts no native application.

Arguments after `--` go to main unchanged (up to 256, 64 KiB as JSON). Initialize virtual files with `--files map.json`, e.g. `{"in":"text","bytes":{"hex":"00ff"}}`. Tests cannot see the initial files for main. Writes by main appear under `result.files` and `result.directories`. Output and diagnostics can include input data. Keep secrets out.

`--fuel` limits main to 1 through 10 million steps, default one million. Test limits stay fixed. Save larger reports with `--out` to a new JSON file outside `src` and `tests` (8 MiB maximum). Comparison reruns the tests and the program and checks the entire record, including the input, argument, initial file and image digests and the step budget. Exit 0 means success. Exit 1 means tests failed or main returned nonzero. Exit 2 means usage error, execution error or a different record. Find the program's exit value under `result.exit`.
