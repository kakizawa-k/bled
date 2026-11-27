# Install

Status: early. This page describes what exists in the tree today. The commands in it were run from a scratch directory outside the tree, with the package found through `PYTHONPATH` (2026-11-27, Windows 11, Python 3.12). `pip install` was **not** run for this page, and nothing was tried on a clean machine; see "Install with pip" below.

## What you need

- Python 3.12 or later (`requires-python = ">=3.12"`).
- Nothing else for the commands in `docs/quickstart.md`: the package has no required dependencies, and those commands need no network and no database.
- Optional: the `cryptography` package (extra name `sign`). If present, the self-test also cross-checks the built-in Ed25519 against it; signing falls back to the built-in reference implementation (RFC 8032) when it is absent.
- For the machine-code runtime commands (`runtime`, `dev`): Windows x64. On other systems `runtime`, `dev up` and `dev down` print `NOTRUN` (cannot run on this OS) and stop with exit code 2; the self-test reports item (h) as `NOTRUN` with the reason and still exits 0; `bled run` (reference runtime) works on any system.

## Run from a checkout (the way this page was checked)

From the directory that contains the `bled/` package and `pyproject.toml`, or from anywhere with `PYTHONPATH` set to that directory:

```
python -X utf8 -B -m bled --help
python -X utf8 -B -m bled selftest
```

`-X utf8` keeps the output readable on a Windows console; `-B` stops Python from writing bytecode into the tree. Neither is required. Messages are in English (`BLED_LANG=ja` for Japanese; the lines of the whole-figure rules are Japanese either way).

From a directory outside the tree (set the package path once per shell; details in `docs/reference_cli.md`):

```
# bash, from the root of this repository (the directory that contains bled/)
export PYTHONPATH=$PWD
# PowerShell
$env:PYTHONPATH = (Resolve-Path .).Path
# cmd.exe
set PYTHONPATH=%CD%
```

Without it you get `No module named bled`. `python -m bled doctor` checks the machine (Python, OS, signing library, runtimes, PostgreSQL client, ports 8720 and 8723). `python -m bled new <dir>` writes a one-operation starting project that passes to the seal.

`selftest` printed `PASS 11, FAIL 0, NOTRUN 0` in about 30 seconds on one machine (2026-11-27). Its item (h) starts the machine-code runtime and a fake database on ports 8720 and 8723 for a moment; do not run it while something else uses those ports.

## Install with pip

`pyproject.toml` names the package `bled` (version 0.0.1, license Apache-2.0), a console script `bled`, the standard build backend `setuptools.build_meta` (needs `setuptools>=68`), and the optional extra `sign`.

```
pip install .            # not run for this page: unconfirmed
pip install ".[sign]"    # not run for this page: unconfirmed
```

Installing fetches the build tool from a package index, so it needs network access. The author of this page did not run it; treat it as the intended route, not a checked one. Until it is confirmed, the checkout route above is the one that was run.

## What is not in the package yet

- The emitter is minimal: it turns a contract and a flow into a mouth binary for the operation shapes of `examples/notes` (login gate, input checks, role gate, reads and writes, an idempotency key, one queued job, a bounded loop). Other shapes stop with `cannot emit`.
- `figures check` checks the four whole-system figures against the contracts, in both directions. The tool that derives those figures from code and run records (`docs/whole_figures.md`) is not included.
- The database side: `bled guard` installs the guard into a PostgreSQL 16 you name (`python -m bled guard install --port N --db NAME`; it never deletes an existing database unless you pass the explicit argument). `python -m bled demo` builds a throw-away PostgreSQL for you; see `docs/quickstart.md`.
- The translating compiler and the decompiler of `docs/translate.md` are research code, not package commands.
- `examples/notes/world.sql` is only the SQL shape of the sample world; no command starts a database.

See `docs/status.md` for what has been measured, and for what is not implemented yet.
