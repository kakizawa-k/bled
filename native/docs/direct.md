# Produce a Windows x64 executable in Bled

[日本語](direct.ja.md) · [Linux x86-64](linux.md) · [Distribution](../README.md) · [Tool language](design.md) · [Services](services.md)

Work from the `Bled-x64` directory of the Windows x64 distribution. Bled built `bin\bledc-direct.exe` with this backend. Once the initial bootstrap has produced the distribution, building tools and mock applications requires no Python, CMake, Visual Studio, or `bledvm.exe`.

## 1. Build an offline service

```powershell
.\bin\bledc-direct.exe direct mock examples\notes.bled --out notes-app
.\bin\bledc-direct.exe direct mock examples\notes.bled --compare notes-app
.\notes-app\bled-app.exe --cases tests\notes.cases.json
```

Expect 18 cases, 40 fixture calls and 189,233 instructions. For `examples\tickets.bled` and `tests\tickets.cases.json` the counts are 56, 154 and 646,010. The mock application opens no port and uses no live database, signing or deployment authority. The [inputs and options](mock.md) are the same as for the BTO1 version.

## 2. Build a tool

```powershell
.\bin\bledc-direct.exe direct tool src\core.bled tests\language.bled --out hello
.\hello\bled-app.exe 引数 test
```

Expect `Bled tool language passed`. The entry point is `fn main(args)`. Files are read in the order given. With `--source-dir DIR`, the compiler reads `.bled` files directly inside the directory in name order. There is an 8 MiB aggregate limit across up to 1,024 sources.

## 3. Rebuild the compiler

```powershell
.\bin\bledc-direct.exe direct tool --source-dir src --out next
.\next\bled-app.exe direct tool --source-dir src --runtime next --compare next
.\next\bled-app.exe build-tool --source-dir src --out next.bto
(Get-FileHash .\next\bled-app.exe).Hash -eq (Get-FileHash .\bin\bledc-direct.exe).Hash
(Get-FileHash .\next.bto).Hash -eq (Get-FileHash .\bin\bledc.bto).Hash
```

Expect two `True` results for the original distributed sources and embedded texts. Choose a fresh destination each time. `--compare` regenerates the seven files and checks their names and bytes without executing the application or loading the DLL in the comparison directory.

## What to ship

- Keep `bled-app.exe` with `BledValues-1.dll` in the same directory. Include `project.json` and all four notices and licenses.
- `--runtime DIR` selects the directory from which the value library is copied. It defaults to `bin` in the working directory. The compiler checks the basic file format and required names. This cannot establish origin or authenticity. Use a trusted distribution and only run reviewed sources and binaries.
- Tools can read local files and create new files. There is no facility for isolating untrusted programs. Byte equality and a report with `approved: false` confer no deployment authority.

## The compiler and runtime

1. The [Bled front end](../src/tool.bled) parses source files. Bled validates the [intermediate representation](tool-image.md), including instructions, local slots, calls and stack heights. It selects the functions reachable from the entry point and checks the result again.
2. [Instruction selection](../src/direct_emit.bled) emits x64 code for function boundaries, branches, loops, short circuits, direct calls and error propagation. The [PE writer](../src/direct_pe.bled) builds the executable. It contains no tool instruction stream to interpret at run time.
3. The [value library](values.md) implements values, collections, operators and execution limits in Bled. A C17 adapter handles allocation, arguments and file I/O. One build of the DLL serves all programs. Limits are 384 nested calls, the equivalent of 3 billion intermediate instructions, 8 MiB of read-only data, 24 MiB of machine code and 32 MiB per output file.
4. A source bootstrap uses CMake, C++20 and C17. On Windows x64 with MSVC, the BTO1 compiler builds an executable, which builds the next generation. The build compares all seven files across generations and checks the BTO1 image produced by the final executable.

See Microsoft's [x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170), [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) and [x64 unwind tables](https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64?view=msvc-170).
