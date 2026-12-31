# Read a Bled program in Bled

[日本語](tool-image.ja.md) · [Getting started](../README.md)

BTO1 is the format for the compiler and other tools. BLEX 3 represents service operations. The BTO1 reader, linker and reference evaluator are written in Bled. The distribution provides the same commands through `bledc bto` and the small `bled-tool.bto` program.

```powershell
.\bin\bledc.exe bto check bin\bledc.bto --out report.json
.\bin\bledc.exe bto show bin\bledc.bto main
.\bin\bledc.exe build-tool tests\tool_virtual.bled --out hello.bto
.\bin\bledc.exe bto link hello.bto --out small.bto
.\bin\bledvm.exe --check small.bto
.\bin\bledc.exe bto eval small.bto --files tests\tool_files.json -- 世界
.\bin\bledvm.exe bin\bled-tool.bto eval hello.bto --files tests\tool_files.json -- 世界
```

Checking and linking do not execute the program. `check` verifies the literals, function names, entry, locals, arities, instructions and jump targets. For each function, it follows control flow from the first instruction to check for stack underflow, inconsistent stack heights and fallthrough. It then re-encodes the image and compares every byte. `--out` includes each function's position, peak operand stack height, calls and primitive use. `show` includes incoming calls as well. Reports include function names and omit the contents of string literals.

`link` keeps the functions referenced transitively from `main` and their constants in original order. It includes references in untaken branches, recursion and `attempt` calls. It renumbers functions and constants and keeps all instruction offsets and branches within the retained functions. It verifies the new program and checks that linking it again yields the same bytes before creating the new file. Keep `bin/bledc.bto` intact for `doctor --root`, which compares the original full compiler image against the shipped sources.

## Try a program with virtual files

Choose a trusted program you wrote or reviewed for `eval`. Arguments following `--` go to `main(args)`. File and path operations such as `read`, `write`, `mkdir` and `pathpart` only access the evaluator's private file map. Pass an optional JSON object with `--files`.

```json
{"source/message":"Hello","source/bin":{"hex":"ff0012"}}
```

- Use UTF-8 text or an object containing hex bytes. Parent directories of input files are created automatically. Absolute and relative paths start at a virtual `/`. Both `/` and `\` separate components. Paths are case sensitive. Parent components (`..`) and drive prefixes are rejected. `pathpart` returns virtual paths for parent and absolute names. Directory entries are sorted.
- The program's return value is `exit`. Results include `stdout`, `stderr`, and newly created `files` and `directories`. The example returns 7 and puts `Hello 世界` in `/result/log.txt`. Guest writes stay in memory. The evaluator itself returns 0 after a normal guest return and 2 for errors and resource limits. The caller can request a real result file with `--out NEW.json`. Only supply non-sensitive inputs since guest output may include their contents.
- `--fuel` accepts 1 to 10 million instructions and defaults to 1 million. The evaluation depth limit is 192. Virtual files may total 8 MiB and the namespace may contain up to 4,096 entries including the root. Each output stream can contain up to 1 MiB. The JSON report limit is 16 MiB. Also limit time and memory in the parent process because an individual instruction can be expensive.

The verifier checks structure. It cannot establish value types, termination, equivalent behavior or program provenance. The evaluator does not provide OS isolation. The regular `bledvm.exe TOOL.bto` can read and create real files. Run only trusted programs in either mode.
