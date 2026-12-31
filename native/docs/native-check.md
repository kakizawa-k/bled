# Read back a native executable made by Bled

[日本語](native-check.ja.md) · [Build with the native compiler](system.md) · [Contents](../README.md)

Use `inspect native` on the output of `compile win64` or `compile linux64` to see the libraries required and the position of the generated code. It reads the file as data without starting it. Both hosts can check both formats. Use the compiler from `Bled-native` or `Bled-native-linux`. Choose the block for your host and use new destinations.

~~~powershell
.\bin\bledc.exe inspect native .\bin\bledc.exe
.\bin\bledc.exe new fee.bled --tool
.\bin\bledc.exe compile win64 tool fee.bled --out windows-fee
.\bin\bledc.exe compile linux64 tool fee.bled --out linux-fee
.\bin\bledc.exe inspect native windows-fee\bled-app.exe --out windows.json
.\bin\bledc.exe inspect native linux-fee\bled-app --out linux.json
.\bin\bledc.exe inspect native windows-fee\bled-app.exe --compare windows.json
.\bin\bledc.exe compile win64 tool fee.bled --compare windows-fee
~~~

~~~sh
./bin/bledc inspect native ./bin/bledc
./bin/bledc new fee.bled --tool
./bin/bledc compile win64 tool fee.bled --out windows-fee
./bin/bledc compile linux64 tool fee.bled --out linux-fee
./bin/bledc inspect native windows-fee/bled-app.exe --out windows.json
./bin/bledc inspect native linux-fee/bled-app --out linux.json
./bin/bledc inspect native linux-fee/bled-app --compare linux.json
./bin/bledc compile linux64 tool fee.bled --compare linux-fee
~~~

## Reading the report

Use `--out` to write a new JSON file. With `--compare` the compiler reads the complete executable again, computes the report including the SHA-256 digest and compares every byte with the saved report. With neither option it prints the report to standard output. An unsupported layout, existing output, read error or difference returns 2.

| Field | Meaning |
|---|---|
| `target`, `container`, `entry` | Target OS, format and relative start address |
| `sections` | Name, file offset, relative address, logical size, stored size and access. `file` means the section only appears on disk |
| `libraries`, `imports`, `interpreter` | Dynamic dependencies, function names and Linux loader |
| `text`, `unwind_records` | Code size in bytes and number of Windows procedure records |
| `sha256` | Digest of the entire file |

## Limits

- Only the Bled native x86-64 layout is supported. On Windows the reader checks four PE32+ sections and one of two fixed import tables. The integrated tool uses one library with 23 imports. The existing system profile uses two libraries with 25 imports. On Linux it checks eleven named ELF64 sections, eight program headers, one library and 19 imports. Checks include order, lengths, placement, alignment, import tables and zero-filled regions. The input limit is 32 MiB.
- A change to one byte of code or data may leave all header checks intact. Use `--compare` against a known report to detect changed file contents. To check the connection to source, use the final `compile ... --compare` command to regenerate and check the executable and companion files.
- The reader does not execute or rebuild the program, verify the publisher, sign or approve anything. Use `inspect FILE.blex` to read BLEX files as before.

## Sources

[Three functions adapted from Blood](../src/native_fields.bled) handle the REX prefix for word calls, COFF machine classification and power-of-two alignment checks. See the [change record](../NOTICE) and [MIT terms](../licenses/Blood-MIT.txt).

## Comparing an object with an executable

From the kit root run `bin/bled-dev run dev link-check win64 notes --faults --out notes.json`. Use `linux64` for Linux. Both targets are available on either host. The checker never runs the input files. Choose `language`, `decimal`, `files`, `digits`, `notes`, `tickets` or `compiler`. Set `--root` to a kit or source checkout.

`--image FILE` checks a supplied image against a fresh build. `--object FILE` additionally compares every byte of the corresponding COFF or ELF object. Omitted inputs are built from local sources in memory. Rerun with `--compare notes.json` to check a report. The checker examines public calls in the object, integrated value routines, branches, failure returns, function extents and the Windows unwind table. `--faults` is available for samples and changes one site at a time. This is a self-test using the same intermediate instructions and the same generators. It gives no publisher or third-party assurance.
