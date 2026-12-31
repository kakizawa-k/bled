# Find a position in a Bled source file

[日本語](text-locations.ja.md) · [Input units](input-units.md) · [Contents](../README.md)

`text locate` relates byte offsets to source lines and editor positions. `text review` reports selected characters that are hard to see. Both commands leave the input unchanged. Use `.\bin\bledc.exe` on Windows or `./bin/bledc` on Linux.

## Coordinate conventions

Consider a UTF-8 file called `sample.bled` starting with `a猫😀z` and no byte order mark. The first three commands identify the same emoji. The input for this example only needs to be valid UTF-8.

~~~text
bledc text locate sample.bled --byte 4
bledc text locate sample.bled --line 1 --column 3
bledc text locate sample.bled --row 0 --utf16 2
bledc text review sample.bled --out markers.json
bledc text review sample.bled --strict --compare markers.json
~~~

| Character | `--byte` | `--line` | `--column` | `--row` | `--utf16` |
|---|---:|---:|---:|---:|---:|
| a | 0 | 1 | 1 | 0 | 0 |
| 猫 | 1 | 1 | 2 | 0 | 1 |
| 😀 | 4 | 1 | 3 | 0 | 2 |
| z | 8 | 1 | 4 | 0 | 4 |

- `byte` is a zero-based offset into the original file. If there is a leading UTF-8 BOM, the first available position is byte 3. Offsets in the BOM are rejected.
- `line` and `column` are one-based. Each Unicode scalar counts once, including a tab or a combining mark. This is independent of display width.
- `row` and `utf16` are zero-based. Supplementary characters occupy two UTF-16 code units. In the example, `--row 0 --utf16 3` is invalid because it points inside the emoji.
- LF, CRLF and CR each break a line. The start of a line break represents the end of the current line. A position inside CRLF is invalid. The end of the file is valid and starts another line after a trailing line break.
- The entire file must be valid UTF-8 and at most 1 MiB. Out-of-range or malformed positions, an offset inside a character and comparison errors give exit code 2.

## Characters to review

Four predicates adapted from Blood identify selected controls, text direction markers, special spaces and fillers. Normal tabs and line breaks, ordinary spaces and a leading BOM are excluded. For the exact scope see [the implementation](../src/text_classes.bled). Joiners have legitimate uses in emoji and other writing.

`findings` gives the total and `examples` holds at most the first 256 results. With `--strict` the review returns 3 if it finds anything. By default the exit code is 0 on successful completion. Both commands accept `--out` for a new JSON file or `--compare` for comparison with previous output. No characters are removed and no approval is granted.

In the tool language, `//` comments now end at any of the three line breaks above. Literal line breaks inside strings remain invalid.

References　[RFC 3629](https://www.rfc-editor.org/rfc/rfc3629.html#section-3) · [Unicode FAQ](https://www.unicode.org/faq/utf_bom.html) · [Language Server Protocol 3.17, Position](https://github.com/microsoft/language-server-protocol/blob/gh-pages/_specifications/lsp/3.17/types/position.md)
