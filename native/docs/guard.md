# Review database checks and routes from contracts

[日本語](guard.ja.md) · [Run the compiler](../README.md) · [Inspect operations](review.md)

See [Approval and database tests](security.md) to try proposals and check the isolated SQLite suite.

## Read the rules first

Use a fresh name for each output. These commands work from the distribution directory. You can also use `examples\notes.bled` in place of `examples\notes`. No live data, keys or database connection are needed.

```powershell
.\bin\bledc.exe guard plan examples\notes --out plan.json
.\bin\bledc.exe guard verify examples\notes plan.json
.\bin\bledc.exe guard mutants examples\notes
.\bin\bledc.exe guard catalog examples\notes --out rules.json
.\bin\bledc.exe guard drift examples\notes rules.json
```

`plan` runs the normal source and flow checks, then maps the expressions to their database numbers. The number is the operation's one-based position in name order times 1,000 plus the BLEX statement number minus `expr_base`. The common expressions `c.ctx` and `c.audit_perm` keep numbers 1 and 3. The `numbers` table records the original operation, expression key and BLEX statement number.

| Field | Meaning |
|---|---|
| `rows` | Seventeen fields per expression, including prior calls, required rows and values, argument sources, audit duties and causes, retained arguments and columns, limits, idempotency and roles |
| `expressions` | Read, write or audit, source key and SHA-256 of the wrapped statement |
| `gates` | Roles for each operation and gate pair |
| `gate_sha256` and `script_sha256` | SHA-256 of the gate function and full SQL script. The script digest is null when there are no expressions |

`verify` compares a freshly generated plan to parsed JSON and reports the first differing path. `mutants` changes one field, statement or number at a time and checks the comparison. It also counts the changes missed by a reduced check of eight columns. That reduced check misses 184 of 296 changes in notes and 503 of 807 changes in tickets.

`catalog` writes a reference file in `bled-guard-catalog/1` format. `fields` lists the 17 columns excluding `query_no`. The file contains `rows` for the rules, `expressions` with `no, kind, sql`, and `gate_body` with the role function body. `drift` compares a supplied file of this shape, ignoring row and column order. The number can be `no` or `query_no`. If both are present they must agree. A duplicate or contradictory number is an error. Whitespace matters in the SQL and gate body. Missing columns differ from null values. Exit codes are 0 for a match, 1 for drift, and 2 for an input or format error. The report gives the total and up to 32 examples by table, number and field.

**Plans contain contract constants. Catalogs include the SQL bodies.** Keep these files with the same care as the project. A match with a generated reference file cannot establish the state or origin of a database. Common statement installation, live privileges, state and credentials are outside this check.

## Review SQL as text

```powershell
.\bin\bledc.exe guard gen-checks examples\tickets --out review.sql
.\bin\bledc.exe guard verify-sql examples\tickets review.sql
```

These commands write text and compare it byte for byte with newly generated text. **Do not apply the generated SQL directly to a database.** To compare with the original generator, the script includes statements that remove existing rules and expressions numbered 1,000 and above and change functions and privileges. Lexical checks cannot guarantee SQL semantics or execution results. With no role gates this edition uses `SELECT false` to deny by default, replacing the original empty `CASE`. Empty statement tables, unsupported numbers and undeclared gate references are rejected during script generation. There is no `guard install`, database connection, signing or approval.

## Compare routes and the BLEX allow-list

```powershell
.\bin\bledc.exe compile examples\notes --out candidate
.\bin\bledc.exe manifest export examples\notes --candidate candidate --out routes.json
.\bin\bledc.exe manifest verify examples\notes routes.json --candidate candidate
```

In `bled-runtime-review/1`, `layout` describes filenames, operations and header names. `runtime_routes` uses the original runtime's order, placing prefixes last and preferring longer byte paths in each group. `bundle_routes` shows bundle order. A row holds method number, path, operation name and flags. Bit 2 denotes prefix matching and bit 4 denotes a parameterized path. Each operation gets seven route probes, varying the substituted text for parameterized paths. `allow` lists each BLEX statement below 61,439 as operation number, statement number and argument count. The tool also checks all corresponding rows in the bundle.

Use `--ticket NAME` and `--idem NAME` to override `x-bled-ticket` and `x-bled-idem`. Names must differ and use 1–24 bytes of lowercase ASCII letters, digits or hyphens. Supply the same settings when verifying. With `--candidate DIR` the tool also performs a full `compare` of the emitted directory. Without it only the source projection and review file are checked. Verification never follows paths stored in the comparison file. These are unsigned review records. They cannot approve a release or start a server. Each new output is limited to 8 MiB.

## Check the ticket contracts against a saved catalog

Run `bled-dev run dev drift --out drift.json` from the kit root. Bled regenerates the rules for the 14 public ticket operations and checks their known script digest. From zero initial differences it changes one item in each of six cases. Each case must report the expected table and field or refuse generation for the specified reason. The unchanged original must still match at the end. `--compare drift.json` repeats the computation and compares all output bytes.

Optionally supply a local `guard catalog` export with `--catalog tickets.json` (at most 8 MiB). Keep it with your project as it contains contract values. Reports identify difference locations only. This test has no database connection and cannot establish the origin of an export or which privileges are in effect.
Use `bled-dev run dev drift --notes` for the six public Notes operations. It changes one dependency, call or row bound, audit, role, argument source or idempotency setting at a time. It requires at least 90 changes, zero missed changes across the full projection, and at least one miss by the older eight-field comparison. A supplied `--catalog` must match the six unmodified operations before testing.
## Comparing recorded proposals with PostgreSQL

These commands use a fixed synthetic exercise. Supply the archive of 96 recorded responses and a separate log from the dedicated fixture running on an isolated PostgreSQL 16.16 instance on Linux. Bled can generate the fixture, prepare its inputs and check the saved evidence on its own. Repeating the live database test requires PostgreSQL and libpq.

```text
bledc guard pg-trial --out PrivateTrial
bledc guard pg-replay-inputs Evidence.zip --out Inputs
bledc guard pg-replay-check Evidence.zip PGM1.log --out Verified.json
```

Use `--compare` with an existing destination for a byte comparison. The expected archive SHA-256 is `70c626119bb5a02cea06cddf25ef9bfc1c46831bf18dcfb439cd5ec514b7cddf`. The input tree contains 96 proposals, 72 operator approvals and one manifest. Previous results stay outside this tree. The checker compares the four tables before and after each operation, exit statuses and decisions previously recorded on SQLite on both platforms. It checks that 21 distinct one-field changes are detected.

The fixture supports a disposable cluster with fixed roles only. Its interface accepts no production connection strings. The test environment handles initial schema setup, role separation, the local socket and cleanup. The operator supplies simulated approval records in place of a live identity and consent service. Checking recorded evidence runs no inference or database operations. Rejected actions demonstrate enforcement at the execution layer. Treat model output as untrusted even when all checks pass.
