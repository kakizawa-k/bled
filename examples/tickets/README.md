# tickets: a second sample world

Fourteen operations of a small support-ticket service, written from scratch (not derived from any product). It exists to show that the tools
of this package are not fitted to the first sample (`examples/notes`): the shapes here differ, and the same tools take them without a change
to the package.

The world: two tenants; three roles (`requester`, `agent`, `admin`); tickets with a state (`open` -> `in_progress` -> `closed`); messages on a ticket;
the shared audit log. See `world.sql` (a SQL shape only; nothing here starts a database).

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
| `GET /tickets/{id}`, `GET /tickets/{id}/replies` | `op_0000000c0d`, `c0e` | the desk views (agent, admin) of 04 and 10: the role is a gate, not a condition inside the SQL (see below) |

Where `notes` has one write per operation (and a loop in one), here three operations write two tables, and four (06, 07, 08, 11) read the state first and
branch on it with `==` and `!=`. Files: `op_*.contract.json`, `.flow.json`, `.exprno.json` (expression numbers) per operation;
`figures/` (the four whole figures and the world contract `world.json`); `lib.names.json`; `dev.db.json` (fake database returns for `dev up`; **not run here**); `gen.py` (the readable
source of all of them: `python gen.py` rewrites them); `run_checks.py`, `run_ref.py`, `run_faults.py` (below); `finding_body_range/` (see "What the tools could not take").

## Run it

Run from the directory that holds `bled/`, with a new empty scratch directory `W`. None of these opens a port or starts a database.

```
python examples/tickets/run_checks.py W
  PASS ... (contract, flow, emit, conform for each of the 12 operations; figures; lib build; chain build; seal sign and verify; scan)
  TOTAL pass 63 fail 0
PYTHONPATH=. python examples/tickets/run_ref.py W
  TOTAL cases 56, differ 0
PYTHONPATH=. python examples/tickets/run_faults.py W
  TOTAL faults 38: rejected by the stage aimed at 33, rejected by some stage 35, by no stage 3 (HOLE), not built 0
```

- `run_checks.py` is the same chain as `examples/notes/README.md` sections 1 to 4, for all twelve operations: contract check, flow check, emit, conform,
  whole-figure check, library build, `chain build` (12 admitted, 0 rejected), seal and verify.
- `run_ref.py` runs the mouths in the reference runtime with fake database returns: 50 cases, every operation with one or more successes (including the
  no-op successes) and two or more refusals (403, 404, 409, 422, 405, 500). It also checks **which expressions were called**: a refused request never
  reaches a write, a no-op success writes nothing, a success writes its audit row.
- `run_faults.py` plants 38 faults one at a time (reversed conditions, a removed state check, a removed role check, an undeclared expression, swapped write order,
  a changed range or status, a wrong figure, a flipped bit in a mouth) and prints which stages reject each. A fault no stage rejects is printed `HOLE`.

## What the tools could not take

1. **A length or range on a body field.** The contract may declare `min_len` / `max_len` on a body field, and the emitter and `conform` handle it inside the `body` step.
   The inheritance check of `chain build` asks for the same range as explicit `<` / `>` steps in the flow (rule N04). The emitter takes only `==`, `!=` and `not` in a
   condition and stops with `cannot emit: the emitter supports only if with ==, != or not`. So no flow can satisfy both: a body field with a range cannot be admitted today.
   This sample therefore puts its length and range checks on query fields (operations 03 and 05), which pass. The original shapes are kept in `finding_body_range/`
   (operations 03, 05 and 09 with ranges on body fields): `chain build` rejects them with N04.
2. Faults that no stage rejects (see `run_faults.py`): the role names in the SQL of the authorization expression are not compared with the roles the gate declares;
   removing the `after` list of a write expression passes; setting `idempotency` to `none` on an operation that can repeat passes.

These are limits of the package, not of the sample. Nothing in the package was changed for this sample.

## Database side (`db/product.sql`)

`db/product.sql` holds the hooks, the privileges and row policies of the mouth role. The expressions of the operations, their rules and the role gate are
generated from the contracts (`python -m bled.guard gen-checks`). The role gate is keyed `'<contract id>/<gate key>'`, so every operation may name its role gate
`g2`, whatever roles it allows. `python -m bled demo --example tickets --pg-bin <PostgreSQL bin dir> --work <new dir>` installs the guard (`check all 0, sealed`),
checks SCRAM logins (3 of 3) and sends 60 requests over HTTP to the reference runtime and the real database (other tenants' rows reached: 0). The attack set is
written for the notes example and is skipped here. `run_guard.py` asks that database, with the guard's own drift check, about contract faults (6 of 6 found; see
its header for how to run it).

Findings from this step: (a) a `has_role(array[...])` inside the SQL of a read must equal the operation's own role gates, so row visibility that depends on the role cannot sit in
one operation: it is split into 04/10 (own tickets) and 13/14 (desk). (b) the check of the installed database compares the roles in every expression's SQL with the union of the
roles of all gates, so a world with two different role lists fails unless the authorization expression asks `bled.gate_ok('<key>')` (this sample does).

## Not run

The demo's HTTP scenario for tickets (not in `bled/demo.py` yet), `dev up`, `runtime build|start|stop` and `bled run` as a server were not run (they open ports). `run_ref.py` is the reference runtime only. The machine-code runtime has not been
run on these twelve operations.
