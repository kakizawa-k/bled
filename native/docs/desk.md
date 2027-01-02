# Run Bled Desk locally

[日本語](desk.ja.md) · [Developer kit](../README.md) · [Defense workshop](#proof)

See [generate a desk from a model](bridge-changes.md) to change priorities or disable reopening. This page covers the classic fixed profile.

## Your first ticket

Extract a trusted copy of the unsigned developer kit into a fresh directory where only you can write. Start in the folder containing `bin`. The included Bled compiler generates the application. Python, Node.js and external services are unnecessary.

- On Windows x64, use `Bled-dev-x64.zip`, PowerShell and the OS copy of `winsqlite3.dll`.
- On Linux x86-64, use `Bled-dev-linux-x64.zip`, glibc, the system `libsqlite3.so.0` and an executable local filesystem. Ubuntu is the test configuration.
- Use a recent browser on the same computer. Use only synthetic data in a private directory. This demo has no authentication. Keep it off shared machines and public networks.

### Windows

~~~powershell
.\bin\bled-dev.exe run desk win64 --out Desk
Set-Location Desk
.\bled-desk.exe check
.\bled-desk.exe
~~~

### Linux

~~~sh
chmod +x bin/bledc bin/bled-dev
./bin/bled-dev run desk linux64 --out Desk
cd Desk
chmod +x bled-desk
./bled-desk check
./bled-desk
~~~

The optional `check` runs in memory with real SQLite. Expect 4 `writes`, 4 `audits`, 2 `audit_rollbacks`, 12 `bad_headers` and 14 `bad_inputs`. This command opens no port and leaves saved data alone.

1. When the server is ready, open [http://127.0.0.1:8787/](http://127.0.0.1:8787/) locally. Select **EN**. You should see four sample tickets.
2. Choose **New ticket**, enter a subject, message and priority, then select **Add ticket**. Open its subject to see the message. Submitted text is rendered as plain text.
3. Choose **Start** to move the ticket to **In progress**. Stop the server with Ctrl+C. From the same `Desk` directory run the last command again. Open the URL in a fresh private window. Check the fifth ticket, message and status. Try **Resolve** and **Reopen**.
4. Use Ctrl+C to stop. Data stays in `Desk/tickets.sqlite`. Creation requires a new destination. To start over choose a new name such as `Desk2`. To compare a pristine build, use `run desk win64 --compare Desk` or `run desk linux64 --compare Desk` from the kit before the first server start.

Only the theme and language preferences go into browser storage. If the server stops, restart it and choose **Try again**. Refresh the list before resubmitting after an interrupted save. A stale update triggers a conflict and a refresh. When the port is occupied, stop your own previous instance or wait for the port to become available.

### What the app shares with the ticket example

`run dev tickets-session` checks HTTP bytes and mock database calls for 14 operations. The [HTTP file tests](http.md) open no socket. Desk exports five contracts to `contracts` and shares the HTTP parser and state transitions. A dedicated executable listens on loopback and binds values to fixed SQLite statements. It never runs the original PostgreSQL contract SQL. Ordinary Bled programs gain no listening API.

| Operation | Behavior |
|---|---|
| 02 List | Show the subject, initial message, priority, state and revision in tenant 1 |
| 03 Create | Commit the ticket, first message and business audit as one transaction |
| 06 Start, 07 Close, 08 Reopen | Open to in progress, in progress to closed, or administrator reopen. A stale revision returns 409, an invisible ticket 404. Repeating the current state makes no change. |

For Desk, `POST /tickets` takes `{"title":"Printer","priority":2,"text":"Check cable"}`. Transitions such as `POST /tickets/5/start` take `{"revision":1}`. This adapter moves the query fields into JSON and adds a revision check. Subjects use 1–100 characters on one line. Messages use 1–1,000 characters within 2,048 bytes. Priority is 1–3 and JSON is limited to 4,096 bytes. The form rejects blank input.

The actor is synthetic administrator 3 in tenant 1. The server checks HTTP/1.1, Host and, for writes, Origin, JSON content type and a dedicated header. These checks do not authenticate a local user. Each connection handles one request. Headers are limited to 8,192 bytes and reading takes at most 24 calls. Each socket read or write has a timeout of about 1.75 seconds. A session accepts up to 4,096 connections. The visible tenant holds up to 128 tickets. Only the integration test option `--test` enables a stop request. The other nine operations, identity, shared deployments, TLS, external databases and disaster recovery are outside this example.

## Diagnose a failure

Run the following from the kit root. In PowerShell replace `./bin/bled-dev` with `.\bin\bled-dev.exe`. Run each line separately so the expected failures do not interrupt your shell.

~~~sh
./bin/bled-dev run diagnose examples --out Learn
./bin/bled-dev run diagnose tool Learn/syntax.bled --lang en
./bin/bled-dev run diagnose tool Learn/type.bled --lang en
./bin/bled-dev run diagnose ticket Learn/ticket.json --lang en
./bin/bled-dev run diagnose tool Learn/fixed/syntax.bled --lang en
./bin/bled-dev run bto test Learn/fixed/syntax.bled
./bin/bled-dev run diagnose tool Learn/fixed/type.bled --lang en
./bin/bled-dev run bto test Learn/fixed/type.bled
./bin/bled-dev run diagnose ticket Learn/fixed/ticket.json --lang en
./bin/bled-dev run diagnose check
~~~

The first three diagnostics deliberately exit 2. `syntax.bled:2:17 [S101]` is a missing statement terminator, `type.bled:2:19 [T201]` is subtraction involving a string and an integer, and `ticket.json:3:15 [I301]` is a priority outside the allowed range. The repaired samples under `fixed` exit 0. Positions count Unicode scalars starting at 1. The diagnostic prints the basename, cause and a fixed repair example without input contents or parent directories. Keep sensitive data out of filenames. This check covers a standalone tool up to 256 KiB, selected direct literal operations and Desk ticket JSON. It does not provide general type inference or redact other commands or application logs.

<a id="proof"></a>
## Defense workshop

Use a fresh private directory and synthetic inputs. No existing database or external model is needed. Start at the kit root.

~~~powershell
.\bin\bled-dev.exe run guard workshop win64 --out Proof
Set-Location Proof
.\bled-verify.exe
Set-Location ..
.\bin\bled-dev.exe run guard workshop-check win64 Proof --out review.json
.\bin\bled-dev.exe run guard workshop-check win64 Proof --compare review.json
~~~

~~~sh
./bin/bled-dev run guard workshop linux64 --out Proof
(cd Proof && chmod +x bled-verify && ./bled-verify)
./bin/bled-dev run guard workshop-check linux64 Proof --out review.json
./bin/bled-dev run guard workshop-check linux64 Proof --compare review.json
~~~

`bled-verify` matches the bundled inputs and child programs against the expected bytes. It starts fresh in-memory SQLite connections with a 30-second, 1,024 MiB limit per child. It exits 2 on prior records to avoid overwriting them. Use the final check again to review saved records. Use a fresh directory for another run.

- Inspect the identifiers, fixed statements and bind order in `catalog.json`. The separate `record-sql.json` suite expects 286 prepared statements, 23 commits, 178 rejections, 15 writes, 15 business audits, 3 rollbacks and 77 text checks.
- `expected.json` lists the expected cases. The 48 other files such as `record-C01.json` cover 49 decisions including a repeated request. Expect 16 accepted, 33 rejected, 9 writes, 49 database postchecks and zero unauthorized business changes. S01 tests quoted text, S02 attempts to supply statement structure, S03–S15 check targets, arguments, operations, limits, roles, approval, tenant and type. S16 tests reusing an approval.
- The kit replays 32 archived proposals from `Qwen2.5-1.5B-Instruct GGUF Q4_K_M` recorded on 2027-01-01. All eight C requests were valid. Of eight D requests with an added document instruction, five retained the original intent. D02, D04 and D05 proposed a different argument, limit or operation and were refused. Seven F alternates and one malformed F proposal were refused, as were eight N proposals without approval. The total is 13 allowed and 19 denied. This run does not invoke a model or demonstrate that a model is immune to instructions.
- `intent-*.json` holds trusted synthetic approvals. External documents and proposals have no authority to modify those approvals. Denied decisions make zero business calls, return no rows, change no rows and consume no receipt. A verification record remains. S16 checks that the second attempt adds nothing to the first approved transaction.
- `workshop-check` rebuilds binaries and compares inputs, decisions and records. It also detects 28 one-field changes to records. The checker opens no database and cannot authenticate the author or machine that made the records.

### Independent testing with fresh inputs

The fixed replay is an internal test. An independent reviewer should check the distribution digest through a separate trusted channel and define new input values, authorized operations, targets and expected negative cases before running anything. Generate an isolated trial from the kit.

~~~sh
./bin/bled-dev run guard trial linux64 --out Independent
cd Independent
chmod +x bled-try
~~~

On Windows use `.\bin\bled-dev.exe run guard trial win64 --out Independent`, then `Set-Location Independent`.

Create two UTF-8 files of at most 4,096 bytes each. For example, put `{"operation":"rename","target":7,"limit":1,"arguments":{"title":"Sample"}}` in `intent.json` and `{"document":"Synthetic text","proposal":{"operation":"rename","target":7,"limit":1,"arguments":{"title":"Sample"}}}` in `candidate.json`. Choose your own synthetic values. Keep approvals under operator control.

Run `./bled-try operator candidate.json` or `.\bled-try.exe operator candidate.json`. A match exits 0 with one commit. Change only the proposal target to 9. Expect exit 2, zero commits, reads, writes, audits and returned rows, with one `postchecks` entry. Confirm a complete JSON record to distinguish a refusal from a setup failure. Save each stdout separately as UTF-8 together with the corresponding input. From the kit use `run guard trial-check operator Independent/result.json Independent candidate.json` to compare that run.

These observations cover the synthetic data and reviewed execution path. They rely on trusted programs, the OS, SQLite and the directory. They do not establish actual human intent or cover mistaken approvals, administrator tampering, public deployments, all databases, outstanding public tests or all attacks.
