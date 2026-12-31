# Translate an integer WebAssembly function to Bled

[日本語](wasm.ja.md)　[Procedure language](library.md)

Try a subtraction with an unsigned lower bound of zero from the distribution directory. `sub_floor(a,b)` returns zero if `a < b` and `a - b` otherwise. Use fresh output paths.

```powershell
.\bin\bledc.exe wasm example --out floor.wasm
.\bin\bledc.exe wasm inspect floor.wasm
.\bin\bledc.exe wasm translate floor.wasm --out floor.blx4
.\bin\bledc.exe wasm verify floor.blx4
.\bin\bledc.exe wasm run floor.blx4 sub_floor 100 28
.\bin\bledc.exe wasm run floor.wasm sub_floor 28 100
.\bin\bledc.exe wasm lift floor.blx4 sub_floor --out floor.blib
.\bin\bledc.exe lib run floor.blib wasm_entry 100 28
```

The `values` arrays are `[72]`, `[0]` and `[72]`. The `floor.blib` produced by `lift` is Bled procedure source. You can edit, recompile and run it independently of the input module.

## Accepted profile

- `wasm profile` lists the bounds. WebAssembly version 1 binaries up to 1 MiB, zero to eight inputs and one result, all `i32`. The subset includes straight-line locals, constants, integer arithmetic, signed and unsigned comparisons, bit operations, shifts, rotations, bit counts, 8- and 16-bit sign extension, `drop`, `select`, typed selection and a final `return`.
- Up to 256 types, 128 functions and 128 exports. Names are ASCII identifiers up to 96 characters. Parameters, locals and peak value stack together have 32 slots. Each body has a limit of 1,536 input instructions including the end marker, and 1,536 lowered operations. Standard BLEX code and procedure limits also apply.
- The original Bled entry requires one memory declaration. This profile retains just its page limits. Memory access, imports, function calls, tables, data, external ports, start functions, structured loops, 64-bit operands, floats, machine-code and executable generation are outside this profile.
- `translate` writes Bled `BLX4` version 5 after a round trip. `verify` checks the digest, counts, types, data, procedure starts, select targets, local indices, stack effects and exact end within this profile. It does not provide general Wasm validation or authenticate the publisher.

## Running and stopping

`wasm run` accepts the module or the packed unit. It lifts the selected procedure to Bled `.blib`, compiles it to BLEX 3, runs it in the closed mock interpreter and compares the result with the BLX4 instructions. The two paths share unsigned primitive arithmetic. `--fuel N` and `--cases INPUT.json` follow [lib run](library.md). Express arguments and results in 0 through 4,294,967,295, including signed negatives represented by their unsigned bits.

Budget exhaustion stops with 101 and division by zero with 106. BLX4 stops with 112 for `-2147483648 / -1`. A single `wasm run` returns `stop=112` and `blex_stop=106` in that case. Running the exported `.blib` alone reports both arithmetic traps as 106. Use `wasm run` to distinguish them.

## Display a selection

```powershell
.\bin\bledc.exe wasm flow floor.wasm sub_floor --out floor.json
.\bin\bledc.exe wasm to-javascript floor.wasm sub_floor --out floor.mjs
.\bin\bledc.exe wasm to-bled floor.wasm sub_floor --out floor.bled
```

These displays cover a narrower profile with one or two arguments, no additional locals and operations such as subtraction, equality, unsigned less-than and selection. `flow` is intermediate data for a standalone procedure. `to-python` creates a Bled text view. No generated script is executed.

See [NOTICE](../NOTICE) for the source modules in Bled. Verification and translation in `src/wasm*.bled` run without Python, an external Wasm engine or a compiler service.

## Compile a standalone tool

```powershell
.\bin\bledc.exe wasm compile floor.wasm sub_floor --out floor.bled
.\bin\bledc.exe wasm compile floor.blx4 sub_floor --out floor.bto
.\bin\bledc.exe build-tool floor.bled --out rebuilt.bto
.\bin\bledvm.exe floor.bto 100 28
.\bin\bledvm.exe rebuilt.bto 28 100
.\bin\bledvm.exe floor.bto --licenses
```

The `.bled` output is Bled tool source. Review the expression in `evaluate`. The `.bto` file is a self-contained BTO1 program. Only that file and `bledvm.exe` are needed for execution. Neither the input module nor the compiler image is required. The two builds produce comparable bytes. The compiler links the required helpers, folds constant arithmetic and preserves trap order. Division by zero and signed division overflow have distinct `stop` values. Either yields exit 3.

`--cases FILE.json` accepts an array with `args` and optional `want` and `stop` for each record, up to 2 MiB and 8,192 cases. Inputs are unsigned 32-bit integers. A mismatch exits with 2. Only run BTO1 images that you built from trusted inputs.

## Check proposed external capabilities

`wasm policy requests.json` takes a list like the one below. It compares requested `declared` names with the `granted` set. Reserved prefixes `bled_gpu.`, `bled_simd.` and `bled_tensor.` are disabled by default. Even if `allow_extensions` is true, a grant must be listed. Optional `threads` and `memory_bytes` occur together. The defaults of 16,777,216 and 1 GiB can be changed for a trial with `max_threads` and `max_bytes`.

```json
[{"declared":["local.example"],"granted":["local.example"],"threads":4,"memory_bytes":1024}]
```

Each `index` gives the first denied position, starting at 0. Any denial yields exit 1. The command only evaluates the supplied data. It does not discover devices, launch processes or grant capabilities. `wasm selftest` checks eight addition and floor-subtraction cases, BLX4 round trips and a reserved name denial.

## Read-only file layout and function declarations

```powershell
.\bin\bledc.exe wasm files build tests\virtual_files.json --out layout.bin
.\bin\bledc.exe wasm files check layout.bin
.\bin\bledc.exe wasm files compare tests\virtual_files.json layout.bin
.\bin\bledc.exe wasm ports list
.\bin\bledc.exe wasm example --out calc.wasm
.\bin\bledc.exe wasm ports audit calc.wasm
```

`wasm files` generates the header, 32-byte rows, child indices, names, arguments and payload of the earlier `fs_image` layout in Bled. Supply an `argv` string list and `mounts` in JSON. Each mount has a virtual `name`, a `files` map of relative names to UTF-8 strings or `{"hex":"00ff"}` data, and an optional `dirs` list. The tool does not traverse host directories. Limits are 64 mounts, 16,384 file and directory entries, and an 8 MiB image. Arguments and payloads are stored in clear text. Use public test data only.

`check` reads ranges, directory relationships, ordering and padding and compares the full re-encoded image. Use `compare` with the original JSON to detect changes in file contents. The format carries no signature or executable code.

`wasm ports audit` is a static check of function declarations. It reads types, function imports, definition type indices and export names. It compares import names and types with the seven published declarations of the earlier Bled implementation. `i` denotes i32, `l` denotes i64, and results follow `>`. `wasm ports shim FILE.wasm` compares against the seven imported and 38 exported functions of the earlier bridge module in `_ports_data.py`. `unexamined` lists sections whose contents were skipped. This does not validate any code or grant permission to execute or use an import. Execution requirements for `wasm run` and the integer subset remain unchanged.

Use `wasm to-bled` to generate a single Bled function with the public export name. It requires a usable Bled identifier, outside the reserved words, built-ins, `main` and test names. Arguments are checked as unsigned 32-bit integers. Input values on the stack survive local reassignment and subtraction wraps modulo 2³². Link the file with your own entry point or pass it with your tests to `bledc bto test`. The Bled-only test suite checks the resulting values against the integer model, BLEX execution and `wasm bindings`. It does not load a JavaScript or Python runtime.
