# Reading source fragments in Bled

[日本語](grammars.ja.md) · [Usage](../README.md) · [Migrated grammars](../library/fragments.blg) · [Additional grammars](../library/surface.blg)

```powershell
.\bin\bledc.exe ingest list
.\bin\bledc.exe ingest read javascript tests\fee.js.txt --out unit.json
.\bin\bledc.exe ingest verify javascript tests\fee.js.txt unit.json
.\bin\bledc.exe grammar check library\fragments.blg
.\bin\bledc.exe grammar parse library\surface.blg javascript tests\fee.js.txt
.\bin\bledc.exe grammar compile library\surface.blg --out rules.json
```

`ingest read` emits a `bled.source/1` value with a language, backend and tree. `verify` parses the input again and compares JSON values. Exit codes are 0 for equality, 1 for a difference and 2 on input errors. Pass `ingest batch FILE.json` an array of objects with `language` and `source`. Each result is a comparison when the corresponding record includes `unit`, or the parsed unit otherwise. Batch limits are 512 records and 1 MiB of combined source.

Use `translate` to [emit another language](translation.md). The reader first checks 99 alternate forms across 54 languages. A match produces a `bled-pattern` tree.

## Scope

- The 31 migrated fragment grammars derive from the public Bled `ingest/profiles.py` and 16 referenced files. Lexical classes and optional constructs were adapted for Bled.
- The additional 48 profiles cover selected forms. For example JavaScript covers specific function and arrow forms with comparisons. Full language syntax, typing and runtime equivalence remain outside this parser. For these 79 profiles the `bled-fragment` trees can differ from Tree-sitter and Lark.
- Ladder and XSLT use a restricted XML reader. Element names, attribute names and namespace prefixes accept XML 1.0 name characters, including Japanese. DTDs and external entities are excluded. Python support covers Bled's flow notation. Source text is never submitted to an external interpreter.
- The parser consumes complete UTF-8 fragments of at most 256 KiB. The first match at a given end position wins a tie. Limits are 64 levels, 256 states and a parsing budget of 100,000 per invocation. G-code permits up to 1,024 nonempty blocks.

## Compare values under different inputs

```powershell
.\bin\bledc.exe observe javascript tests\fee.js.txt --inputs tests\amounts.json
.\bin\bledc.exe observe --batch tests\observations.inputs.json
```

The first example returns `[false,false,true,true]` for amounts `[0,99,100,101]`. The operator and threshold come from the source. Omit `--inputs` to see the plan kind and arguments without calculating values. `--batch` accepts an array of records with `language`, `source` and `inputs` keys. The batch limit is 256 records within 2 MiB. Each record takes up to 2,048 inputs and provides up to 1 MiB of results.

`observe` supports a subset of the forms parsed by `ingest`. It checks the complete statement, variable bindings, operations and ranges before using [patterns](../library/observations.json) and dedicated readers for 33 basic and 10 additional plan kinds. Bled computes comparisons, decimal bounds and rounding, row selection, waveforms and bounded buffer updates locally. There is no control of external equipment, live database access or general source execution. The [public inputs](../tests/observations.inputs.json) and [expected outputs](../tests/observations.expected.json) are adapted from upstream test data and stay outside the compiler.

## Write a grammar

```text
profile threshold
start: "check"i NAME (">=" | ">") INT ";"?
```

This matches `check amount >= 120;`. A `profile name` introduces one rule per line, including a mandatory `start`. Lines beginning with `#` are comments. Use JSON string literals, an `i` suffix for ASCII case folding, `|` for alternatives, `(...)` to group and `?` for the preceding optional term. Undefined references, cycles, nullable rules and excessive expansions fail. Limits are 16 group levels, 128 alternatives and 256 elements in a sequence.

`NAME`, `INT`, `SIGNED_INT` and `SIGNED_NUMBER` are built in. Prefix other classes with `@` as in `@CURRENCY`. See [lexical classes](../src/terminals.bled) and the two grammar files. Use all-uppercase rule names to wrap one terminal. `grammar compile` exports the expanded JSON rules. `grammar parse` compiles and reads the text grammar directly.

## Exchange a readable flow

```powershell
.\bin\bledc.exe view export examples\notes\op_0000000a01.flow.json --out review
.\bin\bledc.exe view import review\flow.py.txt --meta review\meta.json --out again.json
```

Keep `meta.json` alongside the review file `flow.py.txt`. The authoritative project comprises contracts, flows, figures and expression numbers. Validate imported changes together with their contracts in a separate working copy.
