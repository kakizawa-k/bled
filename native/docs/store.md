# Build an unsigned service and compare its data

[日本語](store.ja.md) · [Guide](../README.md) · [Read public signatures](public.md)

Use `build` to rebuild one service from sources and review its operations against their contracts locally. Supply a fresh destination. The input is a Bled source beginning with `service 1;` or a directory with contracts, flows and project figures. For the small distribution, substitute `bledc-direct` for `bledc`.

~~~sh
bledc new catalog.bled --resource catalog
bledc build catalog.bled --out reviewed
bledc build catalog.bled --compare reviewed
bledc source import catalog.bled --out editable
bledc build editable --compare reviewed
~~~

`--compare` regenerates all eleven files and checks names, lengths and every byte. Missing, extra or changed files fail. Use a stationary local directory. If a write fails partway through, discard the incomplete result and rebuild under a new name. `build` writes `candidate.json` last and checks the files again after writing.

| File | Contents |
|---|---|
| `store.pack.json` | Contracts, flows, expression numbers, BLEX hex by ascending operation number, and a single shared name table |
| `lib.blex` | Shared library |
| `allow.bin` | Permitted statement numbers and arities by operation. Only `bundle.bin` contains the trailing sentinel. |
| `figures/{org,relation,correlation,dependency}.json` | Four figures with elements sorted by type and ID |
| `figures/world.json` | World contract. A directory preserves its original bytes. A Bled input uses the same format as `source import`. |
| `bundle.bin` | Routes, executable operations and permissions |
| `manifest.json` | Unapplied route, statement and check details |
| `candidate.json` | Operation count and sizes and SHA-256 digests of the other ten files. Approval and signature flags are always false. |

## Compare data with the original release

~~~sh
bledc build editable --against previous
~~~

Use with an existing local `previous` directory from the original `bled build`. This compares only the eight files in the first five rows above. All other files are outside its scope. Look for `data_only` true and `files_checked` 8. Use the original source directory because the comparison includes whitespace and line endings of `world.json`.

`build` re-emits BLEX and compares paths. It checks operations and permissions against the bytes in the bundle. Path checking models zero and one loop iterations. This cannot establish correctness for all inputs. This command does not perform the original independent checks or create admission records, cache tags or signatures. `checker_run` records whether those original independent checks ran and is always false here. The result cannot serve as an approved store.

To inspect separate `.blex` files for each operation, use `compile` and `compare`. Other commands with a `--candidate` option use that layout.
