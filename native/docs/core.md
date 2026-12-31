# Rebuild the compiler and applications with Bled

[日本語](core.ja.md) · [Contents](../README.md) · [Distribution ZIPs](package.md) · [Editing services](editing.md)

`bledc-core` compiles the compiler and its value operations directly to machine code from Bled. Rebuilding with the distributed kit uses no Python, C compiler, assembler, linker or Bled VM. It requires the included `bin/BledPlatform-1.dll` or `bin/libbledplatform1.so` for access to the operating system. Targets are Windows x64 and Linux x86-64 with glibc.

## Try the kit

Extract a trusted ZIP into a new directory and enter `Bled-core` or `Bled-core-linux`. Use an extractor that preserves executable permissions on Linux. Make sure `shop.bled` and the output paths below do not exist.

~~~powershell
.\bin\bledc-core.exe selftest
.\bin\bledc-core.exe new shop.bled --run
.\bin\bledc-core.exe direct core win64 mock examples\notes.bled --out notes-run
.\notes-run\bled-app.exe --cases tests\notes.cases.json
~~~

~~~sh
./bin/bledc-core selftest
./bin/bledc-core new shop.bled --run
./bin/bledc-core direct core linux64 mock examples/notes.bled --out notes-run
chmod +x notes-run/bled-app
./notes-run/bled-app --cases tests/notes.cases.json
~~~

The public notes suite exercises 18 requests and 40 simulated calls. Find additional tests in `tests/notes.additional.json`. A `mock` input can be a service file or a compatible project directory. It performs no external calls, real database writes, signing or admission. Keep the program, platform library, project metadata and four notices together when distributing the output.

## Update the compiler

Edit `src/*.bled` for the compiler and `values/src/*.bled` for values, maps, arithmetic and calls. Save the original ZIP before editing. Try the newly generated program in a new location. The following example uses Windows.

~~~powershell
.\bin\bledc-core.exe direct core win64 tool --source-dir src --out next
.\next\bled-app.exe selftest
.\next\bled-app.exe direct core win64 tool --source-dir src --compare next
.\next\bled-app.exe package core win64 . --out Bled-core-next.zip
.\next\bled-app.exe package check Bled-core-next.zip
.\next\bled-app.exe package core win64 . --compare Bled-core-next.zip
~~~

On Linux use `./bin/bledc-core`, `linux64` and `./next/bled-app`. Run `chmod +x next/bled-app` before the first execution. `direct core` reads the Bled sources in the specified directory. The running compiler supplies embedded resources. Select a platform library and value sources for a different target with `--kit DIR`. The default kit is the current directory.

`package core` reads the exact bytes to distribute using the [file manifest](../src/package_paths.bled). It generates a new compiler from the compiler sources, value sources and bundled resources such as configuration and example texts. It does not copy a previous `bledc-core` executable. Adding file names requires updating the list and using a compiler that carries the updated list. The optional C and C++ exporters inherit the adapter texts of the trusted compiler running the command. The full source ZIP includes those inputs as well.

## Package an application

~~~powershell
.\bin\bledc-core.exe package binary win64 mock examples\notes.bled --list
.\bin\bledc-core.exe package binary win64 mock examples\notes.bled --out notes.zip
.\bin\bledc-core.exe package check notes.zip
.\bin\bledc-core.exe package binary win64 mock examples\notes.bled --compare notes.zip
~~~

Use `tool src/core.bled tests/language.bled` to compile the language example. `package check` neither extracts nor executes its input. It checks structure, notices, architecture and platform exports. Run `--compare` with trusted inputs to check all bytes. Signatures and the source of the program must be assessed separately.

## Build without an existing executable

Start at the root of the source distribution. Use CMake 3.20 or newer and the development tools for MSVC on Windows or GCC or Clang on Linux. The following example uses Windows.

~~~powershell
cmake -S native/core -B build-core -A x64 -DBUILD_TESTING=ON
cmake --build build-core --config Release --parallel 2
ctest --test-dir build-core -C Release --output-on-failure
cmake --install build-core --config Release --prefix ./local-core
~~~

On Linux replace `-A x64` with `-DCMAKE_BUILD_TYPE=Release` in the first command. Only the initial build compiles the included C17 translator generated from Bled and the platform adapter. This translator creates the compiler directly as an executable from Bled code. The tests exercise self-hosting and an example program.

## Design and limits

- The compiler links the native calls of the value module and the application into the same program. Windows uses PE32+ with unwind records. Linux uses ELF64 and glibc startup. Word sources have a fixed set of external functions.
- The platform library exports 32 calls for memory, files, arguments, floating-point conversions and related features. These include startup and shutdown, three literal and error operations and 27 primitives. Changing the adapter requires a C17 build.
- The documentation covers several distributions. Workflows that require a separate archive, CMake files, C sources or an older shared library need those inputs from the appropriate kit. Do not trust unverified executables or libraries.
