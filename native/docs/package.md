# Make distribution ZIPs with Bled

[日本語](package.ja.md) · [Native compiler and values](words.md) · [Index](../README.md) · [Changes and attribution](../NOTICE)

`package` lists the files for a release and writes an uncompressed ZIP in a fixed order. Bled implements writing, checking and comparison without Python, external ZIP tools or a network connection. Run the examples in the Windows `Bled-words` directory. On Linux replace `.\bin\bledc-words.exe` with `./bin/bledc-words` and `win64` with `linux64`. Both accept relative paths with forward slashes.

## Send a service

~~~powershell
.\bin\bledc-words.exe package service examples/notes.bled --list
.\bin\bledc-words.exe package service examples/notes.bled --out notes.zip
.\bin\bledc-words.exe package check notes.zip
.\bin\bledc-words.exe package service examples/notes.bled --compare notes.zip
~~~

`--list` reports member names, lengths, offsets, executable flags and the total byte count as JSON. The service goes through normal compilation checks. The ZIP contains `Bled-service/service.bled` and four license and notice files. Supply either a service file or a project directory. The command omits neighboring mock database and request files. Review SQL, descriptions and any example data inside the definitions before sharing.

`--out` creates a new `.zip` file and reads it back to check the bytes. `--compare` regenerates all bytes from current inputs. Comparison fails when the resulting bytes differ. Both commands report `matched` on success. They leave existing files alone.

## Send an application

~~~powershell
.\bin\bledc-words.exe package app win64 mock examples/tickets.bled --kit . --out tickets.zip
.\bin\bledc-words.exe package app win64 mock examples/tickets.bled --kit . --compare tickets.zip
.\bin\bledc-words.exe package app linux64 tool src/core.bled tests/language.bled --out tool.zip
~~~

`Bled-app` contains an object for the target OS, `project.json`, a CMake project and the four notices. Supply a trusted kit for that target with `--kit` to include its static library. Without this option the recipient supplies a [library for linking](words.md). `tool` accepts a list of files or `--source-dir src`. `mock` builds a simulated service.

Only build and run packages from a source you trust. In an extracted `Bled-app`, use the following commands to link a Windows app with the included library.

~~~powershell
$lib = (Resolve-Path -LiteralPath .\lib\BledValues-1-words.lib).Path
cmake -S . -B out -A x64 "-DBLED_VALUES_ARCHIVE=$lib"
cmake --build out --config Release
.\out\Release\bled-app.exe --method GET --path /unknown
~~~

For a mock app with the Linux library, use the following commands.

~~~sh
cmake -S . -B out -DCMAKE_BUILD_TYPE=Release "-DBLED_VALUES_ARCHIVE=$PWD/lib/libbledvalues1_words.a"
cmake --build out
./out/bled-app --method GET --path /unknown
~~~

The tickets example returns 404 for this unknown route. To use example test cases, pass the path of a JSON file with `--cases` at runtime.

## Ship the compiler or the sources

~~~powershell
.\bin\bledc-words.exe package compiler win64 . --list
.\bin\bledc-words.exe package compiler win64 . --out compiler.zip
.\bin\bledc-words.exe package check compiler.zip
.\bin\bledc-words.exe package compiler win64 . --compare compiler.zip
.\bin\bledc-words.exe package source ../Bled-source --out source.zip
.\bin\bledc-words.exe package source ../Bled-source --compare source.zip
~~~

Use a matching `Bled-words` or `Bled-words-linux` directory or [a Release install](words.md) with `compiler`. The kit includes the target compiler and static library, rebuild sources, schemas, public examples, tests, English and Japanese documentation, and notices. The program is `bin/bledc-words.exe` on Windows and `bin/bledc-words` on Linux.

Use `source` with a public source root containing `native`, `bled`, `examples`, `LICENSE` and `NOTICE`. It includes the C17 bootstrap, C++ implementation, Bled sources, build instructions, tests, grammars, schemas and public examples. The examples include test data in `dev.db.json`. Executables and Python sources are excluded. See [words](words.md) for first-build instructions.

Review [the allowed paths](../src/package_paths.bled) or use `--list`. The packager reads those names only. Extra personal files in neighboring directories are outside the list. Use a clean public source tree. Keep files and directories unchanged during the operation. Review the contents even if all names match.

### Maintain the path list

Maintainers can use `dev catalog --root REPO --out names.bled` as described in [Development](development.md). Normal packaging reads only the reviewed list. Review the changes, update `native/src/package_paths.bled` and run `dev bootstrap` and `bled-dev check`. The compatibility workflow below creates the same list using BTO1.

~~~sh
bledc build-tool native/src/core.bled native/src/source_path.bled native/src/package_catalog.bled native/tools/package-list.bled --out names.bto
bledvm names.bto . reviewed.bled
~~~

## Static libraries

Bled reissues the library indices for Release installs. It checks both Windows indices against each other, checks the Linux index against member positions and checks 23 API entries on both platforms. It fixes member names, ownership and archive timestamps. On the supported MSVC Release layout it replaces the build path in the CodeView object name with `entry.obj`. Debug libraries stay in the build tree.

~~~powershell
.\bin\bledc-words.exe runtime archive win64 lib/BledValues-1-words.lib --out next.lib
.\bin\bledc-words.exe runtime archive win64 next.lib --compare lib/BledValues-1-words.lib
~~~

To rebuild value processing from current Bled sources, start with a matching library from a trusted source. The platform adapter stays unchanged. With the original sources the second comparison succeeds. If you change `values/src`, use `--compare next-values.lib` to check the result against another rebuild.

~~~powershell
.\bin\bledc-words.exe runtime rebuild win64 lib/BledValues-1-words.lib values/src --out next-values.lib
.\bin\bledc-words.exe runtime rebuild win64 lib/BledValues-1-words.lib values/src --compare lib/BledValues-1-words.lib
~~~

On Linux use `runtime archive linux64 lib/libbledvalues1_words.a --out next.a`. The command is specific to static libraries built by this project. Object length, timestamp fields and auxiliary data may still depend on the toolchain and build paths used for the OS adapter. This procedure does not establish provenance or detect all possible private information.

## What a check establishes

- `package check` neither extracts nor executes files. For the Bled profile, it checks local and central headers, CRC-32, paths, modes, ordering, offsets, the end record, required files and matching license notices. It also checks the target headers of supplied programs and objects and the format of any included static library. The archive index must bind each external name to its actual defining member, including MSVC common data. The object checks cover the symbol and string tables for this build format. They do not validate instruction behavior.
- Valid structure alone gives no assurance of origin. To detect changed data even when someone updates the CRC, run `--compare` with trusted inputs and a trusted compiler. These commands do not sign or admit files. `approved` is always false.
- The format uses stored entries, 1 to 2,048 files, up to 16 MiB per file and 32 MiB overall, a fixed date of January 1, 1980 and ASCII paths sorted by byte value. It excludes general ZIPs, compressed distributions, encryption, ZIP64 and symlinks. Use an extractor that preserves executable modes.
- References include [the ZIP specification](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT), [PE and COFF](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#archive-library-file-format), [CodeView](https://github.com/microsoft/microsoft-pdb/blob/master/include/cvinfo.h#L3068) and [GNU ar](https://sourceware.org/binutils/docs/binutils/ar.html) together with the [ELF symbol table](https://gabi.xinuos.com/elf/05-symtab.html). [NOTICE](../NOTICE) credits the adaptations from Blood. [The license file](../licenses/Blood-MIT.txt) contains its MIT terms.
