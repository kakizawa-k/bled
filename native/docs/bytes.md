# Single-byte functions

[日本語](bytes.ja.md)　[Library language](library.md)　[Definitions](../library/bytes.blib)

Run these commands in the distribution directory. `lib run` compiles a procedure, checks its closure for external operations and calls it in the BLEX interpreter.

```powershell
.\bin\bledc.exe lib run library\bytes.blib byte_ascii_upper 97
.\bin\bledc.exe lib run library\bytes.blib byte_reverse_bits 13
.\bin\bledc.exe lib run library\bytes.blib byte_is_json_space 12
.\bin\bledc.exe lib build library\bytes.blib --out local-bytes.blex
```

The first three `values` arrays are `[65]`, `[176]` and `[0]`. Library 51000 accepts **one integer between 0 and 255**. The caller enforces that range. The BLEX ABI carries 32 bits and does not enforce the upper bound. Each function returns one integer. Predicates return one for true and zero for false. This optional library is compiled separately from the standard application library.

| Export | Meaning |
|---|---|
| `byte_is_ascii_digit`, `byte_is_ascii_upper`, `byte_is_ascii_lower` | Decimal digit, uppercase or lowercase letter |
| `byte_is_ascii_alpha`, `byte_is_ascii_alnum` | Letter or alphanumeric character |
| `byte_is_ascii_hexdigit`, `byte_is_lower_hex` | Hex digit, with the latter accepting only digits and a–f |
| `byte_ascii_lower`, `byte_ascii_upper` | ASCII case conversion, preserving all other input |
| `byte_reverse_bits` | Reverse the order of eight bits |
| `byte_is_json_escape` | Quote, backslash, slash, b, f, n, r or t after a backslash. Handle `u` separately |
| `byte_needs_json_escape` | Below 32, quote or backslash |
| `byte_is_utf8_continuation` | In 128–191. Does not validate a full UTF-8 sequence |

Choosing the right whitespace predicate affects which documents a parser accepts.

| Export | Accepted decimal bytes |
|---|---|
| `byte_is_json_space` | 9, 10, 13, 32 |
| `byte_is_ascii_space` | 9, 10, 12, 13, 32 |
| `byte_is_space` | 9, 10, 11, 12, 13, 32 |

## Origin and reproduction

The expressions adapt six Blood files listed in [NOTICE](../NOTICE). Origin paths and line numbers precede each internal procedure. Keep the MIT notice at the top of `bytes.blib` when copying it.

The optional source tool `tools/blood-byte.bled` reads a trusted, pinned checkout and manifest. The research workspace contains `inventory/byte-inputs.json` and `inventory/byte-names.json`. The ZIPs omit these and the Blood checkout. To regenerate the study in a new directory using a configured `build` tree, run the following commands from that workspace.

```powershell
cmake --build build --config Release --target bled-byte
.\build\Release\bled-byte.exe inventory\byte-inputs.json --root blood --out study-new --library inventory\byte-names.json
```

The tool handles small expressions with a single `u8` parameter and a `u8` or `bool` result. It checks digests, ranges, types, constants and dependencies, and handles conditions, limited `match` patterns, local assignments, calls and integer expressions. We compared all 256 inputs with a separate test reader and ran the BLEX output using the native and VM tools. This study does not run a Blood compiler, perform general name and type resolution, or guarantee provenance or licensing. Recheck these assumptions when changing the revision, manifest or use case.
