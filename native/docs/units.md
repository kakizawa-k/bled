# Character and integer helpers and finite result tables

[日本語](units.ja.md) · [Definitions](../library/units.blib) · [Library language](library.md) · [Credits](../NOTICE)

Run these commands from the distribution directory. `units.blib` is optional. The default service library and BLEX instruction set are unchanged. Choose a new destination for the table.

```powershell
.\bin\bledc.exe lib check library\units.blib
.\bin\bledc.exe lib run library\units.blib utf16_high 55357
.\bin\bledc.exe lib run library\units.blib utf8_second 240 159
.\bin\bledc.exe lib run library\units.blib month_days 2 1
.\bin\bledc.exe lib table library\units.blib byte_equal_fold --bits 8,8 --out fold.bin
```

The three `run` commands return `[1]`, `[1]` and `[29]` respectively. Booleans use 0 and 1. `month_days 13 0` returns `[0]` for an invalid month.

## Enumerate a finite input domain

Pass one width per argument to `lib table --bits`. Use 1–8 positive widths totaling up to 16 bits. Each row contains 1–8 unsigned 32-bit outputs in return order. The first argument occupies the high bits and the last argument varies fastest. The file contains four little-endian bytes per output, with no header.

For `8,8` the table has 65,536 rows. The value of `byte_equal_fold(65,97)` occupies four bytes at zero-based byte offset `4 × (65 × 256 + 97)`. Standard output reports row count, output arity, instruction count, byte length and SHA-256. Use `--bits 8,1` for 512 rows or `--bits 16` for 65,536 rows.

- The selected function and its callees may use integer arithmetic, locals, branches, procedure calls and returns. Memory access and external operations are rejected.
- The compiler generates a BLEX loop for each block that fits the region and verifies the instructions normally. Single calls cross-check the first, middle and last rows and rows around the first chunk boundary. `--fuel` defaults to a maximum of 30,000,000 instructions including those calls. Validation errors, exhaustion and abnormal stops prevent table output.
- The tested widths below describe this edition's self-tests. Rows totaling up to 16 bits are enumerated for those widths. The 32-bit rows use boundary values and a fixed seed. The original `wide_matches_upper` inputs are both 16-bit units. Its table covers the eight-bit subset of each argument. For `divide_255` it covers the low 16-bit subset of the 32-bit input.

| Function | Tested widths | Behavior and input constraints |
|---|---|---|
| `utf16_high` | 16 | UTF-16 high surrogate |
| `utf16_low` | 16 | UTF-16 low surrogate |
| `utf16_printable` | 16 | UTF-16 unit excluding C0, DEL and C1. Surrogate halves are accepted as units. |
| `wide_separator` | 16 | Slash and backslash in a UTF-16 unit |
| `wide_ascii_letter` | 16 | ASCII letter in a UTF-16 unit |
| `wide_matches_upper` | 8 + 8 | Match a UTF-16 unit to an uppercase ASCII letter ignoring ASCII case. A second argument outside A–Z yields false. |
| `byte_equal_fold` | 8 + 8 | Byte equality ignoring ASCII case |
| `drive_pair` | 8 + 8 | Drive letter before colon or vertical bar |
| `json_delimiter` | 8 + 8 | JSON comma, whitespace or the specified closing byte |
| `json_leaf_end` | 8 + 8 | Same JSON delimiter test for leaf values |
| `utf8_second` | 8 + 8 | First UTF-8 continuation byte after a lead. A lead outside C2–F4 yields false. |
| `utf8_c1_pair` | 8 + 8 | UTF-8 byte pair for a C1 control |
| `month_days` | 8 + 8 | Month length. Return zero outside months 1–12 and leap flags 0–1. |
| `json_scalar_end` | 8 + 1 | JSON scalar terminator at top level or inside an array or object |
| `label_byte` | 8 + 1 | ASCII label byte, with optional dot |
| `receipt_byte` | 8 + 1 | Lowercase letter, digit, dot, underscore, hyphen or optional uppercase letter |
| `vowel_lower` | 8 + 1 | Lowercase vowel including y when enabled |
| `literal_digit` | 8 + 1 | Digit in base ten or hexadecimal |
| `path_separator` | 1 + 8 | Path separator, backslash only in verbatim mode |
| `utf8_width_limit` | 8 | Largest scalar for a UTF-8 width. Return zero outside 1–4. |
| `utf8_width` | 32 | UTF-8 width, zero for invalid scalars |
| `unicode_scalar` | 32 | Unicode scalar |
| `unicode_noncharacter` | 32 | Unicode noncharacter. False outside Unicode. |
| `entity_scalar` | 32 | Nonzero Unicode scalar for entity values |
| `lower_ascii` | 32 | Lowercase an uppercase ASCII value and preserve other values |
| `xml_character` | 32 | Legal XML 1.0 character |
| `saturating_sub` | 32 + 32 | Unsigned difference clamped at zero |
| `power_of_two` | 32 | Positive power of two |
| `divide_255` | 16 | Divide a product of two bytes by 255 with rounding. Return zero above 65,025. |
| `skin_tone_modifier` | 32 | One of the five skin tone modifiers |
| `terminal_hazard` | 32 | C0, C1, DEL, line breaks or directional controls for terminal output |

Each definition records the corresponding Blood file and line. Some helpers make upstream caller preconditions explicit and define a result for values outside them. The tables record execution of the BLEX output from this library. The tests do not execute the Blood compiler.
