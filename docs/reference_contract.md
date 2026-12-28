# Reference: the contract file

A contract (`<id>.contract.json`, form `bled-contract/2`) is the written promise of one operation: who may call it, what it reads and writes, which statements (expressions) it may run, how each ending looks. The mouth (binary) and the flow are checked against it. This page lists every field of the schema (`bled/contract/schema.json`), taken from the schema by a script, and what each check looks at. The row counts are checked against the schema: see the last section.

## Start from a neighbour

Do not write a contract from nothing. Copy the contract of the closest operation in `examples/notes` (a read: `op_0000000a01`; a write with an audit: `op_0000000a02`; a path variable and a role gate: `op_0000000a03`), then change only what differs. `python -m bled new <dir>` writes a one-operation starting project. The id is `op_` or `job_` plus ten hex digits and is also the file stem (`op_0000000a07.contract.json`, `op_0000000a07.flow.json`). The worked example (an eighth operation added to the notes sample) is in `reference_figures`.

`bled/contract/common.json` declares the `c.ctx` columns. A simulated row starts with
a gate marker, then `user_id`, `tenant_id` and `roles` encoded as a JSON array string.
See the [fixture example](install.md). Assign an integer `expr_base` before building an
operation with expressions. Expression numbers are `expr_base + slot - 1`.

## The shape in one look

Every top-level field is required (the schema forbids extra keys). Arrays that are not needed are written empty (`[]`, `{}`).

## Every field

Columns: where (`top` = the top level; `x.y` = field y inside x; `x[kind]` = the shape used when the kind / type / mode is that value; `#n` = the n-th allowed shape), field, required, type, allowed values and limits, meaning, an example taken from the sample contracts (or the first allowed value), and what the checks look at (codes are explained in `reference_errors`).

### `top`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| top | `form` | yes | const | "bled-contract/2" | Form marker. Must be bled-contract/2. | "bled-contract/2" | J |
| top | `id` | yes | ref | contract_id | Contract id: op_ or job_ plus 10 hex digits. Also the file stem. | "op_0000000a01" | J, F03 |
| top | `rev` | yes | integer | minimum=1 | Revision of the contract (integer, 1 or more). Accept records may not be newer. | 1 | S27 |
| top | `kind` | yes | enum | "read" / "write" / "stream" / "job" | Contract kind: read / write / stream / job. | "read" | S01, S02, S04 |
| top | `title` | yes | string | minLength=1 | Human name, e.g. POST /notes. | "GET /notes" | J |
| top | `block` | yes | string | - | Block (leaf of the org figure) that owns this operation. | "notes" | R1_exists, R1_leaf, R1_consistent |
| top | `expr_base` | yes | integer\|null | minimum=10000; maximum=65505 | Number of the first expression; slot k gets base + k - 1 (null is a draft value). | 10000 | F02 |
| top | `trigger` | yes | ref | trigger | What starts the operation: http (method, path), clock (schedule), queue (retry rules). | {"type": "http", "method": "GET", "path": "/notes"} | S01, R1_consistent |
| top | `origin` | yes | ref | origin | Where the contract came from (relation copy/split, ledger id, handler, file). | {"relation": "copy", "ledger_id": "op:GET /notes", "ledge... | J |
| top | `input` | yes | ref | input | Input description: dialect, body, fields. (arg_src: input reference such as query.title.) | {"dialect": "strict", "body": {"media": "none", "required... | S10, S25, F41 |
| top | `gates` | yes | array | minItems=1; items: gate | The gates (who may call). Exactly one identity gate is required. | [{"key": "g1", "kind": "login", "from": ["session"], "cha... | S04, S05, S12, F31-F33 |
| top | `texts` | yes | object | values: text | Map of message texts of the operation (key -> s, n). | {"t_not_found": {"s": "note not found", "n": 0}} | S29 |
| top | `audits` | yes | object | values: audit | Map of audit kinds (name -> category, action, origin). | {"note_created": {"category": "notes", "action": "create"... | S18, S20, J |
| top | `exprs` | yes | array | items: expr | The statements (expressions) the operation may run. The mouth never writes SQL; it calls these by number. | [{"key": "list_notes", "slot": 1, "tx": 1, "rw": "r", "sc... | S06-S18, S30, S32, F20-F26 |
| top | `branches` | yes | array | minItems=1; items: branch | Every ending of the operation (gate refusals, input errors, success...). | [{"key": "gate_g1", "by": "gate", "gate": "g1", "audit": ... | S20, S29, S31, F11, F30, F31 |
| top | `outputs` | yes | object | values: output | Map of response shapes (name -> media, open, fields). | {"ok": {"media": "json", "open": false, "fields": [{"name... | S21, J |
| top | `egress` | yes | array | items: egress | List of calls to outside parties. | [{"key": "mail", "dest": "d.mail_gateway", "class": "mail... | S22, R3_dest_listed, F37 |
| top | `enqueues` | yes | array | items: enqueue | List of jobs this operation puts on the queue. | [{"job": "job_00000000b1", "expr": "enqueue_send", "max":... | S23, R4_* |
| top | `idempotency` | yes | ref | idempotency | How repeated requests are handled: na (reads) / none / natural / key. | {"mode": "na"} | S24 |
| top | `limits` | yes | ref | limits | Resource limits per request (time, memory, bytes, DB calls). | {"time_ms": 4000, "mem_kb": 256, "req_bytes": 8192, "resp... | J |
| top | `parts` | yes | array | items: string | Library parts the flow uses, e.g. lib.bi.len. Every part the flow uses must be listed here. | items: string | F36 (used but undeclared), I36 (declared but unused) |
| top | `filled` | yes | ref | filled | Who filled each part of the contract: machine / transpiler / run_record / ai / default. | {"input": "machine", "gates": "machine", "exprs": "machin... | J |
| top | `unknown` | yes | array | items: string | JSON pointers to parts that are still unknown (must be empty to pass F01). | items: string | S26, F01 |
| top | `accept` | yes | array | items: accept | Acceptance records: which run of which binary was accepted against which revision of the contract. | items: accept | J; S27 (rev not newer than the contract) |

### `trigger[http]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| trigger[http] | `type` | yes | const | "http" | Trigger kind; fixed by the shape named in the heading (http / clock / queue). | "http" | J, N04 |
| trigger[http] | `method` | yes | enum | "GET" / "POST" / "PUT" / "PATCH" / "DELETE" | HTTP method. | "GET" | R1_consistent |
| trigger[http] | `path` | yes | string | - | Route path; {name} marks a path variable. | "/notes" | R1_consistent, F41 |

### `trigger[clock]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| trigger[clock] | `type` | yes | const | "clock" | Trigger kind; fixed by the shape named in the heading (http / clock / queue). | "clock" | J, N04 |
| trigger[clock] | `schedule` | yes | oneOf | - | Clock trigger: every_s, or daily_at plus tz. | - | J |
| trigger[clock] | `fanout` | yes | oneOf | - | Clock trigger: contract id that is run once per target (or null). | - | J |

### `trigger[clock].schedule#0`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| trigger[clock].schedule#0 | `every_s` | yes | integer | minimum=1 | Clock trigger: run every N seconds. | minimum=1 | J |

### `trigger[clock].schedule#1`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| trigger[clock].schedule#1 | `daily_at` | yes | string | - | Clock trigger: time of day, HH:MM. | - | J |
| trigger[clock].schedule#1 | `tz` | yes | enum | "UTC" / "Asia/Tokyo" | Clock trigger: time zone, UTC or Asia/Tokyo. | "UTC" | J |

### `trigger[queue]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| trigger[queue] | `type` | yes | const | "queue" | Trigger kind; fixed by the shape named in the heading (http / clock / queue). | "queue" | J, N04 |
| trigger[queue] | `max_attempts` | yes | integer | minimum=1 | Queue trigger: how many tries before the job is dead. | minimum=1 | J |
| trigger[queue] | `backoff_base_s` | yes | integer | minimum=0 | Queue trigger: first retry wait, seconds. | minimum=0 | J |
| trigger[queue] | `backoff_max_s` | yes | integer | minimum=0 | Queue trigger: longest retry wait, seconds. | minimum=0 | J |
| trigger[queue] | `resumable` | yes | boolean | - | Queue trigger: true when a job can resume after a stop. | - | J |

### `origin`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| origin | `relation` | yes | enum | "copy" / "split" | Origin: copy or split of the original handler. | "copy" | J |
| origin | `ledger_id` | yes | string | - | Origin: id of the ledger entry the contract was derived from. | "op:GET /notes" | J |
| origin | `ledger_digest` | yes | string | - | Origin: fingerprint of the ledger entry. | "0000000000000000" | J |
| origin | `handler` | yes | string\|null | - | Origin: name of the original handler (null if none). | - | J |
| origin | `file` | yes | string\|null | - | Origin: source file of the original handler (null if none). | - | J |
| origin | `line` | yes | integer\|null | minimum=1 | Origin: first line in the original file (null if none). | minimum=1 | J |
| origin | `lines` | yes | integer\|null | minimum=1 | Origin: number of lines of the original handler. | minimum=1 | J |
| origin | `run_records` | yes | array | items: string | Origin: ids of execution records the contract was drawn from. | items: string | J |

### `field`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| field | `in` | yes | enum | "path" / "query" / "header" / "body" / "job" | Input field: where it comes from (path/query/header/body/job). Branch: list of input places it covers. after: n/a. | "query" | S03, S10, F41 |
| field | `name` | yes | string | - | Field / argument / event / output field name. | "title" | S03, F41 |
| field | `type` | yes | enum | "str" / "int" / "float" / "bool" / "date" / "datetime" / "list" / "object" / "file" / "any" | Value type of the input field: str int float bool date datetime list object file any. | "str" | J, N04 |
| field | `items` | no | enum | "str" / "int" / "float" / "bool" / "date" / "datetime" / "object" / "file" / "any" | Input field of type list: type of the elements. | "str" | J |
| field | `required` | yes | boolean | - | true when the field / body must be present. | false | S25, J |
| field | `nullable` | yes | boolean | - | true when null is allowed. | false | J, N09b |
| field | `default` | no | any | - | Default value when the input is absent. | - | J |
| field | `min` | no | number | - | Input number: smallest allowed value. | 1 | J, N04 |
| field | `max` | no | number | - | Input number: largest allowed value. | 3 | J, N04 |
| field | `min_len` | no | integer | minimum=0 | Input string: shortest allowed length. | 1 | J, N04 |
| field | `max_len` | no | integer | minimum=0 | Input string: longest allowed length. | 100 | J, N04 |
| field | `enum` | no | array | minItems=1 | Allowed values of the input field. | minItems=1 | J, N04 |
| field | `pattern` | no | string | - | Input string: regular expression the value must match. | - | J, N04p |

### `out_field`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| out_field | `name` | yes | string | - | Field / argument / event / output field name. | "items" | S03, F41 |
| out_field | `type` | yes | enum | "str" / "int" / "float" / "bool" / "date" / "datetime" / "list" / "object" / "any" | Value type of the output field: str int float bool date datetime list object any. | "list" | J, N04 |
| out_field | `nullable` | yes | boolean | - | true when null is allowed. | false | J, N09b |

### `input`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| input | `dialect` | yes | enum | "pydantic_v2_lax" / "strict" | How input is converted: strict or pydantic_v2_lax (the original framework's lax rules). | "strict" | J |
| input | `body` | yes | object | - | Input: description of the request body (media, required, extra, max_bytes). | {"media": "none", "required": false, "extra": "ignore", "... | S25, J |
| input | `fields` | yes | array | items: field | List of fields (input fields, output fields, event fields). | [{"in": "query", "name": "title", "type": "str", "require... | S03, S10, F41, N04 |

### `input.body`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| input.body | `media` | yes | enum | "none" / "json" / "multipart" / "bytes" | Body / output kind: none, json, multipart, bytes (input); json, sse, bytes, empty, details (output). | "none" | S21, S25 |
| input.body | `required` | yes | boolean | - | true when the field / body must be present. | false | S25, J |
| input.body | `extra` | yes | enum | "ignore" / "forbid" | Body: ignore or forbid unknown keys. | "ignore" | J |
| input.body | `max_bytes` | yes | integer | minimum=0 | Body: largest body size in bytes (0 for media none). | 0 | S25 |

### `gate`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate | `key` | yes | ref | local_key | Local name used for cross references. Idempotency: the input reference carrying the key. | "g1" | J, S03, F50 |

### `gate[login]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[login] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | "g1" | J, S03, F50 |
| gate[login] | `kind` | yes | const | "login" | Gate kind; fixed by the shape named in the heading. | "login" | S01, S02, S04 |
| gate[login] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | ["session"] | J |
| gate[login] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[panel|role]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[panel\|role] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[panel\|role] | `kind` | yes | enum | "panel" / "role" | Gate kind; fixed by the shape named in the heading. | "panel" | S01, S02, S04 |
| gate[panel\|role] | `roles` | yes | array | minItems=1; items: string | Role gate: roles that pass (list). | minItems=1 | J |
| gate[panel\|role] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[panel\|role] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[admin_tier]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[admin_tier] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[admin_tier] | `kind` | yes | const | "admin_tier" | Gate kind; fixed by the shape named in the heading. | "admin_tier" | S01, S02, S04 |
| gate[admin_tier] | `min` | yes | integer | minimum=1 | Input number: smallest allowed value. | minimum=1 | J, N04 |
| gate[admin_tier] | `exec_read` | yes | boolean | - | admin_tier gate: true when read operations are also gated. | - | J |
| gate[admin_tier] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[admin_tier] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[lv]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[lv] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[lv] | `kind` | yes | const | "lv" | Gate kind; fixed by the shape named in the heading. | "lv" | S01, S02, S04 |
| gate[lv] | `min` | yes | integer | minimum=1 | Input number: smallest allowed value. | minimum=1 | J, N04 |
| gate[lv] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[lv] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[entitlement|entitlement_view]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[entitlement\|entitlement_view] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[entitlement\|entitlement_view] | `kind` | yes | enum | "entitlement" / "entitlement_view" | Gate kind; fixed by the shape named in the heading. | "entitlement" | S01, S02, S04 |
| gate[entitlement\|entitlement_view] | `subject` | yes | string | - | Entitlement gate: the subject that must be entitled. | - | J |
| gate[entitlement\|entitlement_view] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[entitlement\|entitlement_view] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[claim]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[claim] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[claim] | `kind` | yes | const | "claim" | Gate kind; fixed by the shape named in the heading. | "claim" | S01, S02, S04 |
| gate[claim] | `claim` | yes | string | - | Claim gate: name of the claim the caller must hold. | - | J |
| gate[claim] | `or_admin_tier` | yes | integer\|null | minimum=1 | Claim gate: an admin tier that passes without the claim (null = none). | minimum=1 | J |
| gate[claim] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[claim] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[operator]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[operator] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[operator] | `kind` | yes | const | "operator" | Gate kind; fixed by the shape named in the heading. | "operator" | S01, S02, S04 |
| gate[operator] | `steps` | yes | array | - | Operator gate: list of steps (panel / scope / roles+mode). | - | S05 |
| gate[operator] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[operator] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[operator].steps[]#0`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[operator].steps[]#0 | `panel` | yes | array | minItems=1; items: string | Operator gate step: list of panels. | minItems=1 | S05 |

### `gate[operator].steps[]#1`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[operator].steps[]#1 | `scope` | yes | ref | input_ref | Statement scope: none / tenant / tenant_user / shared / target_tenant / credential / fleet_ids. Job ticket gate: tenant_user / tenant / fleet. | input_ref | S12, S13, S33, N08a |

### `gate[operator].steps[]#2`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[operator].steps[]#2 | `roles` | yes | array | minItems=1; items: string | Role gate: roles that pass (list). | minItems=1 | J |
| gate[operator].steps[]#2 | `mode` | yes | enum | "expand" / "raw" | Idempotency mode. Steps of an operator gate: expand / raw. | "expand" | S24 |

### `gate[public]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[public] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[public] | `kind` | yes | const | "public" | Gate kind; fixed by the shape named in the heading. | "public" | S01, S02, S04 |
| gate[public] | `rate_per_min` | yes | integer | minimum=1 | Public gate: allowed requests per minute. | minimum=1 | J |
| gate[public] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[public] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[credential]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[credential] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[credential] | `kind` | yes | const | "credential" | Gate kind; fixed by the shape named in the heading. | "credential" | S01, S02, S04 |
| gate[credential] | `scheme` | yes | enum | "api_key" / "scim" / "device" / "bridge" / "audit_export" / "oauth_client" / "signed_link" / "webhook_signature" | Credential gate: scheme (api_key, scim, device, bridge ...). | "api_key" | J |
| gate[credential] | `scopes` | yes | array | items: string | Credential gate: list of scopes. | items: string | J |
| gate[credential] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[credential] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[job_ticket]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[job_ticket] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[job_ticket] | `kind` | yes | const | "job_ticket" | Gate kind; fixed by the shape named in the heading. | "job_ticket" | S01, S02, S04 |
| gate[job_ticket] | `scope` | yes | enum | "tenant_user" / "tenant" / "fleet" | Statement scope: none / tenant / tenant_user / shared / target_tenant / credential / fleet_ids. Job ticket gate: tenant_user / tenant / fleet. | "tenant_user" | S12, S13, S33, N08a |
| gate[job_ticket] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[job_ticket] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `gate[other]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| gate[other] | `key` | yes | any | - | Local name used for cross references. Idempotency: the input reference carrying the key. | - | J, S03, F50 |
| gate[other] | `kind` | yes | const | "other" | Gate kind; fixed by the shape named in the heading. | "other" | S01, S02, S04 |
| gate[other] | `name` | yes | string | minLength=1 | Field / argument / event / output field name. | minLength=1 | S03, F41 |
| gate[other] | `from` | yes | array | items: string | Where the gate was read from in the original (list of strings, e.g. session). | items: string | J |
| gate[other] | `change` | yes | enum | "same" / "stricter" / "looser" / "unknown" | How the gate compares with the original behaviour: same / stricter / looser / unknown. | "same" | J |

### `text`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| text | `s` | yes | string | - | Text: the message string. | "note not found" | S29, F40 |
| text | `n` | yes | integer | minimum=0; maximum=9 | Text: id number of the message. | 0 | J |

### `audit`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| audit | `category` | yes | string | - | Audit category word written into the audit row (fixed in the statement). | "notes" | S18 |
| audit | `action` | yes | string | - | Audit action word written into the audit row (fixed in the statement). | "create" | S18 |
| audit | `origin` | yes | enum | "orig" / "added" | Where the contract came from (relation copy/split, ledger id, handler, file). | "added" | J |

### `arg_src[#0]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg_src[#0] | `input` | yes | ref | input_ref | Input description: dialect, body, fields. (arg_src: input reference such as query.title.) | "query.title" | S10, S25, F41 |

### `arg_src[#1]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg_src[#1] | `expr` | yes | ref | expr_ref | Name of an expression of this contract (c.<name> = a common expression). | "c.ctx" | S06 |
| arg_src[#1] | `arg` | yes | ref | local_key | (arg_src) name of the argument of another expression whose value is reused. | local_key | S06 |

### `arg_src[#2]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg_src[#2] | `expr` | yes | ref | expr_ref | Name of an expression of this contract (c.<name> = a common expression). | "c.ctx" | S06 |
| arg_src[#2] | `col` | yes | ref | local_key | Name of one column of the expression's result. | local_key | S07 |

### `arg_src[#3]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg_src[#3] | `ticket` | yes | enum | "user" / "tenant" | (arg_src) value from the caller's ticket: user or tenant. | "tenant" | S06 |

### `arg_src[#4]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg_src[#4] | `const` | yes | string | - | (arg_src) a fixed string value. | - | J |

### `arg_src[#5]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg_src[#5] | `mouth` | yes | const | true | (arg_src) true = the value is made by the mouth (request id, ip, status ...). | true | S11, N12x |

### `arg_src[#6]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg_src[#6] | `null` | yes | const | true | (arg_src) true = pass null; write exactly {"null": true}. | true | S34 |

### `arg`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| arg | `name` | yes | ref | local_key | Field / argument / event / output field name. | "tenant" | S03, F41 |
| arg | `use` | yes | enum | "key" / "value" | Argument use: key (addresses a row) or value. | "key" | S11 |
| arg | `src` | yes | ref | arg_src | Where an argument value comes from: input, expr+arg, expr+col, ticket, const, mouth, null. | {"ticket": "tenant"} | S06, S07, S10, S11, F22 |

### `after_item[#0]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| after_item[#0] | `expr` | yes | ref | expr_ref | Name of an expression of this contract (c.<name> = a common expression). | "c.ctx" | S06 |
| after_item[#0] | `rows` | yes | boolean | - | after item: true = the earlier expression must have returned or written a row. | true | F24 |

### `after_item[#1]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| after_item[#1] | `expr` | yes | ref | expr_ref | Name of an expression of this contract (c.<name> = a common expression). | "c.ctx" | S06 |
| after_item[#1] | `col` | yes | ref | local_key | Name of one column of the expression's result. | local_key | S07 |
| after_item[#1] | `eq` | yes | string | - | after item: column value the earlier expression's row must equal. | - | S07 |

### `expr`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| expr | `key` | yes | ref | local_key | Local name used for cross references. Idempotency: the input reference carrying the key. | "list_notes" | J, S03, F50 |
| expr | `slot` | yes | integer | minimum=1; maximum=29 | Position of the expression in this contract (1, 2, ...); with expr_base it gives the number. | 1 | F02 |
| expr | `tx` | yes | integer | minimum=0; maximum=99 | Transaction number. Always 1 (one transaction per request). | 1 | S30 |
| expr | `rw` | yes | enum | "r" / "w" / "a" | r = read, w = write, a = audit write. | "r" | S14, S18 |
| expr | `scope` | yes | enum | "none" / "tenant" / "tenant_user" / "shared" / "target_tenant" / "credential" / "fleet_ids" | Statement scope: none / tenant / tenant_user / shared / target_tenant / credential / fleet_ids. Job ticket gate: tenant_user / tenant / fleet. | "tenant" | S12, S13, S33, N08a |
| expr | `guards` | yes | array | items: string | Guard layers of the statement (row = row-level policy). | ["row"] | J |
| expr | `reads` | yes | array | items: table | Tables the statement reads (schema.table). | ["app.notes"] | S16, R2_read_owner |
| expr | `writes` | yes | array | items: table | Tables the statement writes (schema.table). The owner block of each must allow the write. | ["app.notes"] | S14, S16, R2_write_owner |
| expr | `args` | yes | array | items: arg | Arguments of the expression, in the order the statement reads them ($1 is the JSON array of all arguments, 0-based). | [{"name": "tenant", "use": "key", "src": {"ticket": "tena... | S06, S07, S10, S11, F21, F22 |
| expr | `cols` | yes | array | minItems=1; items: local_key | Names of the columns the expression returns. | ["id", "title"] | S07, F23 |
| expr | `after` | yes | array | items: after_item | Expressions that must already have been called (all of them) before this one. rows=true: the earlier one must have returned or written a row. | [{"expr": "c.ctx", "rows": true}] | S06, S08, S09, F24 |
| expr | `after_any` | yes | array | items: after_item | Like after, but any one of the listed expressions is enough. | items: after_item | S06, S08 |
| expr | `max_calls` | yes | integer | minimum=1 | Largest number of calls of the expression in one request. | 1 | F25 |
| expr | `max_rows` | yes | integer | minimum=1 | Largest number of rows the expression may return or write. | 100 | J |
| expr | `audit_need` | yes | array | items: audit_ref | Audit kinds that must be written in the same transaction when this write succeeds. | ["note_created"] | S20, F35, N05 |
| expr | `audit_emit` | yes | array | items: audit_ref | Audit kinds this expression writes (audit expressions only, rw = a). | ["note_created"] | S18, S20 |
| expr | `audit_col` | no | ref | local_key | Column of the audit expression that carries the target row id. | local_key | S07 |
| expr | `sql` | yes | array | items: string | The statement text (list of strings). $1 = JSON array of args, 0-based. tenant condition bled.tenant() is required for tenant scope. | ["select n.id::text as id, n.title from app.notes n where... | S13-S18, N08a |
| expr | `note` | no | string | - | Free text for people. Not checked. | - | - |
| expr | `col_types` | yes | array | minItems=1; items: text / int / float / num / bool / ts / date / json | Type of each column, same order as cols (text int float num bool ts date json). | ["text", "text"] | F23 |
| expr | `enforces` | yes | array | items: local_key | Gate keys whose condition is enforced inside the statement itself. | ["g2"] | S32, N13 |

### `branch`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| branch | `key` | yes | ref | local_key | Local name used for cross references. Idempotency: the input reference carrying the key. | "gate_g1" | J, S03, F50 |
| branch | `by` | yes | enum | "ok" / "gate" / "input" / "state" / "unbuilt" | Kind of branch: ok / gate / input / state / unbuilt. | "gate" | J, S20, F31 |
| branch | `gate` | no | ref | local_key | Branch: key of the gate this branch is the refusal of. Operator step: see steps. | "g1" | F30, F31, F32 |
| branch | `in` | no | array | minItems=1; items: path / query / header / body / job | Input field: where it comes from (path/query/header/body/job). Branch: list of input places it covers. after: n/a. | ["query"] | S03, S10, F41 |
| branch | `phase` | no | enum | "head" / "stream" | Branch of a stream: head or stream. | "head" | J |
| branch | `status` | no | integer | minimum=200; maximum=599 | HTTP status of the branch (success: one code). | 200 | S31, F48 |
| branch | `code` | no | string\|null | - | Error code string of the branch (null for success). | "E_VALIDATION" | J, F40 |
| branch | `text` | no | oneOf | - | Branch: text reference (c.<common text> or a key of texts). Top-level texts item: see s / n. | "c.t_validation" | S29, F40 |
| branch | `result` | no | enum | "done" / "retry" / "dead" / "more" | Job branch result: done / retry / dead / more. | "done" | J |
| branch | `audit` | yes | oneOf | - | Name of the audit kind the branch leaves (null = none). | "note_created" | S20, F35, N05 |
| branch | `out` | no | oneOf | - | Branch: key of the output (outputs) the branch returns. | "ok" | J |
| branch | `must` | yes | array | items: expr_ref | Branch: expressions the path of this branch must call (always). | ["c.ctx"] | F34, F35 |
| branch | `may` | yes | array | items: expr_ref | Branch: expressions the path of this branch may call. | ["c.audit_auth"] | F34, F35 |
| branch | `built` | yes | boolean | - | true when the flow builds this branch; false = not built yet (the contract still states it). | true | F05, J |
| branch | `note` | no | string | - | Free text for people. Not checked. | - | - |
| branch | `effect` | no | const | "none" | Branch: the only value is none = a success that writes nothing (no write expression, no audit). | "none" | S20, F35, N05 |

### `output`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| output | `media` | yes | enum | "json" / "sse" / "bytes" / "empty" / "details" | Body / output kind: none, json, multipart, bytes (input); json, sse, bytes, empty, details (output). | "json" | S21, S25 |
| output | `open` | yes | boolean | - | Output: true when extra keys may appear. | false | J |
| output | `fields` | yes | array | items: out_field | List of fields (input fields, output fields, event fields). | [{"name": "items", "type": "list", "nullable": false}] | S03, S10, F41, N04 |
| output | `headers` | no | object | - | Output: response headers (name -> value). | - | J |
| output | `events` | no | array | minItems=1; items: object | sse output: event names and their fields (required exactly for media sse). | minItems=1 | S21 |

### `output.events[]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| output.events[] | `name` | yes | string | - | Field / argument / event / output field name. | "items" | S03, F41 |
| output.events[] | `repeat` | yes | enum | "one" / "opt" / "many" | Event field: how often the event occurs (one / opt / many). | "one" | J |
| output.events[] | `fields` | yes | array | items: out_field | List of fields (input fields, output fields, event fields). | [{"name": "items", "type": "list", "nullable": false}] | S03, S10, F41, N04 |

### `egress`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| egress | `key` | yes | ref | local_key | Local name used for cross references. Idempotency: the input reference carrying the key. | "mail" | J, S03, F50 |
| egress | `dest` | yes | string | - | Egress destination: id of an outside party in the correlation figure. | "d.mail_gateway" | R3_dest_listed, F37 |
| egress | `data` | no | array | uniqueItems; items: string | Egress: the kinds of data this operation sends to the party. `parties.allowed_data` of the world contract has to equal the union over the operations that send to that party. Left out: read as sending nothing. | ["title"] | D1_pair |
| egress | `class` | yes | enum | "llm" / "mail" / "file_store" / "ws_push" / "http_out" / "ext_saas" / "aws_other" / "speech" / "push" | Egress class of the outside party (mail, llm, file_store ...). | "mail" | J |
| egress | `via` | yes | enum | "outbox" / "net" | Egress: outbox (queued in the same transaction) or net (direct). | "outbox" | F37 |
| egress | `expr` | yes | oneOf | - | Expression that queues the call (outbox). | "queue_mail" | S06 |
| egress | `after_tx` | yes | integer\|null | minimum=0; maximum=99 | Transaction number after which an egress may run (null = no ordering). | minimum=0 | J |
| egress | `timeout_ms` | yes | integer | minimum=1 | Egress: time limit in milliseconds. | 5000 | J |
| egress | `max_req_bytes` | yes | integer | minimum=0 | Egress: largest request size. | 4096 | J |
| egress | `max_resp_bytes` | yes | integer | minimum=0 | Egress: largest response size. | 0 | J |
| egress | `note` | no | string | - | Free text for people. Not checked. | - | - |
| egress | `send` | yes | enum | "none" / "json" / "form" / "bytes" | Egress: how the request is encoded (none / json / form / bytes). | "json" | J |
| egress | `recv` | yes | enum | "none" / "whole" / "stream" | Egress: how the reply is read (none / whole / stream). | "none" | J |

### `enqueue`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| enqueue | `job` | yes | string | - | Enqueue: id of the job (task id of the dependency figure). | "job_00000000b1" | S23, R4_job_listed |
| enqueue | `expr` | yes | ref | expr_ref | Expression that inserts the job. | "enqueue_send" | S06 |
| enqueue | `max` | yes | integer | minimum=1 | Input number: largest allowed value. | 1 | J, N04 |

### `idempotency[na|none]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| idempotency[na\|none] | `mode` | yes | enum | "na" / "none" | Idempotency mode. Steps of an operator gate: expand / raw. | "na" | S24 |

### `idempotency[natural]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| idempotency[natural] | `mode` | yes | const | "natural" | Idempotency mode. Steps of an operator gate: expand / raw. | "natural" | S24 |
| idempotency[natural] | `repeat_branch` | yes | ref | local_key | Idempotency: branch used when the same request is repeated. | "ok" | J |

### `idempotency[key]`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| idempotency[key] | `mode` | yes | const | "key" | Idempotency mode. Steps of an operator gate: expand / raw. | "key" | S24 |
| idempotency[key] | `key` | yes | ref | input_ref | Local name used for cross references. Idempotency: the input reference carrying the key. | "header.idempotency-key" | J, S03, F50 |
| idempotency[key] | `ttl_s` | yes | integer | minimum=1 | Idempotency key: how long a key is remembered, seconds. | 86400 | J |
| idempotency[key] | `repeat_branch` | yes | ref | local_key | Idempotency: branch used when the same request is repeated. | "ok" | J |
| idempotency[key] | `conflict_branch` | no | ref | local_key | Idempotency key mode: branch used when the same key comes with a different request. | "conflict" | J |

### `limits`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| limits | `time_ms` | yes | integer | minimum=1 | Time limit per request in milliseconds. | 4000 | J |
| limits | `mem_kb` | yes | integer | minimum=1 | Memory limit of the mouth, KiB. | 256 | J |
| limits | `req_bytes` | yes | integer | minimum=0 | Largest request size in bytes. | 8192 | J |
| limits | `resp_bytes` | yes | integer | minimum=0 | Largest response size in bytes. | 262144 | J |
| limits | `db_calls` | yes | integer | minimum=0 | Upper limit of database calls per request. | 16 | F25, J |
| limits | `stream_ms` | no | integer | minimum=1 | Optional limit of a stream in milliseconds. | minimum=1 | J |

### `filled`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| filled | `input` | yes | ref | filler | Input description: dialect, body, fields. (arg_src: input reference such as query.title.) | "machine" | S10, S25, F41 |
| filled | `gates` | yes | ref | filler | The gates (who may call). Exactly one identity gate is required. | "machine" | S04, S05, S12, F31-F33 |
| filled | `exprs` | yes | ref | filler | The statements (expressions) the operation may run. The mouth never writes SQL; it calls these by number. | "machine" | S06-S18, S30, S32, F20-F26 |
| filled | `branches` | yes | ref | filler | Every ending of the operation (gate refusals, input errors, success...). | "machine" | S20, S29, S31, F11, F30, F31 |
| filled | `outputs` | yes | ref | filler | Map of response shapes (name -> media, open, fields). | "machine" | S21, J |
| filled | `effects` | yes | ref | filler | (filled) who filled the effects part (expressions, egress, enqueues). | "machine" | J |
| filled | `limits` | yes | ref | filler | Resource limits per request (time, memory, bytes, DB calls). | "default" | J |

### `accept`

<!-- ref:contract_field -->
| where | field | required | type | values / limits | meaning | example | checks |
|---|---|---|---|---|---|---|---|
| accept | `run` | yes | string | minLength=1 | Accept record: id of the accepted run. | minLength=1 | J |
| accept | `rev` | yes | integer | minimum=1 | Revision of the contract (integer, 1 or more). Accept records may not be newer. | minimum=1 | S27 |
| accept | `body_sha256` | yes | string | - | Accept record: SHA-256 of the contract body that was accepted. | - | J |
| accept | `mouth_sha256` | yes | string | - | Accept record: SHA-256 of the binary that was accepted. | - | J |
| accept | `verdict` | yes | enum | "pass" / "fail" | Accept record: pass or fail. | "pass" | J |
| accept | `built` | yes | integer | minimum=0 | true when the flow builds this branch; false = not built yet (the contract still states it). | minimum=0 | F05, J |
| accept | `known` | yes | integer | minimum=0 | Accept record: number of branches known at that time. | minimum=0 | J |

## Common expressions and texts (`c.<name>`)

A contract points to the shared table `bled/contract/common.json` with the prefix `c.` (for example `c.ctx`, `c.audit_auth`, `c.t_validation`). The table is neutral and meant to be edited for your own base.

<!-- ref:common_expr -->
| expression | rw | scope | number |
|---|---|---|---|
| `c.ctx` | r | tenant_user | 10 |
| `c.audit_auth` | a | none | 11 |
| `c.audit_perm` | a | tenant_user | 12 |

<!-- ref:common_text -->
| text | meaning |
|---|---|
| `c.t_unauth` | not signed in |
| `c.t_role` | role not allowed |
| `c.t_validation` | input is invalid |
| `c.t_internal` | internal error |
| `c.t_not_implemented` | not implemented |

<!-- ref:common_audit -->
| audit kind | meaning |
|---|---|
| `c.unauth` | written when a caller is not signed in |
| `c.permission_denied` | written when a gate refuses |

## Expression numbers

Each expression gets a number: `expr_base + slot - 1` (`slot` counts from 1 in the order of `exprs`). With `expr_base: 10000`, slot 1 is 10000 and slot 2 is 10001. The mouth calls expressions by number only. The number table is the file `<id>.exprno.json` that `emit` writes: `{"insert_note": 10000, "audit_note_create": 10001}`. Common expressions have their own numbers (below 100). `conform`, `chain build` and `dev up` read this file; do not edit it by hand. If `expr_base` is `null`, `emit` takes the default numbering.

## Statement text

`sql` is a list of strings. Arguments reach the statement as one JSON array `$1` (zero-based, in the order of `args`): `$1->>1` is the second argument. For a tenant-scoped expression the statement must contain `bled.tenant()` (S13, N08a); the caller's id is `bled.ticket_user()`. The tables in `reads` / `writes` must be exactly the tables of the statement (S16). An audit expression (`rw: a`) writes the audit table, fixes `category` and `action` in the statement, and takes them as its first two arguments.

## Which fields a flow check compares

`flow check` compares the flow with: `exprs` (key, kind r/w/a, number of args, source of each arg, `cols` / `col_types`, `after`, `max_calls`, `audit_need`), `gates`, `branches` (`must` / `may`), `texts`, `input.fields` and `parts`. A condition inside the flow (for example the `404` condition of a delete) is **not** in the contract; flipping it is not seen by `flow check` (a known limit, see `docs/quickstart.md`); `conform` sees it only against an older binary.

## Wiring that the schema does not show

The schema checks shapes. These rules between fields are what first-time writers got stuck on; each row names the rule that fails and where it first shows. (Role gate: the numbers are in `reference_errors`; the sample is `examples/tickets`, built by the readable generator `examples/tickets/gen.py`.)

<!-- ref:wiring -->
| topic | what to write | rules that fail | first shown by |
|---|---|---|---|
| roles of a write expression | every expression with `rw` w has `roles`: the roles that may call it, taken from the roles of the role gate (an operation without a role gate lists every role of the application). Leaving it out is refused; there is no default. The list must equal the roles of the role gates the expression enforces (`S36`); in an operation without a role gate it must equal every role the operation contracts name (`D2_roles`, checked across the operations). The roles named in a statement (`bled.has_role(array[...])`) must equal the roles of the contract's role gates (`S37`). These are checked when a contract is checked, when the store is built and again before sealing, so a change made in one place and not the others gets no seal. The emitter writes a check before each call from this list (403 when the ticket has none of the roles; a ticket whose `roles` is not a list has no role), whatever the flow says. Read and audit expressions may leave `roles` out. | S35, S36, S37, D2_roles | contract check; whole-figure check |
| a business limit (longest title, largest amount) | a range on the input field: `min`, `max`, `min_len`, `max_len`, `enum`. The refusal (422) is written into the mouth from the contract; the flow does not test the limit, and a flow that calls an expression between reading an input and the `check` step cannot be emitted. A contract has no separate list of numbers. | - | emit |
| text in a contract | no string and no key contains a control character (line break, tab, NUL) or starts or ends with white space, and a pattern has to match the whole string. This is the rule as of now (so a line of SQL cannot be indented). | J | contract check |
| types of body fields | `int` takes integers only, `float` takes integers and decimals, `bool` takes true and false. A JSON `true` is not a number. | 422 from the mouth | running the mouth |
| role gate | gate `{"key": "g2", "kind": "role", "roles": [..]}`; an expression `authz_facts` (`rw` r, one column `g2`, statement `select bled.has_role(array['agent','admin'])::text as g2`); in every expression the gate protects: `after` = `[{"expr": "authz_facts", "rows": true}]`, `enforces` = `["g2"]`, and the statement ends with `and bled.gate_ok('g2')`; the branch `gate_g2` has `audit` `c.permission_denied` and `must` = `["c.ctx", "authz_facts", "c.audit_perm"]`. The flow side is in `reference_flow` (steps `authz` and `gate`). | S32, S17, F31, F32, F33, F34, F45 | contract check, flow check |
| an argument taken from a column of another expression | `{"expr": "get_loan", "col": "book_id"}`: the expression `get_loan` must also be in this expression's `after` (or `after_any`). | S08 | contract check |
| an optional input that is absent | An input field with `required: false` that was not sent reaches the expression as the fixed string U+0001 followed by `N` (the mark `\u0001N`), not as JSON null (seen with `bled run --calls`). Write the statement so that this string means absent. A null that you pass on purpose is written `{"null": true}` (S34). The check of such a statement against a real database is not done. | S34 | bled run --calls |
| the number of rows of every write | When an operation has more than one write, the audit call in the flow must carry the row count of every write, not only the last (each as an item of the audit dictionary): rule N02x. `flow check` and `conform` pass; only `chain build` shows it. | N02x, N02a, N02b | chain build |
| a branch that answers 403 | The frame writes `c.audit_perm` whenever the status is 403, so the branch that ends with 403 lists `c.audit_perm` in its `must` (or `may`). A refusal that depends on a row (for example the owner of the row) cannot be a flow step: put the condition in the statement (rule N06c). | F34, N06c, N06a | flow check, chain build |
| length of a body field | `min_len` / `max_len` of a body field: the flow must test them (after `check`, one `if` per bound, see `reference_flow`), and `parts` lists `lib.bi.len`. `min`, `max`, `enum` and `pattern` of a body field are not built yet: `emit` stops with `cannot emit` (exit 2). | N04, N04p | chain build |

## Renaming an expression: what to change together

An expression key is used in several places. Change all of them in one go, then run `contract check`, `flow check`, `emit` again. A copied operation (`Start from a neighbour`) usually needs this.

<!-- ref:rename_table -->
| where | file | rules that fail if it is missed | note |
|---|---|---|---|
| `exprs[].key` | contract | S06, S29 | the new key |
| `exprs[].after[].expr`, `after_any[].expr`, `args[].src.expr` | contract | S06, S08 | includes the audit expression's `after` (it names the write expression) |
| `branches[].must`, `branches[].may` | contract | F34, F24 | each branch that calls it |
| `egress[].expr`, `enqueues[].expr` | contract | S22, S23 | if the expression queues a call or a job |
| the expression key in `rows`, `write`, `audit`, `authz.expr`, `gate.via` | flow | F20, F26 | the same key |
| `<id>.exprno.json` | made by `emit` | - | do not edit by hand; run `emit` again |

## How the numbers are checked


