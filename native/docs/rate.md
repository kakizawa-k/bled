# Limit simulated requests

[日本語](rate.ja.md) · [Local runs](compatibility.md) · [Sources and modifications](../NOTICE)

Run these examples at the root of a single-executable kit. Replace `bledc-one` with `.\bin\bledc-one.exe` on Windows or `./bin/bledc-one` on Linux. Use `bledc-direct` for the smaller direct build. All inputs come from files. No real clocks, connections or external databases are involved.

~~~sh
bledc-one http rate tests/rate-plan.json
bledc-one http rate tests/rate-plan.json --out decisions.json
bledc-one http rate tests/rate-plan.json --compare decisions.json
bledc-one http events examples/notes.bled --events tests/http-events.json --rate tests/rate.json
~~~

The first three commands process the same seven requests. `--out` creates a new file. `--compare` checks every byte of an existing file. In the last example two simulated connections share one allowance. Expect statuses 404, 429 and 408 in that order. Omitting `--rate` gives 404, 200 and 408.

## Settings and units

`{"tokens":3,"period_ms":1000,"burst":2}` starts full at two tokens and recovers continuously at three tokens per 1,000 milliseconds up to the capacity `burst`. The compiler uses exact fractions and rounds only the wait up to milliseconds. `tokens` and `burst` are integers from 0 to 1,000,000. `period_ms` is an integer from 1 to 86,400,000. Zero tokens allow no refill. The only unlimited configuration is `{"unlimited":true}` on its own.

The file for `http rate` has exactly two fields, `rate` and `requests`. The array contains 1 to 4,096 requests with a required integer timestamp `at` from 0 to 9,223,372,036,854,775,807 milliseconds. Optional integer fields are `key` for an independent bucket (0 through 255, default 0) and `weight` for the cost (0 through 1,000,000, default 1).

- `allowed` admits the request. A zero cost leaves both state and timestamp unchanged.
- `denied` reports a temporary shortage. `base_ms` is the later of the input time and the last consumption time for the key. `retry_after_ms` is the wait from this base if no one else spends tokens.
- `exceeds_burst` reports a cost above capacity or a shortage without refill. The wait is `null`. Neither refusal changes the balance or the stored time.

## HTTP replies

The `--rate` argument to `http events` takes just the settings object. All connections, including reopened slots, share one bucket per invocation. Event times must be nondecreasing and within one day. A syntactically valid request costs one at completion, before routing. This includes 404 responses. Framing errors and timeouts do not consume tokens. A refusal spends no instructions or mock DB calls. It produces 429 with `Cache-Control: no-store`, a `Retry-After` header in whole seconds rounded up for a finite delay, and no body for HEAD. The report uses `bled.http-events/2` and includes `rate.allowed` and `rate.limited`. Omitting the option retains `bled.http-events/1`.

The scope is file-based simulation. It does not implement concurrent service admission, reservations, configuration changes or network protection.