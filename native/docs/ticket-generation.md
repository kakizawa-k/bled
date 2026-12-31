# Generate the tickets project in Bled

Start in the kit root. On Windows use `.\bin\bledc.exe` in place of `bin/bledc`.

```text
bin/bledc sample generate tickets --out support
bin/bledc sample generate tickets --compare support
bin/bledc replay support --cases tests/tickets.cases.json
bin/bledc source export support --out support.bled
```

The first command derives contracts, flows and expression numbers for 14 operations, plus the organization, relation, correlation and dependency figures. That makes 46 generated files. It also saves the hand-maintained world in `support/figures/world.json`. Supply this input explicitly to work without other example files.

```text
bin/bledc sample generate tickets --world world.json --out another
```

The default input is the world from `examples/tickets.bled` in a kit or `examples/tickets/figures/world.json` in a checkout. Supply `--root` to run from elsewhere. Choose at most one of `--root` and `--world`.

## Where to edit

For your own project, edit the contracts and flows in the output or the exported `support.bled`. Check a freshly generated folder with `--compare`. Edits will be reported as differences from the example. Generation requires a new destination.

To change the generator, edit the Bled sources below and [rebuild the compiler](system.md).

- [Queries](../src/ticket_reads.bled) cover requester views, support staff views and statistics.
- [Writes](../src/ticket_writes.bled) define creation, assignment, replies and deletion.
- [Transitions](../src/ticket_transitions.bled) cover starting work, closing, reopening as an administrator and repeated requests.
- The operations share [expressions and audits](../src/ticket_model.bled), [branch and slot derivation](../src/ticket_build.bled) and [figures](../src/ticket_figures.bled).

`--compare` leaves the directory untouched and takes its world as input by default. It compares each of the 46 generated files byte for byte after CRLF normalization. It compares the world by JSON value. Recompilation also checks operation digests, the binary bundle and the figures.

Generation and mock replay need no Python, server or database. The output is unsigned. It contains no user data, keys, live database setup files or request fixtures.

[Check the examples](selftest.md) · [Contents](../README.md)