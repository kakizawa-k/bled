# Contributing

Bled is at the research stage. Contributions are welcome, and the bar for a number or a claim is high on purpose:
every number in these documents came from the protocol in [docs/measurement_rules.md](docs/measurement_rules.md),
and a contribution that adds a number, a check, or a claim of "it works" follows the same protocol.

## Before you start

- Open an issue first for anything larger than a typo or a small fix, so that nobody builds the same thing twice.
- When your first change is merged, you are added to [CONTRIBUTORS.md](CONTRIBUTORS.md) with the name or handle you choose.
- Report a security hole privately, as described in [SECURITY.md](SECURITY.md), not in a public issue.
- By contributing you agree that your contribution is licensed under the Apache License 2.0 (the license of this
  repository; section 5 of the license). Questions: info@blendix.net.

## Make a change

1. Standard library only. Do not add a required dependency (an optional extra may name a library, but the code must
   never import it at module load).
2. Keep each English document and its `.ja.md` twin in step: a change to one is a change to both.
3. Run the checks from a folder outside the source tree, with the tree on `PYTHONPATH`:

   ```
   python -X utf8 -B -m bled selftest
   python -X utf8 -B -m bled.measure selftest
   python -X utf8 -B -m unittest discover -s tests
   python -X utf8 -B -m bled scan . --words <your word table>   # before you publish anything of your own
   ```

   `selftest` starts a runtime and a fake database for a moment on 127.0.0.1 ports 8720 and 8723. Do not run it
   while something else uses those ports. Tests that need a real PostgreSQL are skipped unless you name a throwaway
   server (see `tests/test_guard.py`); never point them at a database you care about.
4. Do not commit keys, tickets, passwords, tokens, or personal data. `seal.priv` is a secret.

## Report a measurement (a new number, a new check, a changed result)

Follow [docs/measurement_rules.md](docs/measurement_rules.md) and [docs/playbook.md](docs/playbook.md). In short:

- **Lines first.** Write the pass and fail conditions before you run anything, and do not move, add to, or reword them
  afterwards. A line you cannot meet is reported as not met, with what would have to be added.
- **One line per check**: `PASS`, `FAIL`, `FINDING` (breaks no line, but a reader who decides whether to rely on the
  design should know it) or `INFO`, then a total. A failing line is reported first, not hidden in a pass count.
- **Say "passed" or "verified" only for what you ran to the end.** Otherwise write: tried, expected, actual.
- **Your own seed is a declaration.** Mark such a number with a dagger (†) until someone else reproduces it from a
  clean start with a seed they chose. Say who ran what.
- **Show that the check can fail**: plant faults one at a time, in the thing and in the check itself, and show that
  the check catches them (`python -m bled.measure mutants`). A fault that survives is reported.
- **Count the whole need first**; do not add stop conditions one at a time as they appear.
- **Keep child processes under a memory cap and a time limit** (`bled.measure.memcap.run_capped`). Stop only the
  processes you started, by pid, after reading their command line; never by name.
- Report rule breaks first, accidental ones included.

`python -m bled.measure init <name> --dir <where>` creates a measurement folder with these files.

## Style

Messages that a tool prints say what is wrong, where, and how to fix it, in English (`BLED_LANG=ja` selects Japanese).
Prefer a small, plain change to a clever one.
