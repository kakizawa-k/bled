# Run Bled as a single executable

[日本語](single.ja.md) · [Command migration](commands.md) · [Offline commands](compatibility.md) · [Simulated rate limits](rate.md)

`bledc-one` combines the Bled tool-language compiler with its value, text, map, list, arithmetic and call-frame operations in one executable. It runs without Python, the Bled VM or a Bled-specific shared library. The Windows x64 build uses Windows system libraries. The Linux x86-64 build uses glibc. Extract the archive to a trusted location and check the code you plan to run.

## Try the kit

Work from the directory with `bin`, `src`, `tests` and `examples`. Expect `"selftest":"pass"` in the JSON output. `new` creates an editable service and runs one request with sample data. `test` checks 22 distinct cases. Choose new output names on later runs.

`standalone mock` writes a complete source project for a single executable. All commands up to that point use only the supplied Bled compiler. Compiling a new standalone program also requires CMake 3.20 or newer and a C17 compiler. The last command runs the original 18 cases with 40 simulated database calls and 189,233 instructions. The program opens no listening port and uses no database, signing keys or external service.

### Windows x64 and Visual Studio 2022

~~~powershell
.\bin\bledc-one.exe selftest
.\bin\bledc-one.exe new shop.bled --run
.\bin\bledc-one.exe test examples\notes.bled --cases tests\notes.cases.json --cases tests\notes.additional.json --min-4xx 2
.\bin\bledc-one.exe standalone mock examples\notes.bled --out notes-src
cmake -S notes-src -B notes-build -A x64
cmake --build notes-build --config Release
.\notes-build\Release\bled-app.exe --cases tests\notes.cases.json
~~~

### Linux x86-64 with a single-configuration generator

~~~sh
chmod u+x bin/bledc-one
./bin/bledc-one selftest
./bin/bledc-one new shop.bled --run
./bin/bledc-one test examples/notes.bled --cases tests/notes.cases.json --cases tests/notes.additional.json --min-4xx 2
./bin/bledc-one standalone mock examples/notes.bled --out notes-src
cmake -S notes-src -B notes-build -DCMAKE_BUILD_TYPE=Release
cmake --build notes-build
./notes-build/bled-app --cases tests/notes.cases.json
~~~

## Rebuild from the supplied Bled sources

The last command asks the new compiler to regenerate its own source project and compare the names and bytes of all 13 files. Expect `compared` and `matched` to be `true`. Executables built by different C compilers or with different options may differ.

~~~powershell
.\bin\bledc-one.exe standalone tool --source-dir src --out next-src
cmake -S next-src -B next-build -A x64
cmake --build next-build --config Release
.\next-build\Release\bled-app.exe standalone tool --source-dir src --compare next-src
~~~

~~~sh
./bin/bledc-one standalone tool --source-dir src --out next-src
cmake -S next-src -B next-build -DCMAKE_BUILD_TYPE=Release
cmake --build next-build
./next-build/bled-app standalone tool --source-dir src --compare next-src
~~~

Try `standalone tool src/core.bled tests/language.bled --out hello` to generate a small application. Build it the same way and run the generated `bled-app` with the arguments `引数 test`. Expect `Bled tool language passed`. Write your own tool with an entry point of `fn main(args)`. The default value implementation is embedded. To change it, add `--values values/src` immediately before `--out` or `--compare`.

## Build from the initial translator

Extract `Bled-source.zip`. Start in the directory containing `native`. The distribution includes an initial translator as C17 source text. CMake enables only the C language. No C++ compiler, Python installation or previous Bled executable is required.

~~~powershell
cmake -S native/single -B one-build -A x64
cmake --build one-build --config Release --parallel 2
ctest --test-dir one-build -C Release --output-on-failure
cmake --install one-build --config Release --prefix kit
.\kit\bin\bledc-one.exe standalone seed native --compare native\single\seed
~~~

~~~sh
cmake -S native/single -B one-build -DCMAKE_BUILD_TYPE=Release
cmake --build one-build --parallel 2
ctest --test-dir one-build --output-on-failure
cmake --install one-build --prefix kit
./kit/bin/bledc-one standalone seed native --compare native/single/seed
~~~

1. `native/single/seed/seed.c` and `values.inc` were generated from Bled. The C compiler builds the initial translator with the C17 adapter under `native/values`. This translator also supports direct x86-64 generation with `cmake -S native/words -B first` from the source kit. It includes the functions reachable from `bootstrap/single.bled` and the value runtime.
2. That translator compiles the Bled source files in `native/src` and `native/values/src`. It validates literals, argument counts, operators, branch targets and stack heights, then emits C calls and branches. The C compiler builds one executable from the translated code and adapter.
3. The new compiler regenerates and compares its full C source and its value library. `ctest` also checks the initial translator, self-test and 84 cases across notes and tickets. After an intentional change to the translator, use `standalone seed native --out new-seed` to generate both seed files in a fresh location for review.
4. The initial source files are trusted inputs. Successful regeneration provides no independent assurance of safety or deployment approval. Keep all licenses and notices with the sources and programs.

## Output and limits

- `standalone source` emits only the C file corresponding to `program.c`. Compilation also needs the matching adapter and `values.inc`. Use `standalone tool` or `standalone mock` to generate a complete project.
- Tool sources are limited to 8 MiB total and 1,024 files. The maximum of 1,048,576 instructions is also subject to limits on generated C and the constant pool. Each command uses one thread with at most 384 nested calls and the equivalent of three billion intermediate instructions. Cyclic references can retain memory until the command exits.
- There is no sandbox for untrusted code. `--compare` compares outputs without launching CMake or running binaries in the destination.
- The compiler embeds C++ text for the earlier optional code generator. The `native` output route, standard host, VM and optional legacy values implementation use C++20. The `direct` route needs a separate platform library. `doctor --root` checks the full standard distribution. Use `doctor --json` in this kit.
