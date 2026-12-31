# Show a location in context

[日本語](excerpt.ja.md) · [Text locations](text-locations.md) · [Guide](../README.md)

Use a position from the compiler or your editor to inspect a local UTF-8 file. For a file whose first line reads `合計📦=料金;` without a leading BOM, all four commands focus on the parcel.

~~~powershell
.\bin\bledc.exe text excerpt input.txt --line 1 --column 3
.\bin\bledc.exe text excerpt input.txt --byte 6 --ascii
.\bin\bledc.exe text excerpt input.txt --row 0 --utf16 2 --radius 2 --out here.json
.\bin\bledc.exe text excerpt input.txt --byte 6 --radius 2 --compare here.json
~~~

The first command prints

~~~text
1:3  U+1F4E6  byte 6  UTF-16 2
合計⟦📦⟧=料金;
~~~

- `--line` and `--column` count from one. The column defaults to one. `--byte` counts from the start of the file. `--row` and `--utf16` count rows and UTF-16 code units from zero. Positions inside a UTF-8 sequence, surrogate pair or CRLF, and out-of-range locations fail. A position can point to a line ending or `<EOF>`.
- `--radius` selects up to 1–96 Unicode scalars per side on the same line. The default is 24. `...` marks a cut. Input is a single local file up to 1 MiB. A leading UTF-8 BOM is skipped. Line endings and text are preserved.
- Controls, bidirectional formatting marks and private-use characters appear as escapes. `--ascii` escapes every non-ASCII scalar, for example `\u{732B}`, and places `^` and `~` below the target. Use it when your font or combining characters obscure the position.
- `--json`, `--out` and `--compare` include both renderings, the source SHA-256, half-open byte ranges, a candidate word and character properties. Use `--out` for a new file or `--compare` for a byte comparison against an earlier report with matching input and settings. Omit `--ascii` in these modes. Reports contain source text. Review them before sharing.

The candidate `word` is limited to the window. A true `touches_cut` means it may continue beyond an edge. Space, word and terminal hints adapt [Blood predicates](../NOTICE). These hints give no guarantee of grapheme boundaries, linguistic segmentation, cell widths or approval.
