# Create your own copy of a sample

[日本語](samples.ja.md) · [Edit a service](services.md)

Run these commands in the extracted distribution. Use `--root DIR` to select another distribution or a source root. Sample lookup does not search your home or the environment.

```powershell
.\bin\bledc.exe sample list
.\bin\bledc.exe sample cases tickets
.\bin\bledc.exe sample run tickets --case 1
.\bin\bledc.exe new my-notes.bled --example notes --run
.\bin\bledc.exe new helpdesk --example tickets
.\bin\bledc.exe run helpdesk --request helpdesk\request.json
.\bin\bledc.exe replay helpdesk --cases helpdesk\sample-cases.json
```

`notes` has six operations and 18 requests. `tickets` has 14 operations and 56 requests. Numbers in `sample cases` start at one and include expected error responses. By default `sample run` selects the first success case that routes to the intended operation. All requests use local mock data.

- A single `.bled` file contains the contracts, flows, expression numbers, world and figures. `--run` during creation uses the original sample fixtures. The service source omits mock requests and DB data.
- A directory includes the first successful `request.json` and its `dev.db.json`, plus `sample-cases.json` with all requests and their individual fixtures. You can edit them separately from the supplied sample.
- The compiler checks the library, operations, bundle and request trace against the supplied references before copying. These comparisons provide no signature or publisher authentication. Use a fresh destination.
