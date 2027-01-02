# Generate a ticket desk and check the impact of a change

[日本語](bridge-changes.ja.md) · [Migration and verification](bridge.md) · [Classic Desk](desk.md)

Work from the directory containing `bin` in a trusted developer kit. Use `.\bin\bledc.exe` in PowerShell or `./bin/bledc` on Linux for each `bledc` below. On Linux, run `chmod +x bin/bledc bin/bled-dev` if needed. Use fresh, private directories and synthetic data only.

## Add a priority

~~~text
bledc desk model --out Definitions
bledc desk edit Definitions/desk.json --patch Definitions/add.json
bledc desk edit Definitions/desk.json --patch Definitions/add.json --out Next.json
bledc desk edit Definitions/desk.json --patch Definitions/add.json --compare Next.json
bledc desk win64 --model Next.json --out Window
bledc desk win64 --model Next.json --compare Window
~~~

Use `linux64` for Linux. Compare the fresh app before starting its server. Open `Window/preview.html` for a local Japanese preview. Click a title to read a ticket. The preview cannot save edits.

Enter `Window`. Run `.\bled-desk.exe check` followed by `.\bled-desk.exe` on Windows. On Linux, run `chmod +x bled-desk`, then `./bled-desk check` and `./bled-desk`. Open [the local desk](http://127.0.0.1:8787/) in a recent browser. The new profile serves Bled-rendered HTML without browser scripts. It requires same-origin `Origin` and `Sec-Fetch-Site` on form submissions.

1. Fill in the title and message, choose `計画対応` (fourth level) and press `追加する` (add). Click `着手する` (start).
2. Press Ctrl+C, restart in the same directory and refresh. The new ticket should read `対応中` (in progress). The database is `tickets.sqlite`.
3. Generate a second app with `bledc desk win64 --model Definitions/desk.json --out Original` to try the original three levels. Run one server at a time. Use separate directories.
4. To disable reopening, run `bledc desk edit Next.json --patch Definitions/freeze.json --out Fixed.json`. Build a fresh app from `--model Fixed.json`. The UI, API, validation and storage layer all enforce this change.

### Read the output

- `model.json` contains 3–6 priority labels in order, beginning at value 1. `actions` sets the labels for start, close and reopen. Only reopen may be disabled with `null`. The model cannot change the server address, SQL, tenant, role or state graph.
- `openapi.json` describes the actual JSON endpoints in OpenAPI 3.1 format. The exported logical contracts in `contracts/` split fields by origin. The wire format for creating a ticket is a single JSON object with `title`, `text` and integer `priority`. A transition requires only `revision`. `actions.json` lists the transitions. `inputs.json` contains validation examples.
- `check` uses in-memory SQLite and checks generated inputs, form decoding, headers, stale forms, storage bounds, conflicting updates, audit rollbacks and isolation. The four-level profile reports 31 model checks, four writes and four audits. Disabling reopen reduces writes and audits to three each. The check does not open a socket.
- A request body can contain up to 4,096 bytes after encoding. Titles may contain up to 100 characters, messages up to 1,000 characters and 2,048 UTF-8 bytes. Text cannot be blank. Use decimal digit tokens for integers. The runtime also enforces checks beyond the OpenAPI schema.
- `desk edit` previews a change. `--out` writes a fresh file and keeps the input. A change specifies the canonical model digest `base`, `revision`, `target` and `value`. The compiler checks the current snapshot and rejects stale changes. Targets are `priorities/append`, `title`, `actions/start`, `actions/close` and `actions/reopen`. A digest carries no authority. Use this unauthenticated sample only in a private folder. Never reuse a database from a different build. The sample has no database migration facility.

## Select tests for a function change

~~~text
bledc bridge focus-sample --out Edits
bledc bridge focus Edits/before.json Edits/renamed.json --out Rename.json
bledc bridge focus Edits/before.json Edits/changed.json --out Differences.json
bledc bridge focus Edits/before.json Edits/changed.json --selected-only --out Quick.json
bledc bridge focus Edits/before.json Edits/reviewed.json --out Updated.json
bledc bridge focus Edits/before.json Edits/uncertain.json --out All.json
~~~

Both commands using `changed.json` write their report and intentionally exit 1. Run them individually in a shell that stops on failures.

| Edit | Selected | Comparison with the full 8 cases |
| --- | ---: | --- |
| `renamed` | 0 | Function, identifiers and path changed. All outputs match. |
| `changed` | 4 | Raising the threshold from 5,000 to 5,500 yen breaks two expectations, for the fee and the total. No misses in this sample. |
| `reviewed` | 4 | The example updates the two expected results for the revised rule. All eight pass. |
| `uncertain` | 8 | Unknown dependency coverage forces a full run. |

Each `bled.focus/1` file is limited to 256 KiB, 16 functions in `nodes` and 128 cases in `tests`. Functions have `language`, a display-only `file`, inline `source` and an ordered list of predecessor ids in `from`. Provide a supported integer function as text or, with `language` set to `plan`, an edited [bridge plan](bridge.md). No external runtime or service runs.

Roots receive the test inputs. Each subsequent node receives the concatenated results of its predecessors in order. The example connects a Rust subtotal, a JavaScript fee and a Bled invoice. Shared work runs once per test. A checked arithmetic error or failed assertion propagates. Cycles, missing nodes, invalid composition arity and unsupported code fail with exit 2.

- Keep node ids stable across revisions. Bindings are compared by slot. Changes to expressions, literals, arguments, control flow and ordered upstream fingerprints can change the selection. Equal fingerprints cover this representation only.
- A change to `context`, `coverage` set to `unknown`, or a removed test selects all remaining tests. Removing tests prevents verification. Hidden external dependencies are outside the model.
- The default command runs the previous suite, the selection including previous failures, and the complete revised suite. Check `audit.missed` for omissions and `inconsistent` for disagreements. Recompute a saved report using `--compare`.
- `--selected-only` runs just the selected tests, skips the baseline, and always reports `verified` as false. Unchanged failures can be missed. Full release checks remain mandatory in the kit. Each BTO1 call has a 50,000-step cap. Each command has a 10,000,000-step aggregate cap. Counts exclude translation and compilation.

See the [design references](bridge-changes.ja.md#設計の参考) for the revisions of BloodScript, Brindle, the Blood function identity experiment and bloodtest. These features are implemented in Bled.
