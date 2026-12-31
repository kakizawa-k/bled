# Publication check

[日本語](scan.ja.md) · [Contents](../README.md)

Specify a file or directory in a stationary, trusted local copy. A finding includes a relative name, line number and category. No matched text or source line is printed. File names and paths in errors may themselves be private.

```powershell
.\bin\bledc.exe scan examples
.\bin\bledc.exe scan examples --words local.json --json
.\bin\bledc.exe pattern check checks.json
```

Example `local.json`. Words are literal. Patterns search within a single line. A category is reported once per line.

```json
{"words":["internal use","sample.1"],"regex":["(?i)\\btrial-[0-9]{4}\\b"]}
```

Example `checks.json`. Each case supplies a pattern and inputs. Optional `want` values must all match.

```json
[{"pattern":"(?i)^trial-\\d{4}$","inputs":["trial-0001","TRIAL-1000","trial-A"],"want":[true,true,false]}]
```

## Results

- Exit 0 means no findings within the selection, 1 means review, and 2 indicates failure or a limit. A clean result cannot guarantee safe publication.
- `secret_pem` marks a possible private-key header. `secret_assign` checks particular variable names with quoted assignments. `userpath` looks for home paths. `email` skips reserved domains. `word` covers custom rules. Name and whitespace checks use ASCII heuristics.
- Line 0 refers to the file itself. `link` covers symbolic links and Windows reparse points. `utf8` marks invalid text. `sensitive_file` covers `.env`, `.env.*` and the extensions `.priv .pem .key .p12 .pfx .pw`. The scanner skips their contents.
- In addition to upstream `scan.py` text names and extensions, this edition covers `.bled .blib .blg .blexasm`. It skips `.git` and `__pycache__` directories, unrelated file types and archive contents. BOM, CRLF and CR are supported.
- Concurrent changes and path substitution are outside this model. Linked ancestors and unreadable locations may abort a scan. Treat an abort as inconclusive.

## Patterns and limits

The unit is a UTF-8 scalar. The subset includes literals, `.`, `^ $ \A \Z`, classes and ranges, `|`, `(...)`, `(?:...)`, `* + ? {n} {n,} {n,m}`, a lazy suffix `?`, `\xHH` and `\uHHHH`. Initial `(?i)`, `\w \s \d \b` and their complements use ASCII. `\B` also matches the empty position in an empty line. Only presence is tested. There is no capture extraction, backreference, lookaround or Python fallback.

- Per pattern, 512 bytes, depth 20, repeat counts through 128, 96 terms per class and 1,024 states. A command allows six million state visits in total.
- Rules file up to 256 KiB with up to 512 words of 1,024 bytes each and 64 patterns.
- Each text file up to 32 MiB, total 64 MiB, line up to 256 KiB. Maximum depth 128, 65,536 entries, 20,000 findings and 2 MiB of relative names in findings.
- `pattern check` allows 512 groups and 50,000 inputs. Each input is a single line of up to 64 KiB. The VM also has its own execution budget.

The parser and fragment construction adapt parts of two files in Blood's `pkg/grammar/dfa`. See [changes and attribution](../NOTICE) and [MIT license](../licenses/Blood-MIT.txt).

## Test the output

`bled-dev privacy NEW_DIR` prepares synthetic files in a new directory and starts `scan` five times. It checks line two in ten text formats, five sensitive names whose contents the scanner skips, a run without custom words and a clean control. It compares full English and Japanese output, JSON, exit codes and diagnostics. No language runtimes are needed. The `.py` input contains only synthetic text.

Use `bled-dev run dev privacy TARGET --verify NEW_DIR` to recheck the records, with `win64` or `linux64` as the target. A separate check, `bled-dev run dev privacy --link-dir DIR`, takes a fixture containing only a symbolic link named `other.txt` and an extensionless file named `target`. It requires a single link finding and zero bytes of text read. Use a stationary, local test directory.
