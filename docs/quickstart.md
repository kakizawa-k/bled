# First run

[日本語](quickstart.ja.md) · [Install](install.md) · [Tutorial](tutorial.md) · [CLI reference](reference_cli.md)

Use Git and Python 3.12 or later. All commands below run from the checkout. Substitute
`python3` or `py -3.12` for `python` if that selects the right interpreter. The first two
sections use the standard library, run offline after cloning and open no ports.

## 1. Make a project and send a request

```sh
git clone https://github.com/kakizawa-k/bled.git
cd bled
python -m bled new ../shop --run
```

Choose a new or empty folder. This keeps your work next to the checkout. The last two lines should read

```text
status: 200
{"items":[{"id":"1","title":"first"},{"id":"2","title":"second"}]}
```

Read `../shop/request.json` for the `GET /items` request. In `../shop/dev.db.json` change
`second` to `pear`. Run it again.

```sh
python -m bled run ../shop
```

The response now includes `pear`. Change the path in the request to `/missing` to see a 404.
Restore `/items` for the tutorial. A response, even a 404, means the operation ran. A failed
check or unreadable file returns a nonzero command exit code.

Each run reads the contracts and steps, checks them against the whole-system contract and four
diagrams, re-emits each binary and compares paths. It signs a temporary store and verifies
the bytes used for execution. The trial key stays in memory. Use the [tutorial](tutorial.md)
to add an operation and approve a reusable store with a key you control.

## 2. Try both bundled examples

```sh
python -m bled demo --no-db --clean
python -m bled demo --example tickets --no-db --clean
```

| Example | Operations | Requests with simulated results |
|---|---:|---:|
| [Notes](../examples/notes/README.md) | 6 | 18 |
| [Tickets](../examples/tickets/README.md) | 14 | 56 |

Look for `tampered bundle refused: yes`, `differing: 0` and `result: OK`. Code 33 is
expected for the copy changed by one byte. The original store is used for requests.
To inspect the files, omit `--clean`. An explicit `--work DIR` must name a new directory.
Keep generated stores and logs outside version control.

## 3. Optional local HTTP

On Windows x64 or Linux x86-64, use two free loopback ports. The native runtime reads the
same checked operation binaries and a local server supplies the simulated database results.

```sh
python -m bled doctor
python -m bled dev up ../shop --out ../shop-run
curl -H "X-Bled-Ticket: demo" http://127.0.0.1:8720/items
python -m bled dev down --out ../shop-run
```

On Windows use `curl.exe`. The ticket is a dummy value. To change the fixtures, edit
`../shop/dev.db.json` and restart. The default ports are 8720 and 8723. See the
[port settings](reference_cli.md#ports) to move them. Use `run` on other platforms.

## 4. Optional PostgreSQL demo

```sh
python -m bled demo --clean
python -m bled demo --example tickets --clean
```

Use PostgreSQL 16 with `initdb`, `pg_ctl` and `psql` on PATH. Run as a regular user.
The demo creates a temporary cluster bound to 127.0.0.1, uses temporary credentials
and stops it on exit. Without the tools it announces a fallback to simulated results.
Use `--pg-bin DIR` to require a specific installation. Only run trusted sample SQL.
The additional database guard checks apply to Notes. [Guard guide](guard.md)

## 5. Check the installation

```sh
python -m bled selftest
python -m bled.measure selftest
```

The native self-test briefly needs ports 8720, 8721 and 8723. A `NOTRUN` line identifies
a check that did not run. The measurement self-test deliberately plants faults in a toy
checker. Its `FINDING` lines report those cases. Check the `FAIL` total separately.

See [installation and troubleshooting](install.md) for module lookup, language settings
and upgrading earlier projects. [Contributing](../CONTRIBUTING.md) explains the local test suite.
