# Create your first Bled tool

[日本語](first-tool.ja.md) · [Writing tests](tool-tests.md) · [Build executables](system.md) · [Contents](../README.md)

Run these examples from the distribution folder. Tools use the same language as the compiler. For an HTTP service, use `new shop.bled --run`. A tool file contains functions.

## Windows

~~~powershell
.\bin\bledc.exe help new
.\bin\bledc.exe new fee.bled --tool --run
.\bin\bledc.exe bto test fee.bled
.\bin\bledc.exe eval fee.bled -- 7000
.\bin\bledc.exe compile win64 tool fee.bled --out fee-win
.\fee-win\bled-app.exe 6999
.\fee-win\bled-app.exe 7000
~~~

## Linux

~~~sh
./bin/bledc help new
./bin/bledc new fee.bled --tool --run
./bin/bledc bto test fee.bled
./bin/bledc eval fee.bled -- 7000
./bin/bledc compile linux64 tool fee.bled --out fee-linux
chmod +x fee-linux/bled-app
./fee-linux/bled-app 6999
./fee-linux/bled-app 7000
~~~

Choose unused output names. The starter creates a single file, `fee.bled`. It reads an order amount and prints the delivery fee. With no argument it uses 6,999. Adding `--run` to `new` exercises two tests and the entry point using virtual files. `tests.passed` is 2. `run.stdout` contains 500 and a newline. With `eval`, pass the amount after `--`. The last two examples print 500 and 0 respectively.

### Lint the test entry points

`bledc lint tool fee.bled` reports TL07 for the two test functions unreachable from `main`. The application linker omits these functions. To check the program with both tests included as additional entry points, run the following command.

~~~text
bledc lint tool fee.bled --entry test_fee_threshold --entry test_invalid_order --strict
~~~

### Change the fee

1. Edit `delivery_fee` in `fee.bled`. Replace `amount>=7000` with `amount>=8000`. Leave the tests alone and run `bledc bto test fee.bled`. The test for the previous threshold fails with exit code 1.
2. `bledc eval fee.bled -- 7000` now reports 500. The executable already on disk still uses the previous rule.
3. Change the amounts in `test_fee_threshold` to 7999, 8000 and 8001. Keep the negative input test. When both tests pass, compile again to a new output directory.

`bto test` only invokes zero-argument functions named with a `test_` prefix. An executable runs as a regular local program. Use trusted source code. Keep the accompanying licenses and notices with redistributed programs.

## Find a command

~~~text
bledc help list
bledc help compile
bledc compile --help
bledc help --json
~~~

Running the compiler without arguments introduces the demo, project creation and diagnostics in order. `help list` shows all 62 top-level commands. Individual topics include preparations, a sample and exit codes. `help --json` reports `bled.help/1`. `help compile --json` reports `bled.help-topic/1`. Replace `bledc` with the path to the executable. Examples assume a fresh working directory for their outputs. Change output names when repeating them.

## Rebuild and compare your compiler

Inside `Bled-native` use `.\bin\bledc.exe doctor --native win64`. Inside `Bled-native-linux` use `./bin/bledc doctor --native linux64`. To check a different kit, add `--root DIR`. Allow time for compilation.

This command reads kit files, recompiles the compiler in memory and compares every byte with the selected executable. It makes no writes to the kit and never launches the candidate binary. It checks Bled filenames directly inside `src`, `src/system` and `values/src`, notices and OS interface definitions. The checking compiler supplies the seven templates for optional C/C++ export.

Edits that leave the machine code unchanged, such as some comment changes, need not produce a difference. This comparison cannot verify the publisher, documents or unrelated user files. Use a trusted kit. The existing development command `doctor --root DIR` compares the intermediate compiler image.
