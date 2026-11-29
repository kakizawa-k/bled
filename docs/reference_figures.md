# Reference: the four whole figures and adding an operation

The four figures (`org.json`, `relation.json`, `correlation.json`, `dependency.json`, form `bled-whole/2`) describe the whole service. `figures check` and the whole-figure stage of `chain build` test every contract against them. Each figure is `{"form": "bled-whole/2", "figure": <name>, "elements": [...]}`. Every field of an element is `{"src": ..., "v": ..., "rule": ...}`.

## Element types and fields

<!-- ref:fig_element -->
| figure | element type | keys | fields | meaning |
|---|---|---|---|---|
| `correlation` | `party` | `name` | `allowed_data` | an outside party (id = the `dest` of an egress) and the data it may receive |
| `correlation` | `screen` | `route`, `root` | `calls` | a screen route and the operations it calls |
| `correlation` | `table` | `name` | `pii` | a table and whether it holds personal data (`pii`) |
| `dependency` | `limits` | `name` | `max_chain_len`, `no_cycle` | one element: `max_chain_len`, `no_cycle` of job chains |
| `dependency` | `op_dep` | `method`, `path` | `recheck` | operations to re-check after an operation |
| `dependency` | `same_group` | `name` | `members` | operations that must change together (at least 2) |
| `dependency` | `task` | `name` | `calls` | a job; `calls` = the jobs it enqueues (id = the `job` of an enqueue) |
| `dependency` | `timer` | `name` | `calls`, `order`, `spec` | a clock-started job, `order`, `spec` |
| `org` | `block` | `name` | `owner`, `parent`, `purpose` | a unit of ownership (tree via `parent`); contracts live in leaf blocks |
| `org` | `job` | `name` | `block` | a background job and its block |
| `org` | `op` | `method`, `path` | `block` | an operation: keys `method` and `path`, field `block`. It must exist for every contract (R1_op_listed) and name the same block as the contract (R1_consistent) |
| `relation` | `link` | `from`, `to` | `link_name`, `read_allowed`, `write_allowed` | permission of block `from` to use tables of block `to`: `read_allowed`, `write_allowed`, `link_name` |
| `relation` | `table` | `name` | `owner_block` | a table and the block that owns it (`owner_block`) |

### Fields

<!-- ref:fig_field -->
| element | field | type (`ref` / `refs` point to an element) | points to | minimum size |
|---|---|---|---|---|
| `correlation.party` | `allowed_data` | list | - | - |
| `correlation.screen` | `calls` | refs | org.op | - |
| `correlation.table` | `pii` | bool | - | - |
| `dependency.limits` | `max_chain_len` | int | - | - |
| `dependency.limits` | `no_cycle` | any | - | - |
| `dependency.op_dep` | `recheck` | refs | org.op | - |
| `dependency.same_group` | `members` | refs | org.op | 2 |
| `dependency.task` | `calls` | refs | dependency.task | - |
| `dependency.timer` | `calls` | refs | dependency.task | - |
| `dependency.timer` | `order` | int | - | - |
| `dependency.timer` | `spec` | obj | - | - |
| `org.block` | `owner` | text | - | - |
| `org.block` | `parent` | ref | org.block | - |
| `org.block` | `purpose` | obj | - | - |
| `org.job` | `block` | ref | org.block | - |
| `org.op` | `block` | ref | org.block | - |
| `relation.link` | `link_name` | text | - | - |
| `relation.link` | `read_allowed` | bool | - | - |
| `relation.link` | `write_allowed` | bool | - | - |
| `relation.table` | `owner_block` | ref | org.block | - |

`src` is one of: `declared`, `inferred`, `stamped`, `empty`. `declared` and `inferred` need a `rule`; `inferred` also needs `cand: true`; `stamped` needs `by`; `empty` is `{"src": "empty", "v": null, "why": <one of `script`, `stamp`, `nodata`>}`.

## What the checks look at

There are three layers. First the shape of the four files (codes E01-E24, `reference_errors`). Last the pair check: the part of the figures that the contracts say is made again from the operation contracts and the world contract and has to equal the placed figures (`NG <figure>:<element> D1_pair ...`; see the section "The contracts and the figures are one pair"). In between, the rules below, applied to each contract (`figures check` prints `NG <contract id> <rule>: <text>`; `chain build` prints only `whole figures ng` for a rule failure, so run `figures check` to see the reason).

<!-- ref:fig_rule -->
| rule | what it checks | message example | how to fix |
|---|---|---|---|
| `R1_exists` | The contract's block is in the org figure | block is not in the org figure: X | add a block element to org.json |
| `R1_leaf` | The block is a leaf (has no child block) | block is not a leaf: X | put the contract in a leaf block |
| `R1_consistent` | If the org figure lists the operation, it names the same block | org figure puts the operation in block A, the contract says block B | make org op.block and contract block equal |
| `R2_unknown_table` | Every table an expression touches is in the relation figure | table is not in the relation figure: T | add a table element to relation.json |
| `R2_write_owner` | A write to another block's table needs a link with write_allowed | writes table T of owner block P from block B | add a link B->P with write_allowed true |
| `R2_write_link` | (mutation name for the link half of the write rule) | same as R2_write_owner | same as R2_write_owner |
| `R2_read_owner` | A read of another block's table needs a link with read_allowed or write_allowed | reads table T of owner block P from block B | add a link B->P with read_allowed true |
| `R2_read_link` | (mutation name for the link half of the read rule) | same as R2_read_owner | same as R2_read_owner |
| `R3_dest_listed` | Every egress destination is an outside party in the correlation figure | destination is not in the list of outside parties: D | add a party element with that id to correlation.json |
| `R4_job_listed` | Every enqueued job is a task in the dependency figure | job is not in the dependency figure: J | add a task element to dependency.json |
| `R4_edge_listed` | Each edge of a job chain is listed in the task's calls | chain edge is not in the dependency figure: A -> B | add B to the calls of task A |
| `R4_acyclic` | A job chain has no loop | the job chain has a loop: A -> B -> A | break the loop |
| `R4_limit` | A job chain is not longer than max_chain_len | chain exceeds the limit (N): M | shorten the chain or raise limits.max_chain_len |
| `R1_op_listed` | (set level) every contract's operation (method + path) is an op element of the org figure | contract entry is not in the org figure: GET /x | add the op element to org.json |
| `R1_op_has_contract` | (set level) every op of the org figure has a contract | an op of the org figure has no contract: GET /x | add the contract, or remove the op |
| `R2_table_used` | (set level) every table of the relation figure is used by some contract | a table of the relation figure is used by no contract: T | remove the table, or use it |
| `R2_link_used` | (set level) a link that allows read / write is used by some contract | a link that allows writing is used by no contract: A->B | remove the link or set the permission to false |
| `R3_party_used` | (set level) every outside party is called by some contract | an outside party is called by no contract: D | remove the party |
| `R4_task_used` | (set level) every task is enqueued by some contract (or reached from a timer) | a job of the dependency figure is enqueued by no contract: J | remove the task |
| `R4_no_cycle_off` | (set level) limits.no_cycle must be true | the dependency figure allows loops in job chains | set no_cycle to true |
| `R1_block_used` | (set level) every block of the org figure holds a contract or owns a table | no contract is in block B and it owns no table | remove the block, or put a contract or a table in it |
| `R2_own_write` | An expression must not write its own data to a table owned by another block | expression E writes its own data to table T, which block P owns (the contract is in block B) | move the write to the owner block, or put the table under the contract's block |

`R1`-`R4` are the four rules of the whole figures (org, relation, correlation, dependency); the names after the underscore are the single conditions. Two names (`R2_write_link`, `R2_read_link`) are the link half of the owner rules and are used by the mutation tests; the messages are the owner ones. These lines are English by default, with a `[fix: ...]` text; `BLED_LANG=ja` prints them in Japanese.

## Adding an operation: what to add to which figure

<!-- ref:fig_add -->
| you add... | org | relation | correlation | dependency |
|---|---|---|---|---|
| a new operation | an `op` element (method, path, block); required by R1_op_listed | - | - | - |
| a write to a table of another block | - | a `table` element if new; a `link` from your block to the owner with `write_allowed: true` | - | - |
| a read of a table of another block | - | a `link` with `read_allowed: true` | - | - |
| a call to an outside party | - | - | a `party` element whose id equals the contract `egress[].dest` | - |
| a queued job | a `job` element (optional) | - | - | a `task` with the job id; `calls` lists the jobs it enqueues; mind `limits.max_chain_len` |
| a new block (a new leaf) | a `block` element with `parent` | `table` elements it owns | - | - |

## Worked example: an eighth operation

Goal: `GET /notes/search?q=...` returns the notes of the tenant whose title contains `q`. It is the list operation (`op_0000000a01`) plus one query field. Work in a copy of `examples/notes` (here `notes8`; the file names below are relative to it). Every step below was run as written.

1. Copy the closest operation: `op_0000000a01.contract.json` -> `op_0000000a07.contract.json` and `op_0000000a01.flow.json` -> `op_0000000a07.flow.json`. In the contract set `id` to `op_0000000a07`, `title` to `GET /notes/search`, `trigger.path` to `/notes/search`, `origin.ledger_id` to `op:GET /notes/search`. In the flow set `contract` to `op_0000000a07`.

2. Contract: replace `input.fields` with

<!-- example:op8_input -->
```json
[
 {
  "in": "query",
  "name": "q",
  "type": "str",
  "required": true,
  "nullable": false,
  "min_len": 1,
  "max_len": 100
 }
]
```

3. Contract: replace `exprs` with this one expression (the key changed, a second argument takes `query.q`, the statement filters on it):

<!-- example:op8_expr -->
```json
[
 {
  "key": "search_notes",
  "slot": 1,
  "tx": 1,
  "rw": "r",
  "scope": "tenant",
  "guards": [
   "row"
  ],
  "enforces": [],
  "reads": [
   "app.notes"
  ],
  "writes": [],
  "args": [
   {
    "name": "tenant",
    "use": "key",
    "src": {
     "ticket": "tenant"
    }
   },
   {
    "name": "q",
    "use": "value",
    "src": {
     "input": "query.q"
    }
   }
  ],
  "cols": [
   "id",
   "title"
  ],
  "col_types": [
   "text",
   "text"
  ],
  "after": [
   {
    "expr": "c.ctx",
    "rows": true
   }
  ],
  "after_any": [],
  "max_calls": 1,
  "max_rows": 100,
  "audit_need": [],
  "audit_emit": [],
  "sql": [
   "select n.id::text as id, n.title from app.notes n where n.tenant_id = bled.tenant() and n.title like '%' || $1->>1 || '%' order by n.id"
  ]
 }
]
```

4. Contract: replace `branches` with these three (the new `input_query` branch is what `check` ends with when `q` is missing or out of range; `ok` must call `search_notes`):

<!-- example:op8_branches -->
```json
[
 {
  "key": "gate_g1",
  "by": "gate",
  "gate": "g1",
  "audit": "c.unauth",
  "must": [
   "c.ctx"
  ],
  "may": [
   "c.audit_auth"
  ],
  "built": true
 },
 {
  "key": "input_query",
  "by": "input",
  "in": [
   "query"
  ],
  "status": 422,
  "code": "E_VALIDATION",
  "text": "c.t_validation",
  "audit": null,
  "must": [
   "c.ctx"
  ],
  "may": [],
  "built": true
 },
 {
  "key": "ok",
  "by": "ok",
  "status": 200,
  "code": null,
  "text": null,
  "audit": null,
  "out": "ok",
  "must": [
   "c.ctx",
   "search_notes"
  ],
  "may": [],
  "built": true
 }
]
```

5. Flow: replace `main.steps` with:

<!-- example:op8_steps -->
```json
[
 {
  "op": "set",
  "to": "user",
  "v": [
   "ctx"
  ]
 },
 {
  "op": "in",
  "field": "query.q",
  "to": "q"
 },
 {
  "op": "check",
  "branches": [
   "input_query"
  ]
 },
 {
  "op": "set",
  "to": "rows",
  "v": [
   "rows",
   "search_notes",
   [
    [
     "ga",
     [
      "l",
      "user"
     ],
     "tenant_id"
    ],
    [
     "l",
     "q"
    ]
   ],
   [
    "text",
    "text"
   ]
  ]
 },
 {
  "op": "end",
  "branch": "ok",
  "v": [
   "dict",
   [
    [
     [
      "c",
      "items"
     ],
     [
      "l",
      "rows"
     ]
    ]
   ]
  ]
 }
]
```

6. Whole figures: add this element to the `elements` of `figures/org.json` (the other three figures need nothing: the operation uses only the table `notes` of its own block):

<!-- example:op8_org -->
```json
{
 "type": "op",
 "id": "GET /notes/search",
 "keys": {
  "method": "GET",
  "path": "/notes/search"
 },
 "fields": {
  "block": {
   "src": "declared",
   "v": "notes",
   "rule": "sample"
  }
 }
}
```

7. Run the checks, the emitter, the comparison, the bundle and the seal:

<!-- run:op8 -->
```
python -m bled contract check op_0000000a07.contract.json
python -m bled flow check op_0000000a07.contract.json op_0000000a07.flow.json
python -m bled emit op_0000000a07.contract.json op_0000000a07.flow.json --out w
python -m bled conform op_0000000a07.contract.json op_0000000a07.flow.json w/op_0000000a07.mouth.blex --names w/lib.names.json --exprno w/op_0000000a07.exprno.json
python -m bled figures check --figures figures op_0000000a01.contract.json op_0000000a02.contract.json op_0000000a03.contract.json op_0000000a04.contract.json op_0000000a05.contract.json op_0000000a06.contract.json op_0000000a07.contract.json
python -m bled emit op_0000000a01.contract.json op_0000000a01.flow.json --out w
python -m bled emit op_0000000a02.contract.json op_0000000a02.flow.json --out w
python -m bled emit op_0000000a03.contract.json op_0000000a03.flow.json --out w
python -m bled emit op_0000000a04.contract.json op_0000000a04.flow.json --out w
python -m bled emit op_0000000a05.contract.json op_0000000a05.flow.json --out w
python -m bled emit op_0000000a06.contract.json op_0000000a06.flow.json --out w
cp op_0000000a0?.contract.json op_0000000a0?.flow.json w/
python -m bled lib build --out lib.blex
python -m bled chain build w --out store --figures figures --lib lib.blex
python -m bled seal keygen --out keys
python -m bled seal sign store --key keys/seal.priv
python -m bled seal verify store --pub keys/seal.pub
```

Expected last lines: `OK op_0000000a07`, `admitted 7, rejected 0, whole figures ok`, `OK sealed`, `ok (0)`. If a step fails, the message names the rule: look it up in `reference_errors`. Typical slips: a key of the flow not in the contract (F20), an input field read but not declared (F41), the branch `input_query` missing in the contract (F30), `parts` not listing a part the flow uses (F36).

## The contracts and the figures are one pair

The text side of a service is its operation contracts plus one world contract. The four figures say the same things as a picture. A bundle is built and sealed only when both sides say the same: `figures check`, the whole-figure stage of `chain build` and the sealing tool make the compared part of the four figures again from the contracts and require it to equal the placed figures. Neither side is the master of the other: when they differ, the tool names both, and a person decides which one is right.

**The world contract** holds what is true of the whole service and of no single operation. It is the file `world.json` in the figures directory (a provisional place), form `bled-world/1`. Without it the figure check does not pass, so nothing is sealed.

| section | fields of a row | where it shows in the figures |
|---|---|---|
| `blocks` | `name`, `parent`, `owner`, `purpose` | org: block |
| `tables` | `name`, `owner_block`, `pii` (only for a table that is in the correlation figure) | relation: table; correlation: table |
| `parties` | `name`, `allowed_data` | correlation: party |
| `limits` | `name`, `max_chain_len`, `no_cycle` | dependency: limits |
| `tasks` | `name`, `calls` | dependency: task |
| `timers` | `name`, `calls`, `order`, `spec` | dependency: timer |
| `jobs` | `name`, `block` | org: job |
| `screens`, `op_deps`, `same_groups` | the keys and the fields of the element | correlation: screen; dependency: op_dep, same_group |

A row has exactly these fields: a missing field, an unknown field and an unknown section are refused, and a section has one row per name. A value has one place: what the world contract holds is not written again in an operation contract.

**From the operation contracts** come the operations and their block (`trigger.method`, `trigger.path`, `block`), the tables that are used and the links between blocks with their read and write flags (`exprs[].reads` and `exprs[].writes`, together with `tables.owner_block`), and the data sent to an outside party (`egress[].data`). `parties.allowed_data` has to equal the union of `egress[].data` over the operations that send to that party. An `egress` entry without `data` is read as sending nothing.

**Compared:** the type, the id and the keys of every element, and the value `v` of every field (an empty field counts as null). **Not compared** (these are for readers): `rule` and `note` inside a field, the source tags `src` and `why`, and the field `link_name`. The order of the elements does not matter: figures are compared, and copied into the store, in a canonical order (by type and id), so two figures that differ only in the order of their elements are the same figure.

**Shape rules that go with this:** the id of an element is made from its keys (the name; `from->to` for a link; `METHOD path` for an operation: E22), every key value is a non-empty string (E23), and the org figure has exactly one block without a parent (E24).

A difference is printed as one line per element and field. It gives the value and the place on the text side, and the value in the figure:

```text
NG correlation:table notes D1_pair pii: the contracts say false (world contract: tables.pii); the figure says true
```

After editing the top-level `*.contract.json` files and `figures/world.json`, run `bled figures emit PROJECT` to create or update all four figures. Removing an element from the contracts removes it from the figures. Unchanged fields retain their annotations and provenance. Changed fields receive contract-derived provenance and keep their field-level `note`. The command validates the full set before writing.

## Known limits of the figure checks

Run `figures check` with all the contracts of the service: the set-level rules (`R1_op_listed` ... `R4_no_cycle_off`) then run too, and print `NG <subject> <rule> <text>` after the per-contract lines. Tested on the sample with the eighth operation: with the old `org.json` and all seven contracts, `figures check` prints `NG op_0000000a07 R1_op_listed ...` and exits 1. `chain build` prints only `whole figures ng` when a rule fails: run `figures check` for the line.
