# Review runtime settings and supervisor logs

[日本語](supervisor.ja.md) · [Get started](../README.md) · [Runtime tables](guard.md)

`bledc runtime` inspects explicit files offline. It never launches, stops or queries system processes, probes a listener or binds a port. It cannot determine whether a service is currently running.

## 1. Review proposed settings

In the extracted `Bled-x64` directory, save this as UTF-8 `settings.json`.

```json
{"tag":"demo","platform":"linux","machine":"x86_64","bits":64,"workers":2,"ports":"8800-8804","port":8800,"db_port":6475,"busy":[8801]}
```

```powershell
.\bin\bledc.exe runtime plan examples\notes --config settings.json --out plan.json
.\bin\bledc.exe runtime plan examples\notes --config settings.json --compare plan.json
```

The compiler reloads the project and checks the operation binaries, candidate bundle, routes, expression bindings and reconstruction for simulated execution. The result includes proposed relative filenames, route counts and instruction counts. No process, trust root, key or approved store participates. A plan grants no permission to execute.

| Setting | Default | Accepted values |
|---|---|---|
| `platform`, `machine`, `bits` | `windows`, `x86_64`, 64 | `linux` or `windows` with 64-bit `x86_64` or `AMD64` |
| `tag` | `main` | 1 to 64 ASCII letters, digits, underscores, hyphens or non-leading dots |
| `workers` | 2 | 1 through 64 |
| `ports`, `port` | `8720-8724`, 8720 | Up to 100 ports within 1024 through 65535. Supply `[low,high]` or `"low-high"`. The HTTP port must be in this range |
| `db_port` | 6475 | 1 through 65535. Must differ from the HTTP port |
| `busy` | Empty array | List of occupied ports in a snapshot. Including the HTTP port causes rejection |

`--config` is optional. The tool ignores the host OS and environment variables when choosing defaults. Use decimal numbers without signs or additional leading zeros in a `ports` string.

## 2. Create a synthetic event log

Save this as `events.json`.

```json
[
  {"event":"spawn","slot":0,"pid":121},
  {"event":"spawn","slot":1,"pid":122},
  {"event":"exit","slot":0,"pid":121,"wait_status":7936},
  {"event":"spawn","slot":0,"pid":123},
  {"event":"exit","slot":1,"pid":122,"wait_status":9},
  {"event":"failed","slot":1,"pid":0}
]
```

```powershell
.\bin\bledc.exe runtime events events.json --config settings.json --out trial.log
.\bin\bledc.exe runtime events events.json --config settings.json --compare trial.log
.\bin\bledc.exe runtime log trial.log --config settings.json --strict --out summary.json
.\bin\bledc.exe runtime log trial.log --config settings.json --compare summary.json
```

Worker slots start at zero. Use `spawn` for a start, `exit` for a termination and `failed` for a failed start. An exit takes either `code` or, for Linux termination records, `wait_status`. This example produces exit codes 31 and 137, one restart and one failed start. Windows also supports `{"event":"job","error":87}` and `{"event":"assignment","error":5}`.

## 3. Read a report

- `last_started` contains the most recently started PID in each slot. It retains the value after an exit, as in the original parser. `without_exit` records slots with no corresponding exit. Neither proves that a process exists.
- `exit_codes` lists distinct codes in numeric order. `exit_counts` gives each frequency. The report separately counts codes associated with seal verification and Linux sandbox setup.
- The reader accepts `S`, `X`, `F` and the Windows records `J63` and `A62`. An `F` record can carry the previous PID or zero after its slot. The comparison with the original parser covers canonical records. The reader does not try to reproduce permissive parsing of damaged lines.
- With `--strict`, malformed lines, unmatched exits, overlapping starts, slots outside the plan and other record issues produce a report and exit status 1. A recorded failure or nonzero worker exit alone is a valid event. Invalid input documents and comparison mismatches give status 2.
- Limits are 1 MiB, 32,768 lines and 4,096 distinct exit codes. The report includes the first 32 diagnostics and 32 Windows Job records. Diagnostics contain line numbers and categories only, without the content of unknown lines. `--out` creates a new file.

The exit table is selected by the platform in the configuration. Both platforms report seal exits 31 and 33–36. Linux additionally records sandbox setup exits 41–47. On Windows those seven numbers are ordinary exit records. `dev test --only platform` checks both interpretations and validates the headers, permissions and frame capacity of four ELF console programs in memory. It starts no service.

## Review a recorded run

`bled-dev run runtime review snapshot.json --out report.json` checks the supervisor and the starts and exits for each slot. `--compare report.json` runs the check again and compares the result. `runtime review --self` checks the public examples. Only the supplied observations are consulted. No live process lookup, signalling or PID file change occurs.

~~~json
{"platform":"windows","tag":"dev","root":"example dir","parent":412,
 "log":"S1 422\nX2 422 0\nS1 423\nX1 423 0\n",
 "observations":{"412":{"alive":false},"422":{"alive":true,"line":"example dir/bin/bled_rt_dev.exe"}}}
~~~

The optional `initial` array contains `[slot, PID]` pairs. Only an exit with the same slot and PID cancels a start. Reused numbers are reviewed again. A live Linux record also needs `same_file` set to true. A mismatched live supervisor ends the review immediately. Exit codes are 0 for consistent observations, 1 for a different run and 2 for invalid input or a comparison error. These observations do not authenticate a process or grant permission to act on one.
