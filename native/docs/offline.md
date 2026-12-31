# Check deployment assumptions and public records locally

[日本語](offline.ja.md) · [Guide](../README.md) · [Unsigned service](store.md) · [Public signatures](public.md)

These research commands do not connect, change privileges, start a service, sign or approve anything. Use synthetic configurations and keep credentials out of the inputs.

## Compare role names without a database

For example, create `roles.json` with the following contents.

~~~json
{"port":"app_port","entry":"app_in","split":true,"suffix":"test","bled_schema":"service_core"}
~~~

~~~sh
bledc guard names examples/notes.bled --config roles.json --out roles-plan.json
bledc guard names examples/notes.bled --config roles.json --compare roles-plan.json
~~~

- `owner`, `exec_`, `port`, `entry`, `bled_schema` and `api_schema` represent the owner role, executor, port role, login role and two schemas. Here `port` is a role name. A true `split` separates the login and port roles. A nonempty `suffix` applies to both. The example plans a login as `app_in_test` and a port role of `app_port_test`.
- The command projects name substitutions from the original `guard/pg.py` over generated rules and a fixed session opening. It reports size, SHA-256 and occurrence counts. It cannot receive or execute arbitrary SQL. Some original substitutions also affect string contents. This is not a semantic SQL parser.
- This subset accepts lower-case ASCII letters and underscores, plus digits after the first character. It rejects duplicates, `pg_` prefixes, collisions with other defaults, and names over 63 bytes with the suffix. It does not check all reserved words or a running cluster. [PostgreSQL identifiers](https://www.postgresql.org/docs/current/sql-syntax-lexical.html)

## Review Linux restrictions

~~~sh
bledc runtime profile --abi 6 --out linux-plan.json
bledc runtime profile --abi 6 --compare linux-plan.json
~~~

Supply a Landlock ABI number as a scenario. The optional `--config` accepts the same inputs as the [runtime plan](supervisor.md). This command models Linux x86-64 and the features of the original `runtime/lxsb.py` through ABI 6. It never probes the OS. The status describes the requested feature set under the supplied assumption.

| ABI | Planned coverage | Status |
|---|---|---:|
| 0 | Assumed unavailable | 43 |
| 1–3 | Corresponding filesystem stages only. Required TCP restrictions missing | 47 |
| 4 | TCP bind and connect restrictions | 0 |
| 5 | Also device ioctl | 0 |
| 6 and above | Also signal and abstract UNIX socket scopes | 0 |

`applied` and `live` are always false. Check effective runtime settings separately. TCP rules select ports and do not establish restrictions on destination hosts. [Landlock](https://docs.kernel.org/userspace-api/landlock.html) · [System call filtering](https://docs.kernel.org/userspace-api/seccomp_filter.html) · [No new privileges](https://docs.kernel.org/userspace-api/no_new_privs.html) · [Resource limits](https://man7.org/linux/man-pages/man2/getrlimit.2.html)

## Review a supplied public record

~~~sh
bledc seal review examples/notes.bled record.bin --public public.bin --minimum 7 --build reviewed
~~~

Supply an existing 184-byte signed BSL1 record, the corresponding 32-byte public key and the minimum version separately. Optional `--build` also requires an exact match of the eleven files from `build`. The public key and minimum version cannot be chosen by the record itself.

The command reports malformed record 31, invalid public signature 34, old version 35, bundle or library mismatch 33, and expression, operation count or compared build mismatch 36. Input, argument and compilation errors use 2. Zero indicates agreement with the supplied public data. This does not assess key trust, approve individual files or verify a complete original store. The standalone signature tests use valid public examples. No positive end-to-end test with an actual service and a valid signed record has been performed. Keep the existing independent signing and verification procedure.
