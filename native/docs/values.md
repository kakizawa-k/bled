# Rebuild the value library from Bled

[日本語](values.ja.md)

The compiler's ordered maps, text operations, arithmetic and call stack live in `values/src`. Use an existing `bledc-direct` with its library to translate the Bled code. Build it with the C17 adapter, then start a new compiler process with the resulting library. The commands keep your running compiler and library intact.

## From a distribution

Start in the extracted directory containing `bin`, `src` and `values`. The initial translation and comparison need only the supplied Bled tools. Building the shared library also requires CMake 3.20 or newer and a native C17 compiler. Use new output names or a fresh directory for a second run. Only use reviewed sources and binaries.

### Windows x64 and Visual Studio 2022

~~~powershell
.\bin\bledc-direct.exe runtime values values\src --out rebuilt.inc
.\bin\bledc-direct.exe runtime values values\src --compare rebuilt.inc
$c = (Resolve-Path .\bin\bledc-direct.exe).Path
cmake -S values -B value-build -A x64 "-DBLED_COMPILER=$c"
cmake --build value-build --config Release
.\bin\bledc-direct.exe runtime values values\src --compare value-build\values.inc
.\bin\bledc-direct.exe direct tool --source-dir src --runtime value-build\Release --out check-app
.\check-app\bled-app.exe selftest
.\check-app\bled-app.exe direct tool --source-dir src --runtime check-app --compare check-app
~~~

### Linux x86-64 and a single-configuration generator

~~~sh
chmod u+x bin/bledc-direct
./bin/bledc-direct runtime values values/src --out rebuilt.inc
./bin/bledc-direct runtime values values/src --compare rebuilt.inc
cmake -S values -B value-build -DCMAKE_BUILD_TYPE=Release -DBLED_COMPILER="$PWD/bin/bledc-direct"
cmake --build value-build
./bin/bledc-direct runtime values values/src --compare value-build/values.inc
./bin/bledc-direct direct linux64 tool --source-dir src --runtime value-build --out check-app
chmod u+x check-app/bled-app
./check-app/bled-app selftest
./check-app/bled-app direct linux64 tool --source-dir src --runtime check-app --compare check-app
~~~

Expect JSON containing `"selftest":"pass"`. The last comparison covers all seven files the new compiler would produce. DLLs and shared objects built with different C compilers may have different bytes.

## What Bled implements

| Source | Responsibility |
|---|---|
| [storage.bled](../values/src/storage.bled) | Small immediate integers, references to larger objects and iterative release after the last owner drops a value |
| [maps.bled](../values/src/maps.bled) | Ordered maps, lists, lookups and comparisons |
| [numbers.bled](../values/src/numbers.bled) | Signed 64-bit overflow checks, bases and selection of compact decimal spellings that round-trip to binary64 |
| [decimal.bled](../values/src/decimal.bled) | Finite binary64 parsing and shortest round-trip decimal digits, with ties to even |
| [strings.bled](../values/src/strings.bled) | UTF-8, byte strings, splitting, joining and replacement |
| [files.bled](../values/src/files.bled) | Path, directory and file operations |
| [primitives.bled](../values/src/primitives.bled) | Names, arities and dispatch for 48 built-ins |
| [calls.bled](../values/src/calls.bled) | Constant pool, argument lists, stack frames, iteration, recoverable failures and execution limits |
| [errors.bled](../values/src/errors.bled) | Diagnostic messages and source context |

The [translator](../src/value_emit.bled) uses the tool language lexer and parser. The runtime subset works on 64-bit words and handles to checked blocks. Addition and multiplication wrap, right shifts are logical, comparisons and division are signed. Ordinary tool programs use checked integer arithmetic. The subset supports functions, conditions, `while` and short-circuit operators. It excludes list and map literals, index expressions, `for`, `attempt` and `embed assets`.

`runtime values` reads up to 128 direct children with the `.bled` extension, limited to 8 MiB in total. It checks 23 mandatory `api_` names and their parameter counts. It writes a new `.inc` file of at most 16 MiB or compares an existing one without changing it. The result has `compiled` set to `false`. A successful comparison sets `compared` to `true`. This command never starts a C compiler.

## Dependencies and limits

- [platform.h](../values/platform.h) supplies allocation, byte movement, bounds checks, and floating-point arithmetic. The two decimal conversion entries remain for earlier value modules. The current Bled value sources do not call them. [system.h](../values/system.h) implements OS interactions for arguments, files, directories and memory readings. [entry.c](../values/entry.c) exposes the C calling convention.
- Each command uses one execution thread. Limits include 384 call frames, the equivalent of three billion intermediate instructions and 32 MiB per file or string. Reference cycles retain memory until command exit. There is no sandbox for untrusted library sources.
- Rebuilding from this kit needs no Python, VM or C++ compiler. The initial translator under `native/single` uses C17. The original source bootstrap under `native`, the VM, the regular `bledc` build and the output of the `native` command still use C++20. The full build also supports `-DBLED_LEGACY_VALUES=ON` for comparison with the previous implementation.
- These comparisons do not authenticate a release, sign artifacts or authorize deployment. Keep the licenses and notices with the files.

## Four-digit conversion

[Integer conversion](../values/src/numbers.bled) reads groups of four bytes when enough input remains and tests for decimal or hexadecimal digits. Accumulating negative magnitudes keeps the minimum signed value representable. The single-digit path handles the remainder. [JSON](../src/json.bled) scans for quotes, backslashes, control bytes and digits using a combination of four-byte and single-byte checks. [NOTICE](../NOTICE) identifies the functions adapted from Blood.

Compile the [regression program](../tests/digits.bled) with `src/core.bled` and `src/json.bled`. The `--small` mode checks 7,168 byte placements. The `--tables` mode covers all four-digit decimal and hexadecimal inputs and all adjacent byte pairs.