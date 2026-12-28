# Notes

[日本語](README.ja.md)

This small service has two tenants. Each has a member and an administrator.

| operation | file stem | what it shows |
|---|---|---|
| `GET /notes` | `op_0000000a01` | login gate, one read expression |
| `POST /notes?title=...` | `op_0000000a02` | input field with range checks, one write, one audit |
| `DELETE /notes/{id}` | `op_0000000a03` | path variable, `role` gate (admin), 404 when no row was deleted, one write, one audit |
| `PATCH /notes/{id}` | `op_0000000a04` | JSON body with two fields, idempotency key (`mode: key`, header), 409 on a reused key, 404 when no row was updated, one audit |
| `POST /outbox/{id}` | `op_0000000a05` | an outside party (mail gateway, via the outbox) and one queued job |
| `POST /notes/purge` | `op_0000000a06` | a loop over the ids in the body (at most 50 writes), and a success branch that writes nothing (`effect: none`) when the list is empty |

## Run the example

From the root of a checkout, with Python 3.12 or later, run

```sh
python -m bled demo --no-db --clean
```

Look for 6 admitted operations, a verified store, a refusal after a one-byte change and
18 matching requests. The trial uses simulated expression results and opens no port.
`--clean` removes only the work directory created by the demo. To inspect it, replace
`--clean` with `--work ../notes-demo` and choose a path that does not exist.

To try a single request, save this as `../notes-request.json` in UTF-8.

```json
{"method":"GET","path":"/notes"}
```

```sh
python -m bled run examples/notes --input ../notes-request.json --calls
python -m bled figures check examples/notes
python -m bled build examples/notes --out ../notes-store
```

The response includes `hello` from `dev.db.json`. The fixture simulates a signed-in
user and database replies. Writes have no persistent effect. The build destination must
be new. Review the contracts, flows, `figures/world.json` and four whole figures before
[approving the store](../../docs/tutorial.md).

## Optional local HTTP

On Windows x64 or Linux x86-64, run the following two commands separately. Between them,
send `GET /notes` to `http://127.0.0.1:8720` with the header `X-Bled-Ticket: demo`.
The local fixture server listens on 8723. Keep the run directory until shutdown.

```sh
python -m bled dev up examples/notes --out ../notes-dev
python -m bled dev down --out ../notes-dev
```

See [ports](../../docs/reference_cli.md#ports) to select a different pair.

## Optional PostgreSQL

Run `python -m bled demo --pg-bin <bin-directory> --clean` with the path to
`initdb`, `pg_ctl` and `psql`. It creates its own temporary cluster, installs the
[database guard](../../docs/guard.md) and runs HTTP requests through the reference runtime.
`world.sql` describes the schema. `db/product.sql` supplies hooks, grants and row policies
for the demo. Use disposable local data only.

## Inspect a single operation

```sh
python -m bled contract check examples/notes/op_0000000a01.contract.json
python -m bled flow check examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json
python -m bled emit examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json --out ../notes-one
python -m bled conform examples/notes/op_0000000a01.contract.json examples/notes/op_0000000a01.flow.json ../notes-one/op_0000000a01.mouth.blex --names ../notes-one/lib.names.json --exprno ../notes-one/op_0000000a01.exprno.json
```

This checks the paths of one operation. Admission of a complete store also requires exact
re-emission and the whole-figure comparison. The lower-level `chain build --timing` and
`seal sign --timing` report the cost of each stage. `chain build --since` can reuse
unchanged units. Signing rechecks the complete set.

## Earlier measurements

Historical observations from one machine, with copies of the six operations under new
IDs, including the whole figures. These numbers describe the run at the time and carry
no performance guarantee. The timing script is outside this repository.

| mouths | chain build (checks + writing the store) | seal sign (read store + re-run every check + bundle + sign) | both | `chain build --since`, one mouth changed |
|---|---|---|---|---|
| 6 | 0.05 s | 0.08 s | 0.13 s | 0.02 s |
| 500 | 3.2 s | 3.0 s | 6.2 s | 0.14 s |
| 1,500 | 9.6 s | 9.2 s | 18.8 s | 0.46 s |
