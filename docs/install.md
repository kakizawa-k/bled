# Install and upgrade

[日本語](install.ja.md) · [Quickstart](quickstart.md) · [CLI reference](reference_cli.md)

## Run from a checkout

Use Python 3.12 or newer. No build step, compiler, database, package manager or API key is
needed for the reference runtime. From the directory containing `pyproject.toml`, try

```sh
python --version
python -m bled demo --no-db --clean
python -m bled new ../shop --run
```

If your shell names the interpreter `python3` or `py -3.12`, use that throughout.
`python -m bled doctor` reports the interpreter, platform and optional tools.
Warnings about the optional native runtime or PostgreSQL do not block local `run`.

## Run from another directory

You can point `PYTHONPATH` at the checkout for this terminal. Choose one of these
commands at the repository root, then change to your working directory.

| Shell | Command |
|---|---|
| bash or zsh | `export PYTHONPATH="$PWD"` |
| PowerShell | `$env:PYTHONPATH = (Get-Location).Path` |
| cmd.exe | `set "PYTHONPATH=%CD%"` |

Alternatively, install from the checkout into a virtual environment. From the repository root run

```sh
python -m venv .venv
```

Activate with `. .venv/bin/activate` in bash or zsh, `.\.venv\Scripts\Activate.ps1` in
PowerShell, or `.venv\Scripts\activate.bat` in cmd.exe. Then run

```sh
python -m pip install .
bled doctor
bled demo --example tickets --no-db --clean
```

The build backend requires `setuptools>=77`. pip may download build tools. Use the
checkout directly when offline. The wheel includes the two demo data sets and the
measurement templates. `python -m bled` and `bled` use the same CLI when installed.
Install optional dependencies from this checkout with `python -m pip install ".[sign]"`
for faster signing or `python -m pip install ".[ingest]"` for optional input parsers.
The native HTTP runtime needs 64-bit Python on Windows x64 or Linux x86-64.
The optional database demo uses the PostgreSQL 16 command-line tools.

## Upgrade existing projects

Keep your source contracts, flows, world contract, diagrams and test inputs. Review
their differences before changing them. From this checkout, build into a new directory
and approve again with your own trusted key as shown in the [tutorial](tutorial.md).
The shared library and generated binaries have changed. An older store does not
acquire a new approval automatically.

The shared `c.ctx` declaration in `bled/contract/common.json` now supplies the context
columns to the runtime. For a custom simulated `ctx` row, use a gate marker, user ID,
tenant ID and the JSON-encoded roles array, in that order.

```json
{"ctx":{"status":0,"cols":["","u1","t1","[\"reader\"]"]}}
```

Older fixtures with extra application fields need conversion. Update custom database
statements to match the declared columns. A role check denies access when the decoded
role value is not an array. Review the [guard roles](guard.md) separately before
installing in a fresh test cluster.

## Troubleshooting

| Symptom | What to check |
|---|---|
| `No module named bled` | Run from the directory containing `pyproject.toml` or use one of the two methods above. |
| Old command or unexpected version | Run `python -c "import bled; print(bled.__file__)"` locally to identify the loaded copy. Avoid posting absolute paths. |
| Text displays incorrectly | Use a UTF-8 terminal. `python -X utf8 -B -m bled ...` also enables UTF-8 for Python file I/O and suppresses bytecode files. |
| Japanese messages | Set `BLED_LANG=ja` in your environment. Some diagnostics and demo output are in English. |
| Port occupied | `run` needs no ports. For `dev up`, choose two different free ports within `BLED_PORTS`. Stop the same run with `dev down --out DIR`. |
| `initdb` unavailable | Use `demo --no-db` or point `--pg-bin` to the directory containing all three PostgreSQL tools. |
