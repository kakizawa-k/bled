# Optional index of Blood candidates

[日本語](blood_index.ja.md) · [Compiler](../README.md) · [Sources](../NOTICE)

From the parent directory of `native` in the source distribution, use `.\build\Release\bled-index.exe` on Windows or `./build/bled-index` on Linux for `bled-index`. Put a JSON array of up to 256 paths to UTF-8 `.blood` files in `paths.json`, for instance `["sample.blood"]`. Paths are relative to the working directory.

~~~sh
cmake -S native -B build
cmake --build build --config Release --target bled-index
bled-index paths.json --out files.jsonl
bled-index paths.json --functions --out functions.jsonl
~~~

The output has one JSON record per file. The default reports namespaces, declarations, tests, reference spellings, warnings and calls. `--functions` records locations and references by function. The tool never executes the files under study.

Other modes take internal research tables. A list of paths is insufficient for these modes.

- `--signatures` and `--references` use located declarations and type information.
- `--receivers` collects namespaces, bindings, parameter types, records, variants and call sites. `--receiver-types` associates type heads with declarations. See `tools/blood-receivers.bled` for their schemas.
- `bled-index registry.json --call-sites batch.json --out results.jsonl` matches calls against declarations with a limit of 32,768 functions and 250,000 sites per batch. See `tools/blood-dispatch.bled`.

The surrounding research scripts check the pinned files, assign IDs, construct batches and summarize results. The research tables and the Blood checkout are separate from the compiler kit. Proposals rely on type heads, explicit argument counts and visibility. Pattern scope, type parameters, implementation and service selection can remain uncertain. Preserve the original unresolved flags when using these leads for review. Building and running Bled applications does not require this index.