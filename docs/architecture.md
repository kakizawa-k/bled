# Architecture

Status: research. Verified numbers are those the coordinator re-ran with unseen seeds (2026-11-27). † marks the builder's unconfirmed report.

## Parts

| Part | What it is |
|---|---|
| Mouth | The body of one operation: a small binary written by a model. It holds the decision logic: input checks, order of judgements, branches, status codes, computation, order of writes. It has no sockets, clock, randomness, files or environment. It can read the request, call a declared expression, and respond. |
| Expression | One SQL statement stored on the database side, called by number. A mouth's header lists the numbers it may call. |
| Base | The small set of database functions and policies shared by every operation: ticket verification, the single entry function, the gate, the commit-time check. Per-operation stored procedures are not created. |
| Ticket | Names a tenant, a user and an expiry; carries a keyed-hash signature. Verified inside the database on every call. Current attributes and revocation are looked up by the database, not carried in the ticket. |
| Gate | Checks of the caller's current status (for example, a suspended account) made by the database. |
| Runtime | Executes mouths. The main runtime is written directly as machine code (a script emits the bytes). A WebAssembly build on an off-the-shelf runtime is kept as the comparison point. |

## Threat model

The adversary is the whole layer that holds the mouth's database connection, and may send any SQL the mouth's role may send. In runtime tests the adversary is a mouth of arbitrary bytes.
Trusted: the database server and its administrator; the base; the signing key; the pooler configuration; the verifier and region checks of the executor. These are the trust roots. A rule of the project: a change to a trust root is accepted only if seeded faults in the changed area make the checks fail.
Out of scope: side channels other than those enumerated, denial of service in general, custody and rotation of the signing key, compromise of the database administrator, TLS termination.

## The database is the enforcer

- The mouth's database role holds **no privilege on any table, view or sequence**. It may execute one entry function taking the ticket, an expression number and arguments.
- **Tenant boundary**: row-level policies restrict every table to the ticket's tenant. During migration the new policies are restrictive policies applied to the new roles only, so existing roles and policies are untouched.
- **Authority**: permission conditions live in the expressions' `WHERE` clauses and in the gate, not in the mouth. The base also checks bindings between the arguments of successive expressions (derived from the contract), requires that prerequisite expressions returned rows, and refuses to commit if any call in the request failed.
- **Audit consistency at commit.** A write must be accompanied, in the same transaction, by the audit records its contract requires, and an audit record must be backed by a write that happened. The check runs in both directions at commit time, with its conditions generated from the operation's contract; the unit it compares is the audit kind. The audit table is append-only for the mouth's role. A figure-level rule ("types that do not inherit") forbids writing a success audit for a write that changed 0 rows. Known gap: in earlier experiments there were three cases where a success audit row was written for a request that lacked authority†. The base does not yet verify that an audit expression runs *after* the row it records is written. Conditions of that kind are being added to the contract form ("expressions that must come first").
- Decision logic placement: in two independent builds, moving decision logic into the mouth broke the guard until argument-binding checks were added to the base. Those checks are now a condition of this placement.

## Small compile at request open

The guard needs state that lives across the calls of one request (the verified ticket, the gate result, how far the request has progressed). Where that state lives decides whether a hostile mouth can forge it.

At the start of each request, a small compiler runs inside the database. Input: the ticket and the per-expression rules generated from contracts. It verifies signature, expiry, key row and gate **once**, and assembles the request's route: as whom, which expressions, in what order, how many times, plus progress. That route is one row, held by the database side. No role used by mouths or expression runners has any privilege on it; only definer-privilege functions read and write it. Later expression calls only advance along the route; they neither re-verify the ticket nor use any value a mouth's role could have written. Calls are not folded into one; a request still calls expressions one at a time.

Placement options, measured by the coordinator (database only; one request = one open plus five expression calls; median of 3,000 requests × 5):

| Placement | Per request | Against a write (about 4.9 ms) | Verdict |
|---|---|---|---|
| Session settings variable (previous shape) | 9.7 µs | | a mouth's role can write it; broken |
| Definer-only unlogged table (adopted) | 54.6 µs | +0.9% (about +45 µs) | protected by privileges |
| Settings variable with keyed MAC and sequence number | 83.6 µs | +1.5% | cryptographic; needs extra work on rollback and reuse |
| Temporary table, emptied at each commit | 2,909 µs | not affordable | |
| Variable local to one call (fold the request) | 3.5 µs | | not the chosen design |

These figures come from a small measurement of the database alone: the extra state work of one request (about 45 µs more than the 9.7 µs of the previous shape), as a share of a write operation of about 4.9 ms. They are not the speed of a whole request; for that, see the S5 result below.

Result (coordinator re-run, seed 73519): on the previous shape the seven baseline attacks all succeeded; on the new base 0 succeed and the 4 controls behave as expected. 53 attack kinds: 13 got through before, 0 now. A full enumeration of places where state is stored found 0 that a mouth's role can write. Three further holes in the base were found and closed in this round.

Also re-run by the coordinator (seed 73519, 2026-11-27): **same results as the original** (S4): 0 mismatches against the original implementation, and 19 kinds of bad mouths over 216 executions with 0 violations. **Speed of whole requests** (S5, after / before): reads 0.961 (total over 9 operations), writes 0.991 (total over 2 operations), worst single item 1.017 (line: at most 1.03). **Seeded faults** (S6): all 18 faulty versions were found.

**Failing line (reported, not re-run)†**: S8. After 100,000 requests the state table was 11.7 times its size at 10,000 under default vacuuming; with a vacuum every 5 s it is 0.375 times.

**A reader that did not build the base** (a separate read-only agent) read the new base's SQL as an attacker and found one path that has to be run: the commit-time check lets a request through when no matching route row exists, and the cleanup of stale rows at request open could be made to remove another connection's row, which would allow a commit without audit. The verified log does not report it as closed, so it is not described as closed. The reader also noted that statements a mouth's role could issue against its own role were missing from the attack table, that a missing network policy would go unnoticed, and that an attacker could speed up the growth of the state table.

### A mouth's role rewriting its own settings (measurement, 2026-11-27 afternoon)

A role can change its own settings (search path, password, attributes), which could affect the next request on a pooled connection. This was measured with the arrangement: the role that enters and the role that acts are separate, the pooler pins the settings, login is by certificate, and an entry check runs when a request opens. Of 98 statements by the acting role against its own role, PostgreSQL refused 56, the entry refused 32, and 10 passed but did not reach the next request; **0 remain for the next request**, and 0 reached another tenant's rows. Without the separation (password login, nothing pinned) the same statements left 6; with the entry check taken out of the arrangement, 4 (so the check finds them). Cost of the entry check: opening a request went from 711 to 751 µs (+40 µs, +5.6%); the check alone is 37 µs (before the check was rewritten the cost was +417 µs, +60%). Seven attacks that write the guard's own state were refused and 4 controls stayed intact; the places the role can write guard state number 0. Of 61 attack kinds, 0 got through and 2 (the role's self-rewrite) need the handling above, outside the base. The 61 were run before the last fix; the re-run had not returned. This uses PostgreSQL 16 and its procedural language; no extension written in C. The public form of this part, `bled guard`, is in preparation and not covered here.

## Instruction format and runtime

Mouths are encoded in an own verified instruction format: a fixed header, the table of callable expressions, an instruction stream and initial data; a stack machine with a bounded stack, fixed locals, one contiguous byte region zero-filled before each run. A verifier rejects malformed files before execution. The executor enforces fuel (one unit per instruction), bounds on every region access, and membership of dynamically chosen expression numbers in the declared table. Fuel and zero-filling bound loops and state left between requests.
The runtime accepts HTTP/1.1 with keep-alive, speaks the PostgreSQL wire protocol to a pooler, keeps database connections open, runs several worker processes under a restarting parent, and can stream responses.

Core runtime results (coordinator, 2026-11-27, end-to-end run of 14 lines): 11 passed, 3 failed. The 3 failures came from a worker process left behind after its parent stopped, which held a network port; this is also a design fault (workers should end when the parent is gone). Re-run one by one after removing the leftover: loading-binary check 8 of 8; machine-code seeded faults: control 23 of 23, of 14 faults 12 caught, 1 equivalent, **1 not caught** (a per-worker replay table makes the check depend on which worker a connection reaches). The third failing line's re-run result is not recorded. Passed: machine-code unit checks 23/23; public test values 13/13; live runtime plus database attacks 66/66; 103 updates under 67,225 requests with 0 failures and 0 requests answered through an old name; time ratio after/before 1.002 for reads and 1.002 for writes; seeded faults in the database side (6) and shared part (7).

Linux: the runtime also runs on Linux x86-64 (tested under WSL): **157 passes, 0 failures** (coordinator re-run, 2026-11-26). Builder's report†: confinement (no-new-privileges flag, resource limits, Landlock, a system-call filter, no administrator rights) stopped all 10 kinds of misbehaving runtime while all 10 ran unconfined; 82.6% of the machine code was reused unchanged from the Windows build. Outbound calls and background jobs: coordinator re-run (seed 9137) 9 passes, 0 failures. Gate experiments: re-run with seeds 9137 and 60611 and with a version in which the gate fields were removed: 35 passes, 0 failures.

Not true of the runtime yet: no TLS (outward TLS is planned as a request to the network layer, not as part of the runtime); whether the same confinement applies on the intended hosting platform is unconfirmed; the Windows operating-system sandbox could not be used because a confined worker could not reach the database on loopback.
Known: the interpreted format is slow for computation. The project's condition is that computation-only mouths be translated to machine code; this has not been measured.

## Residual findings and what is not implemented yet

The database-side guard as a package (install, check, attack, the separated-roles arrangement) is described in `docs/guard.md`.

Findings that did not reach another tenant's row contents but are reasons not to call the design secure: a role can rewrite its own settings (the arrangement above leaves 0 of 98 such statements in effect for the next request, but 2 of 61 attack kinds depend on it); statistics views expose row counts; a uniqueness constraint not scoped by tenant can reveal that an identifier exists elsewhere; long transactions can deny service. In a probe of one managed PostgreSQL instance, the service's administrator role was not constrained by forced row-level policies, so whoever holds that role is outside what this design constrains.
