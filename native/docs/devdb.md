# Check synthetic database responses

[日本語](devdb.ja.md) · [Run the compiler](../README.md) · [Rules and routes](guard.md)

Use the public examples or synthetic data from the distribution directory.

```powershell
.\bin\bledc.exe devdb check examples\notes --db examples\notes\dev.db.json
.\bin\bledc.exe devdb replay examples\tickets --cases tests\tickets.cases.json --out test.json
.\bin\bledc.exe devdb replay examples\tickets --cases tests\tickets.cases.json --compare test.json
```

`check` resolves names and statement numbers per operation. Different operations may reuse a number. A name and a number addressing the same response in one operation are rejected. For each supplied response and the default `ctx`, the check converts a request with the declared number of empty arguments to the test format and reads back the response. For example, a fixture can contain the following JSON.

```json
{"ctx":{"cols":["","u1","t1","[\"admin\"]"]},"audit_perm":{"status":1}}
```

`replay` uses the same cases as `replay PROJECT --cases`. It first runs BLEX with direct fixtures and checks the case expectations. It then builds an in-memory request and answer for each recorded call and runs BLEX again with the decoded rows. It compares the response, stop code, instruction count, call order and arguments. The fake protocol represents an empty list as one empty string, keeps the first 16 columns and reduces all nonzero statuses to one error. A behavioral change returns status 1 and a `difference` path. A malformed input, failed expectation or mismatch with `--compare` returns status 2.

This tests the original fake DB's answer format. Authentication, SQL evaluation, connections, listeners and real transaction guarantees are out of scope. The four parameters form a test envelope. Each record includes synthetic opening and rollback messages. `exchanges` counts four extra exchanges per record in addition to application calls. `size` is the combined byte count in both directions. Limits are 4,096 cases, 2 MiB each and 8 MiB total. `--fuel` is 1–30,000,000 instructions per execution.

`--out` writes a new file containing operation identifiers, totals, format differences and SHA-256 digests. Individual arguments and response bodies are omitted. Keep test reports with the same care as the project. Do not include real tickets, user data or credentials.

## Try the route and response together

```powershell
.\bin\bledc.exe dev trial examples\notes --cases tests\notes.cases.json --out trial.json
.\bin\bledc.exe dev trial examples\notes.bled --cases tests\notes.cases.json --compare trial.json
.\bin\bledc.exe dev trial examples\tickets --cases tests\tickets.cases.json --config plan.json
```

`dev trial` compares three executions in one process. It builds a project from contracts and flows, reconstructs one from the standalone mock data, and compares the effects of passing fixture responses through the wire representation. It also checks two route orderings, statement numbers and the entries used for database checks. Each case can provide its own `db` object. With `--db FILE.json` the object supplies common responses, overridden by the same keys on individual cases.

An optional `plan.json` specifies a simulated configuration and a snapshot of occupied ports. Defaults use 8720 through 8724, HTTP 8720, DB 8723, and one worker slot. Use 1 to 64 slots and up to 100 ports between 1024 and 65535.

```json
{"range":[10700,10799],"port":10700,"db_port":10799,"workers":7,"busy":[10702]}
```

Cases are assigned round robin. `slots` records their counts. Execution remains sequential in one process. `forced` counts cases where an explicit operation ID supersedes ordinary routing. `differences` counts results that changed after the fixture round trip. These differences return 1. Input or check failures return 2. Choose either `--out` or `--compare`. No servers start, no keys or signatures are created, no ports are used and no PIDs or processes are managed.
