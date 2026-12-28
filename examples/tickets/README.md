# Tickets

[日本語](README.ja.md)

A support desk has two tenants and three roles (`requester`, `agent`, `admin`).
A ticket can move from `open` through `in_progress` to `closed`. The owner and the desk have
separate routes and gates. Several operations write two tables and one audit row.

| operation | file stem | what it shows that `notes` does not |
|---|---|---|
| `GET /my/tickets` | `op_0000000c01` | a list scoped to the caller (a requester's own tickets) |
| `GET /tickets` | `op_0000000c02` | role gate with two roles (`agent`, `admin`): the same data as 01 for a wider audience is a different operation |
| `POST /tickets?priority=&title=` | `op_0000000c03` | range checks on a number (1 to 3) and on a length; **two tables written** (ticket + first message) and one audit row |
| `GET /my/tickets/{id}` | `op_0000000c04` | a read that answers 404 when no row is visible (the requester's own tickets only) |
| `POST /tickets/{id}/assign?assignee=` | `op_0000000c05` | role gate, 404 when no row changed |
| `POST /tickets/{id}/start` | `op_0000000c06` | **state transition** `open -> in_progress`; 409 from any other state; **success that writes nothing** when it is already `in_progress` |
| `POST /tickets/{id}/close` | `op_0000000c07` | `in_progress -> closed`; no-op success when already closed |
| `POST /tickets/{id}/reopen` | `op_0000000c08` | the **backward** step, administrators only (a stricter gate than 06 and 07); no-op success when already open |
| `POST /tickets/{id}/replies` | `op_0000000c09` | two tables again (message + the ticket's update time); 409 on a closed ticket |
| `GET /my/tickets/{id}/replies` | `op_0000000c0a` | a list read |
| `DELETE /tickets/{id}` | `op_0000000c0b` | administrators only; only a closed ticket (409 otherwise); two deletes in a fixed order and one audit row |
| `GET /stats/tickets` | `op_0000000c0c` | counts by state (a grouped read), role gate |
| `GET /tickets/{id}`, `GET /tickets/{id}/replies` | `op_0000000c0d`, `c0e` | the desk views (agent, admin) of 04 and 10: the role is a gate, not a condition inside the SQL |

## Run the example

From the root of a checkout, with Python 3.12 or later, run

```sh
python -m bled demo --example tickets --no-db --clean
```

Look for 14 admitted operations, a verified store, a refusal after a one-byte change and
56 matching requests. The trial uses simulated expression results and opens no port.
`--clean` removes only the work directory created by the demo. To inspect it, replace
`--clean` with `--work ../tickets-demo` and choose a path that does not exist.

To try a single request, save this as `../tickets-request.json` in UTF-8.

```json
{"method":"GET","path":"/my/tickets"}
```

```sh
python -m bled run examples/tickets --input ../tickets-request.json --calls
python -m bled figures check examples/tickets
python -m bled build examples/tickets --out ../tickets-store
```

The response includes `printer is jammed` from `dev.db.json`. The fixture simulates a signed-in
user and database replies. Writes have no persistent effect. The build destination must
be new. Review the contracts, flows, `figures/world.json` and four whole figures before
[approving the store](../../docs/tutorial.md).

## Optional local HTTP

On Windows x64 or Linux x86-64, run the following two commands separately. Between them,
send `GET /my/tickets` to `http://127.0.0.1:8720` with the header `X-Bled-Ticket: demo`.
The local fixture server listens on 8723. Keep the run directory until shutdown.

```sh
python -m bled dev up examples/tickets --out ../tickets-dev
python -m bled dev down --out ../tickets-dev
```

See [ports](../../docs/reference_cli.md#ports) to select a different pair.

## Optional PostgreSQL

Run `python -m bled demo --example tickets --pg-bin <bin-directory> --clean` with the path to
`initdb`, `pg_ctl` and `psql`. It creates its own temporary cluster, installs the
[database guard](../../docs/guard.md) and runs HTTP requests through the reference runtime.
`world.sql` describes the schema. `db/product.sql` supplies hooks, grants and row policies
for the demo. Use disposable local data only.

## Reproduce individual checks

Use a new scratch directory. The second and third commands read files from the first.

```sh
python examples/tickets/run_checks.py ../tickets-check
python examples/tickets/run_ref.py ../tickets-check
python examples/tickets/run_faults.py ../tickets-check
```

- `run_checks.py` runs each contract and flow check, emits and compares every binary, checks the figures, admits the set, signs with a disposable key and verifies it.
- `run_ref.py` checks status, response and required or forbidden expression calls for 56 requests.
- `run_faults.py` first checks an unchanged project. It then plants each fault in a fresh copy. `OTHER` means a different stage caught it. `HOLE` means none did. The command returns a nonzero status if a case could not be constructed or the intended stage missed it.

The current probe reports **36 of 38 at the intended stage**, so `run_faults.py` exits 1.
The other two changes remove `delete_ticket.after` or change the start operation's
idempotency to `none`. They are valid contract shapes. All 38 changes are refused at
some stage **against the original binaries**. For these two, exact re-emission detects
the old binary. A reviewer must still decide whether a newly approved contract expresses
the right write order and repeat policy.

`gen.py` is the readable source of the operation contracts, flows, expression numbers and
four figures. Running it **rewrites** those files beside the script. Use a disposable copy.
`figures/world.json`, `dev.db.json` and the SQL files are maintained separately. The
`finding_body_range` folder is an older investigation. For current limits on body fields,
see [the flow reference](../../docs/reference_flow.md).
