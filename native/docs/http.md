# Try a service with HTTP files

[日本語](http.ja.md) · [Distribution](../README.md) · [Services](services.md) · [Direct builds](direct.md) · [Simulated rate limits](rate.md)

The compiler and mock application can consume a local HTTP/1 request and return a response using fixtures. They open no port and contact no external service. Use synthetic input only. The files can contain header values and bodies.

## One request

Use the root of the Windows distribution. The included `tests/http-get.json` requests `GET /notes`.

```powershell
.\bin\bledc-direct.exe http encode tests\http-get.json --out get.http
.\bin\bledc-direct.exe http run examples\notes.bled --request get.http
.\bin\bledc-direct.exe http run examples\notes.bled --request get.http --out reply.http
.\bin\bledc-direct.exe http run examples\notes.bled --request get.http --compare reply.http
.\bin\bledc-direct.exe direct mock examples\notes.bled --out app
.\app\bled-app.exe --http get.http
```

- `encode` builds a single HTTP/1.1 request from `method`, `path`, `ticket`, `body` and `headers`. An omitted ticket defaults to the fixture value `ticket`, and `null` omits the field. Supported case-insensitive headers are `Content-Type`, `X-Forwarded-For` and `X-Bled-Idem` or its alias `Idempotency-Key`. The host name `bled.test` is never resolved.
- `run` expects exactly one message. It rejects incomplete messages and surplus bytes. Supply [mock responses](mock.md) with `--db mock.json`. The default is an empty map with the usual fixture defaults. `--fuel N` accepts 0 through 30,000,000.
- `--out` writes bytes to a new file. `--compare` checks all the bytes of an existing file. Without those options the JSON contains `response`, or `response_hex` when the complete reply is not valid UTF-8.
- Give `--http` first in a standalone mock. The generated source, BTO1, C++20 and direct Windows versions support the same input. Standalone mocks cannot write the response to a file.

## Compare a fragmented request with the JSON case

```powershell
.\bin\bledc.exe http replay examples\notes.bled --cases tests\notes.cases.json --chunk 1
.\bin\bledc.exe http replay examples\tickets.bled --cases tests\tickets.cases.json --chunk 7
```

The compiler builds each request and reads it again in pieces, selecting the operation from the wire request. The comparison covers operation selection, response, stop condition, fixture call numbers and arguments, and instruction count. The arguments are never printed. `--chunk` accepts 1 through 270,336 bytes and defaults to 16,384. Limits are 8 MiB total, 131,072 fragments and 4,096 cases.

## Input order and deadlines

```powershell
.\bin\bledc.exe http events examples\notes.bled --events tests\http-events.json
```

`at` is a nondecreasing time in milliseconds within a single day. The tool never reads the wall clock. It processes expired slots before applying each event.

| kind | Other fields | Action |
|---|---|---|
| open | at, slot | Allocate a separate buffer for an unused slot from 0 through 63 |
| data | at, slot, text or hex | Supply 1 through 65,536 bytes. Answer when headers and body are complete |
| end | at, slot | End of input. Answer an incomplete request with 400 or close an idle slot |
| tick | at | Advance deadlines for every slot |

A partial request times out with 408 three seconds after the first byte. An empty slot closes silently after ten seconds. The parser keeps the suffix of a complete message for the next request unless the slot closes. Options include `--db`, `--fuel`, `--out` and `--compare`. Limits are 2 MiB total input, 4,096 events, 256 replies, 3 MiB total response bytes and 30 million total BLEX instructions.

## Scope

This is a local fixture format for HTTP/1.0 and HTTP/1.1. Methods have 1 to 15 uppercase letters. The ASCII request target starts with `/` and has a 2,048-byte limit including its query. The header section through the blank line has an 8,192-byte limit and up to 64 fields. Bodies use `Content-Length` up to 262,144 bytes. This edition has its own rules for duplicates and lengths. HTTP/1.1 requires a host. The host format uses alphanumeric labels with internal hyphens and an optional port.

No chunked request transfer, upgrade, authentication, TLS, streaming, or live server is provided. Parts of the Blood header processing and Bled runtime defaults are used. Host, duplicate and length checks differ from the original server. Full HTTP or server compatibility is unverified. See [HTTP/1.1 syntax](https://datatracker.ietf.org/doc/html/rfc9112) and [status and payload rules](https://datatracker.ietf.org/doc/html/rfc9110).

Exit 0 means the replay completed, including application responses such as 404 and 500. Invalid tool options and comparison errors return 2. Malformed single messages and VM stops return 3. Event logs retain HTTP-level failures as results.
