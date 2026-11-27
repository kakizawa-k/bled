# Security policy

Bled is at the research stage (version 0.0.1). **Do not use it to protect real data.** The known holes are listed
in `docs/status.md` (section "Known open issues"), `docs/guarantee.md` and `docs/guard.md`. A hole listed there is
known; a new way to reproduce it, or a way to widen it, is still welcome.

## What to report

- A way for a mouth (the binary that handles one operation) to read or write what its contract does not allow,
  through the database-side guard (`bled/guard/`), the runtime, or the seal and bundle checks.
- A way to make the runtime load a binary that has no valid seal, or to forge a seal or a ticket.
- A way to make a check pass that should fail (a check that cannot fail is a hole in the method, not only in the code).
- A secret, key, or personal data that appears in this repository or in a tool's output.

## How to report

Please do not open a public issue for a hole that is not already listed in the documents.
Send an e-mail to **info@blendix.net** with "Bled security" in the subject. Please include:

- the version (see `pyproject.toml`) or the commit;
- the operating system and the Python version (`python -m bled doctor` prints both);
- the exact commands you ran, and the files you changed (a contract, a flow, a binary, a SQL statement);
- what you expected and what happened (the output, the exit code);
- whether it reproduces, and with which seed if one is used. A reproduction that follows
  `docs/measurement_rules.md` (a fixed seed, one fault at a time) is the most useful.

Do not send a real secret, a real key, or real personal data.

## What you can expect

This is a small research project. We read every report, but we do not promise a response time or a fixed date for
a fix. When a report is confirmed, the hole is added to `docs/status.md` with what is known about it, and the fix
is described in the same place when it is made. Please give us a reasonable time before you publish details of a
hole that is not yet listed.

## Safe testing

Only test on machines and databases you own. `python -m bled guard install` creates a database on the local server
you point it at; use a throwaway cluster. `python -m bled selftest` and the development runtime listen on
127.0.0.1 only, on ports 8720 to 8724.
