# Add a second operation and approve a store

[日本語](tutorial.ja.md) · [Quickstart](quickstart.md) · [Contract](reference_contract.md) · [Flow](reference_flow.md) · [Whole figures](reference_figures.md)

Use Python 3.12+ from the root of this checkout. The commands use sibling directories for your
project and generated files. Use fresh names for the store and keys. No database is needed.

## 1. Make the first operation

If you already created `../shop` in the [quickstart](quickstart.md), keep that project and skip this command.

```sh
python -m bled new ../shop --run
```

## 2. Read the source

Open these files in `../shop`. The operation ID joins the contract to its steps.

| File | What to look for |
|---|---|
| `op_0000000001.contract.json` | `GET /items`, a read scoped to one tenant, the `list_items` expression and its required calls |
| `op_0000000001.flow.json` | Get the context, call `list_items` and return the rows as `items` |
| `figures/world.json` | The whole-system contract, including shared blocks and tables |
| `figures/{org,relation,correlation,dependency}.json` | Four views of the same system |
| `request.json` and `dev.db.json` | A request and simulated query results. Only use test data here. |

## 3. Add a second operation

Read [the short example](../examples/add_operation.py), then run it on the starter.

```sh
python examples/add_operation.py ../shop
python -m bled contract check ../shop/op_0000000002.contract.json
python -m bled flow check ../shop/op_0000000002.contract.json ../shop/op_0000000002.flow.json
```

The new contract declares `GET /items/recent`. Its `recent_items` statement keeps the tenant
condition and selects the five greatest IDs. The success branch requires this expression.
The flow calls it. The script also adds `recent.request.json` and one `recent_items` result to
`dev.db.json`. Review these changes. It refuses to replace an existing second operation.

A useful negative check is to change only `recent_items` in the new flow to `recent_item`.
Repeat `flow check`. Rule `F20` names the unknown expression. Restore the original spelling.

## 4. Reconcile the diagrams

Run this once before updating the diagrams. Expect a **nonzero** exit and a diagnostic
mentioning `/items/recent`. The individual contract and flow can agree while the whole system differs.

```sh
python -m bled figures check ../shop
```

If the new operation belongs in the system, regenerate the four diagrams and inspect the diff.
Changes to shared facts belong in `figures/world.json`. Building and running never update diagrams.

```sh
python -m bled figures emit ../shop
python -m bled figures check ../shop
python -m bled run ../shop
python -m bled run ../shop --input ../shop/recent.request.json --calls
```

The first route returns two items. The second returns one. Both can use expression number
10000 because the runtime selects the operation before looking up the fixture.
`--calls` prints expression numbers and argument counts. The simulated results do not execute SQL.

## 5. Keep and approve a store

```sh
python -m bled build ../shop --out ../shop-store
```

The new store is unsigned. Review the source, the diagram changes and the build result
before approving. Generate a key once in a private directory outside every repository.
On Windows, choose a directory only you can read. Omit `keygen` if you already have a key.

```sh
python -m bled seal keygen --out ../shop-keys
python -m bled seal sign ../shop-store --key ../shop-keys/seal.priv
python -m bled seal verify ../shop-store --pub ../shop-keys/seal.pub
python -m bled run ../shop-store --pub ../shop-keys/seal.pub --input ../shop/recent.request.json --db ../shop/dev.db.json
```

The signing step repeats the checks. Verification covers the bundle, shared library and
store manifest. Use a public key you trust independently. Keep `seal.priv` secret.
The expected response includes `status: 200` and `{"items":[{"id":"2","title":"second"}]}`.
Request data and the simulated database remain external inputs. Editing them does not
change the approved operation. A changed contract requires a new build and approval.

## 6. Optional local HTTP

On Windows x64 or Linux x86-64, use the source project for a local trial with a fresh key.

```sh
python -m bled dev up ../shop --out ../shop-run
curl -H "X-Bled-Ticket: demo" http://127.0.0.1:8720/items/recent
python -m bled dev down --out ../shop-run
```

On Windows use `curl.exe`. The development server uses local fixtures. To explore database
enforcement with a disposable PostgreSQL cluster, follow the [quickstart](quickstart.md).
For the individual `emit`, `conform` and `chain build` commands, see the [CLI reference](reference_cli.md).
