# Build x64 arithmetic programs with Bled

[日本語](objects.ja.md) · [Library language](library.md) · [Compiler guide](../README.md)

## 1. Build an executable directly

Run these commands in the Windows x64 distribution directory. `program` turns a function in [invoice.blib](../tests/invoice.blib) into an executable. Generation and execution require no Python, C or C++ compiler, external assembler or linker. The first build of the Bled compiler from source still needs CMake and C++20.

```powershell
.\bin\bledc.exe program win64 tests\invoice.blib invoice --out bill
.\bin\bledc.exe program win64 tests\invoice.blib invoice --compare bill
.\bill\program.exe 120 3 10
```

```json
{"values":[360,36,396],"stop":0,"fuel_used":40}
```

Supply the unit price, quantity and tax rate as an integer percentage. The application returns the subtotal, tax from integer division, and total. Each operation keeps the low 32 bits and can wrap. Do not use this example for actual billing.

To make your own function, save this as a UTF-8 file named `square.blib`.

```text
library 23
export square 1 1
fn square(n) -> 1
    return n * n;
end
```

```powershell
.\bin\bledc.exe program win64 square.blib square --out square
.\square\program.exe 12
.\bin\bledc.exe lib run square.blib square 12
```

Keep licenses and notices with the output when redistributing it. Supply the exact number of decimal arguments expected by the function, each from 0 through 4,294,967,295. Separate them with spaces or tabs. The reader excludes signs, fractional parts, exponents and non-ASCII digits.

| Process status | Meaning |
|---|---|
| 0 | Success with zero to eight outputs in `values` |
| 2 | An argument has the wrong format or the count is wrong. See `error` |
| 3 | The calculation stopped. `stop` is 101 for an exhausted instruction budget or 106 for a zero divisor. The result list is empty |
| 4 | A write to standard output failed |

Set `--fuel N` at build time to a limit between 0 and 30,000,000. The default is 1,000,000. Consumption includes the BLEX adapter for calls and returns, matching `lib run`.

## 2. Call a function from another application

`object` emits a relocatable Windows x64 COFF object containing the calculation. Building the separate C example requires CMake and a C toolchain. The commands below use a Visual Studio generator.

```powershell
.\bin\bledc.exe object win64 tests\invoice.blib invoice --out calc
.\bin\bledc.exe object win64 tests\invoice.blib invoice --compare calc
cmake -S tests\object-demo -B link -A x64 "-DINVOICE=$((Resolve-Path .\calc).Path)"
cmake --build link --config Release
.\link\Release\invoice.exe 120 3 10
```

`bled.h` declares the function and required frame size. `module.obj` has one external definition and a read-only code section with no external references. See the [C example](../tests/object-demo/main.c).

```c
uint32_t frame[bled_words_xinvoice] = {1000, 0, 120, 3, 10};
uint32_t stop = bled_u32_xinvoice(frame, bled_words_xinvoice);
```

| Index in 32-bit words | Purpose |
|---|---|
| 0 and 1 | Instruction budget and actual consumption |
| 2 through 9 | Inputs starting at 2 |
| 10 through 17 | Outputs, valid on success only |
| 18 and up | Private scratch space initialized as needed on each call |

Pass the length in 32-bit words. The caller must supply a contiguous readable and writable array of that length, exclusive to this call. The arithmetic status is 0, 101 or 106. A null pointer, insufficient declared length or out-of-range budget returns 120. The function cannot determine whether a non-null pointer is valid or the actual allocation matches its declared length.

## Target Linux x86-64

The Windows compiler can emit Linux executables and relocatable objects.

```powershell
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --out bill-linux
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --compare bill-linux
.\bin\bledc.exe object linux64 tests\invoice.blib invoice --out obj-linux
```

Copy the generated directory to Linux x86-64. Set the executable bit if needed.

```sh
chmod +x bill-linux/program
./bill-linux/program 120 3 10
```

`program` is a static ELF64 arithmetic executable. It prints the same JSON as the Windows version. Each argument must consist of ASCII decimal digits, with no literal quote characters. It only writes to standard output and exits. No Python, Bled VM or C library is needed to run it. Code is readable and executable. The frame and stack are readable and writable. This unsigned research edition uses a fixed load address.

`module.o` uses the System V AMD64 calling convention with the declarations in `bled.h`. Windows `module.obj` uses a different file format and calling convention. The writer checks the arithmetic portion of `program` against the code in `module.o`. See the [ELF header](https://gabi.xinuos.com/elf/02-eheader.html) and [section header](https://gabi.xinuos.com/elf/03-sheader.html) references.

## Implementation and limits

- [BLEX verification](../src/blex.bled) precedes [frame planning](../src/x64_plan.bled). The 26 supported instructions cover 32-bit integer arithmetic, locals, stack manipulation, branches, loops and acyclic calls. Reachable instructions for memory access, HTTP, database work and external calls are rejected. The source must omit constant data and statement declarations.
- Limits are eight inputs and eight outputs per function, 64 call levels, 32,768 expanded instructions and 4 MiB of calculation code. The instruction budget cannot guarantee time or memory usage.
- The [emitter](../src/x64_emit.bled) adapts selected instruction forms from Bled's `runtime/x64.py` and `runtime/x64x.py`. [COFF checks](../src/x64_coff.bled) adapt Blood's header checks. The [PE32+ writer](../src/x64_pe.bled) changes Bled's earlier layout and combines the [console frontend](../src/x64_console.bled) with the arithmetic section. Its four operating system calls are `GetCommandLineW`, `GetStdHandle`, `WriteFile` and `ExitProcess`.
- `layout.json` maps byte offsets in the arithmetic code to linked BLEX instruction indices and byte offsets in the BLEX instruction stream. `program` additionally emits a binary (`program.exe` on Windows, `program` on Linux) and `program.json`. `code_at` gives the file offset of the arithmetic function.
- `--out` requires a new directory. `--compare` regenerates the project and checks both the exact file list and every byte. The arithmetic bytes in the object and the executable are identical. Outputs are unsigned research artifacts. Only run products generated from sources you control and have compared.
