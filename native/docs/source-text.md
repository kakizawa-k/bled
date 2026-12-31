# Check source encoding and line endings

[日本語](source-text.ja.md) · [Compiler guide](../README.md)

Run the following from the Windows distribution directory.

```powershell
.\bin\bledc.exe text inspect tests\invoice.blib src\tool.bled
.\bin\bledc.exe text check tests\invoice.blib
.\bin\bledc.exe text normalize tests\invoice.blib --out copy.blib
.\bin\bledc.exe text normalize tests\invoice.blib --compare copy.blib
```

`inspect` returns JSON metrics without printing source text. `check` prints the same report and exits with 3 for a flagged input. A clean file contains valid UTF-8, no BOM or CR, no C1 characters and no ASCII controls apart from TAB and LF. Errors such as a missing file return 2.

`normalize` removes a leading UTF-8 BOM and converts CRLF and CR to LF. It preserves other whitespace, a missing final newline and Unicode composition. Malformed UTF-8, interior BOMs and disallowed controls prevent writing. `--out` creates one new file. `--compare` compares the computed bytes with an existing file.

| Field | Meaning |
|---|---|
| `bytes`, `bom`, `inner_bom` | Original size, presence of a leading BOM, count of later BOMs |
| `valid_scalars` | Scalar count excluding the leading BOM and malformed sequences. CRLF counts twice |
| `invalid_sequences`, `invalid_bytes` | Number of malformed sequences and their total length, including a truncated suffix |
| `examples` | Up to 16 affected spans. Zero-based raw offset, one-based line and column |
| `lines`, `lf`, `crlf`, `cr` | Physical line count and line terminators. An empty file has zero lines. A final terminator adds no empty line |
| `max_line_bytes`, `trailing_lines`, `trailing_bytes` | Maximum line length excluding its terminator, lines ending in spaces or tabs, total bytes of such whitespace |
| `nul`, `ascii_controls`, `c1` | ASCII controls include NUL and exclude TAB, CR and LF |
| `unicode_separators` | The combined count of U+2028 and U+2029. Normalization preserves both |

A column counts each scalar, tab or malformed sequence once and skips the initial BOM. Display width can differ. A tool-language compilation reports its first encoding error in the same coordinates.

Supply up to 256 explicit regular files, 1 MiB each and 4 MiB in total. Normalize one file at a time. Encoding checks do not verify program behavior or confidentiality.
