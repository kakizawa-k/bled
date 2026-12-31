# Run a compiled service separately

[日本語](mock.ja.md) · [HTTP input files](http.md) · [Service sources](services.md) · [Compiler overview](../README.md)

Build a local mock from a service definition you have reviewed. After the build, the Windows x64 VM and your compiled `.bto` suffice for requests specified by method and path. Run these commands from the distribution directory with unused output names.

```powershell
.\bin\bledc.exe compile examples\notes.bled --mock notes.bto
.\bin\bledc.exe compare examples\notes.bled --mock notes.bto
.\bin\bledvm.exe --check notes.bto
.\bin\bledvm.exe notes.bto --manifest
.\bin\bledvm.exe notes.bto --method GET --path /notes
.\bin\bledvm.exe notes.bto --cases tests\notes.cases.json
```

The last command covers 18 requests, 189,233 instructions and 40 mock database calls. The same commands work with `tickets.bled` and `tickets.cases.json`. To use an original JSON project, specify a directory in place of `examples\notes.bled`.

## Inputs and execution

- Use local programs built from trusted sources. BTO1 is an executable tool format. The VM's `--check` validates structure, instructions and stack usage. Authorship and permission to run a tool require separate controls. The VM does not sandbox arbitrary third-party BTO1 files.
- Supply one request with `--request request.json` and optional database responses with `--db mock.json`. Alternatively set `--method` and `--path`. Omitting them selects the first operation's method and path. The program never looks up `dev.db.json` implicitly. Provide explicit fixtures when the mock defaults are insufficient for the expected response.
- Supply a list of 1 to 4,096 requests with `--cases FILE`. Each record includes `request`, an optional `db` and any expectations, as in the public examples. This mode excludes single-request options. An explicit `id` selects the operation directly. Omit it to test routing.
- `--fuel N` allows 0 to 30,000,000 instructions per request, defaulting to the upper limit. An abnormal stop for a single request returns exit code 3 and a `stop` number. Malformed input and failed expectations return 2. Use `--trace` only on synthetic data. It includes argument contents.
- `--manifest` lists operations, route count and digests after reconstruction. `approved` remains false. Use `--licenses` to read the notices and terms. Include the distribution's `licenses` directory with any redistributed build.

## Generation and comparison

```powershell
.\bin\bledc.exe compile examples\notes.bled --mock linked.bled
.\bin\bledc.exe build-tool linked.bled --out linked.bto
.\bin\bledc.exe compare examples\notes.bled --mock linked.bto
```

`linked.bled` is the executable Bled tool source. Edit contracts and flows in the original service source and regenerate. With the same build, the direct `.bto` output and the file built via `build-tool` have identical bytes. `compare` recompiles the service and compares the selected file byte for byte. Keep compiler versions aligned.

Compilation checks contracts, flows, figures, statement numbers, symbolic paths and BLEX. The generated program carries the BLEX handlers and library, operation ids, routes, expression names, numbers and arities, digests and the Bled helpers it uses. It omits the original directory name, SQL text, development database and test requests. BLEX can contain response text and other constants. Keep secrets out and review the artifact before distribution.

All handlers together may occupy up to 896 KiB. The embedded JSON has a 2 MiB limit. At startup the program checks the payload digest, library signatures and each instruction, then reconstructs the bundle, route table and statement allowlist. Preserve the original signing and approval process for trust decisions. A standalone mock provides no real database access, network listener or access to the approved store.
