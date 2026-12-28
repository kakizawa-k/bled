# The database-side guard: deployment notes

`python -m bled guard install | check | attack | selfmod` (and `python -m bled demo` for a five-minute walk). This page covers two things the tool does not do for you: splitting the connecting role from the running role, and putting the machine-code runtime behind a connection pooler.

Five operation tests ran against fresh PostgreSQL 16.15 and 18.6 clusters on 2026-11-28. They covered installation, tenant-scoped reads, creation of a note with its audit record, role checks on deletion, and the remaining sample operations.

## Current demo and execution privileges

Start with `python -m bled demo --no-db --clean` for an offline trial. To include
PostgreSQL, use `python -m bled demo --pg-bin <bin-directory> --clean`. The demo
creates its own cluster. `guard install` also changes cluster roles and privileges.
Use a dedicated disposable cluster without shared or valuable data.

| Role | Responsibility |
|---|---|
| `bled_owner` | Owns the guard tables and request-state functions. |
| `bled_call` | Owns `api.call` and calls the functions that update request state. |
| `bled_exec` | Runs operation expressions and hooks with named helpers and table grants. |

These three internal roles are independent of the optional `--split` connection setup.
An in-place migration of an older installation is untested. Check the SQL, grants and
`c.ctx` column order in a fresh test environment. [Rebuild and approve](install.md)
with the current definitions.

## What the guard does, and what it does not

- **It finds administrator-side changes; it does not prevent them.** A superuser can change anything (replace a built-in function, grant a privilege, edit a setting). The guard compares the state with the baseline taken at install and turns the entrance off when they differ (`bled.net_seal()`, `guard check`, and a cheaper digest read in every request); `guard check` also takes back what the mouth role holds besides the entrance. An administrator who has looked at a change takes the baseline again (`bled.fp_accept()`).
- **One mouth role per guarded database.** Several guarded databases may share a cluster, each with its own mouth roles (`--port-role`, `--entry-role`); `guard install` refuses a mouth role that already connects to another database.
- **The split configuration is not the default.** Without `--split` one role connects and runs, and it holds its own password (see below).
- The mouth role can run the entrance `api.call` and nothing else: no other function, aggregate, window function, operator or catalog table.

## What the mouth role can do

What the mouth roles can do is counted, not listed: `bled.mouth_can()` reads every object of every kind that carries privileges (tables and their columns, views, sequences, every kind of routine including aggregates and window functions, types and domains, languages, schemas, every database and tablespace of the cluster, foreign-data wrappers and servers, large objects, parameters) and every role a mouth role reaches by membership, with the privilege names taken from PostgreSQL's own default ACLs. Allowed: `EXECUTE` on `api.call`, `USAGE` on the schemas `api` and `pg_catalog` (the parser turns the SQL type names such as `integer` into `pg_catalog.int4`, and a qualified name needs `USAGE`; it only lets a name be looked up), `CONNECT` on this database, and (split configuration) the entry role's membership in the running role. So the mouth runs nothing but the entrance: no other function, aggregate or window function (`count(*)` and `row_number()` are refused), no operator, no catalog table. `select count(*) from bled.mouth_can()` is 4 after an install (one role that connects and runs), all of them allowed rows; `guard check` reports any other row, and the seal does not stand while one exists. Checked: 6,051 grants made from the catalogs (every object, every privilege PostgreSQL knows) were each found. The install closes every other row (a privilege PUBLIC held goes to the guard's roles and to `bled_functions`, which every other login role gets); `guard check` and `bled.net_seal()` count the rest (must be 0). The catalog tables and views are part of it: the mouth cannot read `pg_class` or the statistics views. The baseline of the state also covers the built-in catalog (functions with their bodies and attributes, operators, casts, type input / output, aggregates, collations, view bodies and ACLs of `pg_catalog` / `information_schema`, the server version) and the server's settings (`pg_settings` with where each value came from, every line of the configuration files including `postgresql.auto.conf`, applied or not); after a PostgreSQL upgrade, take the baseline again (`bled.fp_accept()`).

Several guarded databases in one cluster: each needs its own mouth roles (`--port-role`, `--entry-role`, for example `bled_port_notes`). The guard of one database sees only the shared catalogs of the others, not inside them, so it cannot tell whether a guard stands in another database; a mouth role that could connect there could read whatever that database leaves to PUBLIC. `guard install` refuses a mouth role that already connects to another database and says so. Checked: the notes and tickets examples in two databases of one cluster, both sealed, `guard check` of each 0 after the other was installed; a third install with the first one's mouth role refused. With `--split` the count is 9 rows, all allowed (the entry role inherits the running role's 4 and adds its membership). The passwords of the guard's roles are taken as a baseline at install and compared by `guard check` (`password_changed`); the seal itself cannot read them (only a superuser can). A change an administrator makes in `pg_catalog` (a built-in function replaced, a grant on it) turns the entrance off at the next seal or check; until the next `guard check` takes the grant back, the mouth may call such a function directly: the guard finds administrator-side changes, it does not prevent them.

## The connection state

The entrance puts the connection back into a fixed state on every request (`RESET ALL`, `CLOSE ALL`, `UNLISTEN *`, the advisory locks released), so a setting, a cursor or a `LISTEN` the mouth left on its connection reaches neither the expression nor the guard. Prepared statements are not reset: the entrance runs only its own statements, matched by name, origin and full text. A mouth that sets `default_transaction_read_only` only gets its own requests refused. The cost is about 13 µs per call of the entrance (2 to 3% over the earlier measurement).

## What `check` compares

`guard install` loads the rule table (`bled.x_expr`) and the role gate (`bled.gate_ok`) **generated from the contracts**. `guard check` regenerates them from the contracts in the product directory and compares them with what the database holds: for each expression and each field (kind, order `req` / `rr`, calls `mx`, row limit `max_rows`, binds, audit kinds, idempotency `idem`, roles) it prints `expression N (name) field F: database X, contract Y`. It also reads the SQL of the product's expressions and refuses a role list there that is not the contracts' role list. The SQL text of the expressions itself is the product's (it has the entrance's one-row shape), so a difference in what an expression *does* is outside what `check` can see. `python -m bled.guard drift-test` is the machine-enumerated test of this: it changes one field of one expression at a time (93 changes on the notes sample) and counts the ones nobody notices (24 before the latest repair, 0 after; re-run). The text of the expressions that enter the database is also made from the contract now; 62 databases with a changed expression text were all found by the check.

## Split roles (`--split`)

Without `--split` one role (`bled_port`) both connects and runs; its password and its own settings are in its own hands (PostgreSQL lets a role change its own password and settings), so a changed password stays usable by a direct login.

With `--split`, `install` creates:

| role | LOGIN | privileges | use |
|---|---|---|---|
| `bled_in` (entry) | yes | none; member of `bled_port` | what the pooler connects as |
| `bled_port` (mouth) | no | `EXECUTE` on the entrance only | reached by `SET ROLE bled_port` |

`bled.cfg` `mouth_in` = `bled_in`, `mouth_run` = `bled_port`; the entrance refuses a request while either role carries a setting other than the allowed one (`mouth_settings_ok`).

The entry role must not be reachable by a password, or a changed password is a standing way in. Close that route in `pg_hba.conf` and let the pooler present a client certificate instead. A template (put these lines **before** any broader line):

```
# the entry role: certificate only, from the pooler's address
hostssl all bled_in 127.0.0.1/32 cert
host    all bled_in 0.0.0.0/0    reject
host    all bled_in ::/0         reject
# every other role as before (scram-sha-256)
```

The pooler must, when it opens a server connection as `bled_in`, run `SET ROLE bled_port` and reset the session's own settings (`RESET ALL`, `DEALLOCATE ALL`, `SELECT pg_advisory_unlock_all()`) before it hands the connection to the next client. (The reference runtime and `bled demo` connect as `bled_port` directly with SCRAM-SHA-256 and are not the pooler case.)

Checked on a throw-away cluster (PostgreSQL 16, 127.0.0.1): `python -m bled.guard selfmod --split` runs 40 statements by which the mouth changes itself (password, role settings, database-level settings, attributes); what remains for the next request: **0 of 40**. The same statements without `--split`: **1 of 20** remains (the password; a direct login with it runs the entrance). In this check the closed password route was a `reject` line for the entry role in `pg_hba.conf`; the certificate part is yours to set up.

Names: `--owner-role`, `--exec-role`, `--port-role`, `--entry-role`, `--guard-schema`, `--api-schema` replace the defaults everywhere (pass the same flags to `install`, `check`, `attack`).

## The machine-code runtime behind a pooler

The machine-code runtime sends only a startup message (user, database) and then queries; it does not do password authentication. Put it behind a pooler that does: the runtime connects to the pooler's port as the entry role (or the mouth role without `--split`), the pooler authenticates to PostgreSQL (certificate or SCRAM) and applies the reset above. The database name and the pooler's port are fixed when the runtime is built (`runtime build`). Keep the runtime and the pooler on 127.0.0.1 or a private network; the guard assumes the mouth role is reachable only through them. This arrangement is not exercised by `bled demo`; the reference runtime used by the demo talks SCRAM-SHA-256 to PostgreSQL itself.

## An independent attempt to break the guard

A reader that had not built the guard tried to break it. One break, reproduced twice: a mouth's role put in a statement that moves forward the time of the constraint check, and a write without the declared audit was committed. Closed (re-run): the request row holds a mark "an expression is running" and the check at commit refuses when it ran in that time. After it: 197 attack kinds, 0 got through; with the net removed 52; 15 faulty versions, 15 found; one field of the contract at a time (93 ways): unnoticed 24 → 0; 62 databases with a changed expression text, all found; 10 tests. Findings seen once in that attempt (a large object that remains for the next connection, a write-ahead-log function, a session lock that remains, a notification function, row-count statistics that include other tenants) are closed: the mouth role can run none of those functions or views. All of it, with the chain's side: `docs/guarantee.md`.

## Open items

- The seal cannot read the passwords of the guard's roles (only a superuser can); `guard check` compares them with the install-time baseline (`password_changed`).
- A change made by an administrator is found at the next seal, check or request; until then the mouth may use what it was given (for example a grant on a built-in function). `guard check` takes such grants back.
- Every catalog column of privileges (type `aclitem[]` in `pg_catalog`) must be one the guard reads; `guard check` reports any other (`acl_catalogs_unknown`), so a PostgreSQL version that adds a kind of privilege is noticed.
- Still written by hand in the guard's code: the list of kinds in the state fingerprint and the names of the guard's roles in the installer. (`check` compares every column of the rule table, read from the catalog.)
- Not aimed at yet: races between two or more connections; something put in before a two-phase commit.
