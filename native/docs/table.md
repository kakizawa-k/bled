# Generate and check English or Japanese direction tables

[Additional inputs](alternates.md) · [Conditional projections](receipts.md) · [日本語](table.ja.md)

Run from the extracted kit with fresh output names. On Windows use `bin/bledc.exe`.

~~~sh
bin/bledc measure table tests --lang en --out matrix-en.md
bin/bledc measure table tests --lang en --check matrix-en.md
bin/bledc measure table tests --lang en --compare matrix-en.md
bin/bledc measure table tests --lang ja --out matrix-ja.md
~~~

Rows are the 82 inputs. The 82 outputs are split among 13 discipline tables. Each matching direction has one mark even if it has several examples. The initial pair uses `✓`. Domain outputs use `✓+`, earlier input examples `✓²`, pattern targets `✓³`, document or contact pairs `✓⁴`, and alternate input programs `✓⁵`. For all matching behaviors in one direction use a query such as `measure directions tests --all --from javascript --to sql`. The observations came from the supplied records.

## Scope of comparison

- `--out` writes a new Markdown document and reads all tables back.
- `--check` reads the specified document and compares the 13 headings, columns, row order, format labels and all 6,724 cells including the exact superscripts. Surrounding prose is outside the scope of this check. This works with `docs/layer3-matrix.md` and `docs/layer3-matrix.ja.md` in the original repository. The published files are unnecessary for generation.
- `--compare` checks every byte of the document including prose. A report distinguishes `table_match` and `whole_document_match`. Use a UTF-8 document up to 1 MiB with space-padded pipe separators. `--check` accepts LF and CRLF.
- Adding `--receipts FILE.json` produces a conditional projection. The special `✓⁶` mark only applies to deductions covered by the supplied records. The projection establishes neither record origin nor approval for publication.

Failures return exit code 2. A missing comparison file remains absent. English is the default.
