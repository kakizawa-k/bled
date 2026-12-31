# Build a standalone executable from Bled

[日本語](native.ja.md) · [Virtual files](tool-image.md) · [Service simulation](mock.md)

Start in the extracted Windows x64 distribution. `eval` compiles tool source, verifies the BTO1 image and evaluates it in memory without creating an intermediate file. Use `native mock` for a service.

```powershell
.\bin\bledc.exe eval tests\tool_virtual.bled --files tests\tool_files.json -- 世界
.\bin\bledc.exe native mock examples\notes.bled --out notes-src
.\bin\bledc.exe native mock examples\notes.bled --compare notes-src
.\bin\bledvm.exe notes-src\program.bto --cases tests\notes.cases.json
cmake -S notes-src -B notes-build -A x64
cmake --build notes-build --config Release
cmake --install notes-build --config Release --prefix notes-dist
.\notes-dist\bin\bled-app.exe --cases tests\notes.cases.json
```

The last command runs 18 simulated requests, 40 calls and 189,233 instructions. The first command produces a virtual `/result/log.txt` containing `Hello 世界` in its JSON result.

## Prerequisites

1. `bledc` generates C++20 and BTO1 from one parse of your program. This step needs neither Python nor an external compiler and does not start a child process.
2. To build the Windows executable use CMake 3.20 or later and Visual Studio with C++20 support. The example uses the Visual Studio generator. Use separate source, build and installation directories.
3. The resulting `bled-app.exe` needs only the inputs you specify. It runs without Python, `bledc.exe` or `bledvm.exe`. The portable alternative `program.bto` requires `bledvm.exe`. Include the installed `licenses` folder with your distribution.

## Build a tool or the compiler itself

```powershell
.\bin\bledc.exe native tool src\core.bled tests\language.bled --out language-src
.\bin\bledc.exe native tool --source-dir src --out compiler-src
.\bin\bledc.exe native tool --source-dir src --compare compiler-src
```

`native tool` reads the listed source files in order and expects a `fn main(args)` entry. `--source-dir` selects the immediate `.bled` files in sorted name order. `eval` accepts the same source selection and [`bto eval` options](tool-image.md). The limit is 1,024 files and 8 MiB total. Selecting `src` translates the compiler itself. Run `selftest` or `build-tool` on the resulting executable.

`--out` creates a new directory with `main.cpp`, the value and OS host `host.cpp` and `host.hpp`, `CMakeLists.txt`, `program.bto`, `project.json` and four license and notice files. `--compare` regenerates all ten files and checks the names and contents without running any code or configuration from the directory. Adding build output to that directory will also fail the check. `project.json` reports the primitives reachable from the entry point and output sizes.

Compile and execute only your own reviewed programs and outputs. In particular, a `native tool` program can read and create real files. The `native mock` service accepts explicit simulated data for offline use. It does not sign for production, listen on a port or use a live database. Comparison establishes exact reproduction only.
