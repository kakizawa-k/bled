# Reference: exit codes and error numbers

## Exit codes

<!-- ref:exit_code -->
| code | where | meaning | what to do |
|---|---|---|---|
| 0 | every command | ok | - |
| 1 | every command | does not match / a check failed | read the lines printed before it; look each rule up below |
| 2 | every command | cannot read the input (missing file, bad JSON, wrong form), or `emit` cannot build the flow (`cannot emit: ...`) | check the path and the file |
| 31 | `seal verify` (printed), `runtime build` (refusal) | no seal, or the seal has the wrong shape | run `seal sign` on the store |
| 33 | `seal verify` (printed), `runtime build` | the SHA-256 of the bundle (`BUNDLE.bin`) or of the library differs from the seal | the bundle was changed after sealing: rebuild with `chain build`, seal again |
| 34 | `seal verify` (printed), `runtime build` | the signature does not match the public key | use the public key of the key pair that signed |
| 35 | `seal verify` (printed), `runtime build` | the seal version is older than the floor | seal again with `--version` at least the floor |
| 36 | `seal verify` (printed; checked by `bled.seal.seal.verify_store`) | a file of the store changed, vanished or was added after sealing, or the manifest is missing / unreadable | build the store again and seal again; do not edit a sealed store |

`seal verify` prints the number in parentheses (`ok (0)`, `... (33)`) and the process exit status is 0 or 1; the number is the code `runtime build` refuses with. `seal verify` covers the bundle (`BUNDLE.bin`) and the library hash, the signature and the version; it covers every file of the store: a file changed, added or removed after sealing, or a missing or unreadable manifest, gives 36 (the reason line is printed in Japanese). The reasons of `not sealed: ...` (`seal sign`) and of `cannot emit` for a condition are Japanese by default too; the contract, flow, figure-rule and conform lines are English unless `BLED_LANG=ja`.

## Rule numbers of the checks

Letters: `J` = contract shape (schema); `S` = contract meaning; `F` = flow against the contract; `N` = flow against the intended behaviour (the "inherit" check, `chain build` stage `inherit`); `conform` = binary against contract and flow. A line looks like `NG F20 main[3]: <English heading> | <detail> [fix: ...]`. The fix column is the text the tool prints in `[fix: ...]` (English).

<!-- ref:check_code -->
| number | meaning | how to fix (as printed by the tool) |
|---|---|---|
| `J` | contract does not match the schema | edit the file at the path shown so that it has the shape the message names |
| `S01` | contract kind and trigger type do not fit | make the contract's kind and trigger type a pair that exists (an http trigger for read and write, a job trigger for a job) |
| `S02` | an http operation cannot carry job fields | remove the job fields from this http operation, or make it a job operation |
| `S03` | duplicate input field | rename or delete one of the two input fields with the same name |
| `S04` | there must be exactly one identity gate | give the operation exactly one gate of the identity kind (login or similar) |
| `S05` | operator gate scope step is invalid | fix the scope step of the operator gate so that it names an existing step |
| `S06` | an argument refers to an expression that does not exist | name an expression that exists in `exprs`, or add that expression to the contract |
| `S07` | an argument refers to a column that does not exist | name a column that the expression returns, or add the column to `cols` |
| `S08` | argument source expression is not declared in after / after_any | add the source expression to `after` or `after_any` of this expression |
| `S09` | an expression lists itself as required before it | remove the expression's own key from its `after` list |
| `S10` | an argument refers to an input field that does not exist | name an input field declared in `input.fields` (or the path / query), or declare the field |
| `S11` | a row-addressing argument of a write or audit expression is left to the mouth | pass the row id from the input (src input), not a value left to the mouth |
| `S12` | scope is not allowed for this identity gate | remove `scope` from the expression, or use an identity gate that allows it |
| `S13` | scope marker is missing from the statement (or the scope is wrong for it) | put the scope marker into the statement, or correct the declared scope |
| `S14` | a read expression writes | make the expression a write, or remove the write from its statement |
| `S15` | statement is empty or has a wrong head | start the statement with select, insert, update, delete or with, and do not leave it empty |
| `S16` | declared tables and the tables in the statement differ | make `reads` and `writes` list exactly the tables the statement touches |
| `S17` | declared authorization part is missing from the statement | add the declared authorization condition to the statement, or remove the declaration |
| `S18` | audit kind is not fixed in the statement (or a read expression has audit fields) | write the audit kind into the statement as fixed values, and give audit fields only to audit expressions |
| `S20` | success branch of a write that needs an audit must name the audit | name the audit of the write in the success branch, or declare `effect: none` |
| `S21` | events must be given exactly for sse outputs | give `events` for sse outputs and for no other output |
| `S22` | no expression that enqueues to the outbox | add an expression that enqueues to the outbox, or remove the egress entry |
| `S23` | no expression that enqueues the job | add an expression that enqueues the job, or remove the enqueue entry |
| `S24` | idempotency mode does not fit the operation kind | set `idempotency.mode` to `na` for a read and to a real mode for a write |
| `S25` | no-body input has required or max_bytes set | for a no-body input remove `required` and `max_bytes` |
| `S26` | an unknown marker points nowhere | remove the unknown marker or point it at something that exists |
| `S27` | acceptance revision is newer than the contract revision | lower the `accept` revisions to the contract's `rev`, or raise the contract's `rev` |
| `S29` | a text is not used by any branch | use the text in a branch or remove it from `texts` |
| `S30` | read and write operations are one transaction per request (tx must be 1) | set `tx` to 1 on every expression |
| `S31` | success branch status must be a single code | give the success branch one status code |
| `S32` | gate enforcement is inconsistent between the contract and the statement | make the gate's enforcement the same in the contract and in the statement |
| `S33` | target-tenant expression has no row-addressing argument from the scope input field | add the row-addressing argument that comes from the scope input field |
| `S34` | pass null as {"null": true} | write a null argument as {"null": true} |
| `S35` | a write expression does not say which roles may call it | write in the expression's roles the roles that may call it, taken from the roles of the role gate |
| `S36` | a write expression's roles differ from the roles of the role gates it enforces | make the expression's roles the roles of the role gates it enforces; to let fewer roles make one write, add a narrower role gate and enforce it |
| `S37` | the roles named in an expression's statement differ from the contract's role gates | name in bled.has_role(array[...]) exactly the roles of the contract's role gates |
| `S38` | a read expression's select names differ from its cols | make the names of the select list (as ...) and cols the same, in the same order; give every computed column a name with as |
| `S39` | a gate branch's audit differs from the audit the frame writes | write in the gate branch's audit the deny audit of that gate kind in the common table (login: c.unauth, role: c.permission_denied) |
| `S40` | the expression numbers differ from expr_base + slot - 1 | run `bled emit` again so that the expression numbers come from expr_base and slot, and give expr_base an integer |
| `F01` | unknown items remain | settle every item in `unknown` of the flow and empty the list |
| `F02` | expression number band is not assigned | assign the expression number band for this operation |
| `F03` | block is not decided | decide the open block in the flow |
| `F04` | gate merge behaviour is unconfirmed | confirm how the gates merge and record it in the flow |
| `F05` | an untranslated branch remains | translate the remaining branch into flow steps |
| `F10` | unreachable step | remove the unreachable step or make a path reach it |
| `F11` | a path ends without end or fail | end the path with an `end` or `fail` step |
| `F12` | a value is used before it is defined | set the value before the step that uses it |
| `F20` | the flow calls an expression that is not in the contract (or with the wrong kind) | call only expressions listed in the contract, with the right kind |
| `F21` | wrong number of arguments for an expression | pass as many arguments as the contract expression declares |
| `F22` | argument source differs between contract and flow | pass the value the contract names as the argument's source |
| `F23` | column type count differs from the expression's columns | make the column types in the flow match the expression's columns |
| `F24` | an expression is called before the one it requires | call the required expression first |
| `F25` | expression called more often than max_calls | call the expression no more often than its `max_calls` |
| `F26` | the flow never calls a contract expression | call the contract's expression in the flow, or remove it from the contract |
| `F30` | the flow refers to a gate or branch that is not in the contract | use a gate or branch that the contract declares, or declare it there |
| `F31` | a contract gate branch has no gate step in the flow | add a gate step for the contract's gate branch to the flow |
| `F32` | an expression is called before its gate | move the gate step before the first expression call |
| `F33` | a path succeeds without passing a gate | make every path that succeeds pass its gate first |
| `F34` | an expression after an untranslated branch is not listed in must / may | list the expression in `must` or `may` of the branch |
| `F35` | a write was called but a success path does not call the audit expression | call the audit expression on every success path after the write |
| `F36` | the flow uses a part the contract does not declare | declare the part in the contract, or stop using it in the flow |
| `F37` | the flow uses an outbox destination the contract does not declare | declare the destination or job in the contract, or remove it from the flow |
| `F38` | an authorization step depends on an input value | authorize from the ticket, not from an input value |
| `F40` | fail message and contract text do not fit | make the fail message equal the contract's text for that branch |
| `F41` | input field is not in the contract | declare the input field in the contract, or stop reading it in the flow |
| `F43` | call of a procedure that is not in the flow | define the procedure in the flow, or remove the call |
| `F44` | step is only allowed at the top of main | move the step to the top of `main` |
| `F45` | authz / gate step is misplaced or incomplete | put the complete authz / gate step at the top of `main` |
| `F46` | break / continue outside a loop | move break / continue inside a loop |
| `F47` | reraise outside a catch | move reraise inside a catch |
| `F48` | success status must be a single code | give the success ending one status code |
| `F50` | duplicate declaration id | give each declaration its own id |
| `F51` | the success end's value differs from the contract's output shape | return from the success end a dict with constant keys (or the write result) that has exactly the fields of the output (open: true allows more), with the same types |
| `F52` | a column read from a row is not in that expression's cols | read only the columns in the expression's cols, or add the column to the select list and to cols |
| `F53` | a write result is read by a name other than rowcount | read rowcount from the result of a write expression |
| `N01a` | an audit failure is swallowed | do not swallow the audit failure: let it fail the request |
| `N01b` | a failure is swallowed and the flow goes on | do not swallow the failure: let the flow end in its failure branch |
| `N02a` | a row-addressed write result is not checked before a success audit | check the write's row count before writing the success audit |
| `N02b` | write row count is missing from the success audit | carry the write's row count into the success audit |
| `N02x` | write row count cannot be carried to the audit | carry the write's row count into the audit (use a value the flow can pass on) |
| `N02c` | write result is not checked and the not-found ending is unclear | check the write's result and end with the not-found branch when no row changed |
| `N03` | success audit is written before the gate | write the success audit after the gate, not before |
| `N04` | the flow does not check the input range the contract states | check the input range that the contract states, in the flow |
| `N04p` | the flow cannot check the pattern the contract states | state the pattern in a form the flow can check, or drop the pattern |
| `N05` | a path wrote but succeeds without an audit | write an audit on every path that wrote |
| `N06a` | authorization check inside the flow instead of a gate | move the authorization check into a gate |
| `N06c` | row-dependent authorization check inside the flow | move the row-dependent authorization into the statement |
| `N06b` | a gate is declared but never refuses in the flow | make the flow refuse when the gate says no, or remove the gate |
| `N07` | an input value changes the target of an authorization check | take the authorization target from the ticket, not from an input value |
| `N08a` | tenant boundary is missing from the statement | add the tenant condition bled.tenant() to the statement |
| `N08b` | tenant boundary is compared inside the mouth | remove the tenant comparison from the mouth and rely on the statement |
| `N08c` | tenant boundary is compared inside the mouth (cannot be removed mechanically) | remove the tenant comparison from the mouth by hand |
| `N09a` | a step always ends in a 500 | remove the step that always ends in a 500 |
| `N09b` | a path reads a null column and ends in a 500 | handle the null column before using it |
| `N10a` | unreachable step | remove the unreachable step |
| `N10b` | a procedure is never called | call the procedure or delete it |
| `N10c` | a value is set but never read | read the value or stop setting it |
| `N10d` | a text is not used | use the text or remove it |
| `N11` | a commit marker in the middle of the flow | remove the commit marker from the middle of the flow |
| `N12` | audit target id is not a row id | audit a row id, not another value |
| `N12x` | write argument is a value made by the mouth | pass the write argument from the input or the ticket, not from a value the mouth made |
| `N16` | an empty if (a branch may have been dropped in translation) | fill the empty if with its steps, or remove it |
| `N13` | gate and the statement's authorization condition disagree | make the gate and the statement's authorization condition say the same |
| `N15` | row owner is checked only in the mouth | check the row owner in the statement, not only in the mouth |
| `N15x` | row owner is checked only in the mouth (cannot be fixed mechanically) | check the row owner in the statement by hand |
| `conform` | mouth binary does not match the contract and flow | run `bled emit` again for this contract and flow; if it still fails, the contract or the flow changed after the mouth was built |

Info lines (`I..`) are not failures: `I07`, `I12`, `I36` (a part is declared but the flow does not use it), `I41`, `I43`.

## Whole-figure rules

See `reference_figures` (rules `R1_exists` ... `R4_limit`: the table `fig_rule`). The rule name is the number: `R2_write_owner` is what people call "R2". Count: 22.

## Shape errors of the four figures

<!-- ref:fig_form_code -->
| number | meaning | how to fix |
|---|---|---|
| `E01` | figure is missing, or the form / figure marker is wrong | give all four files (org, relation, correlation, dependency) with form bled-whole/2 and the right figure name |
| `E02` | unknown element type | use only the element types of the table in reference_figures |
| `E03` | element has no id, or its keys fields are wrong | give an id string and exactly the keys the type needs |
| `E04` | duplicate id within one element type | make ids unique |
| `E05` | fields object missing or a field is missing | give every field of the element type |
| `E06` | unknown field | remove the field |
| `E07` | a field is not of the form {v, src} | write every field as {src, v, ...} |
| `E08` | src value is not one of the allowed ones | use a src value from form.src_values |
| `E09` | rule name missing, or candidate marker wrong | give rule for declared / inferred; cand true only for inferred |
| `E10` | an empty field has the wrong shape | write {src: empty, v: null, why: <allowed reason>} |
| `E11` | wrong type of a value | give the type the field declares |
| `E12` | reference to an element that does not exist | point to an existing id |
| `E13` | loop in parent / child blocks | break the loop in parent |
| `E14` | the operation is in a block that is not a leaf | put the op in a leaf block |
| `E15` | element is missing from the figure it must exist in | add the element to the other figure |
| `E16` | a key that must not be present | remove the key |
| `E17` | a set is not well formed (duplicates, order) or too small | sort the list, remove duplicates, meet the minimum |
| `E18` | a singleton element is missing or repeated | keep exactly one |
| `E19` | a keys reference points to nothing | point from / to at existing blocks |
| `E20` | the record of who stamped it is missing | give by for src stamped |
| `E21` | a singleton element has a fixed id and this one has another | use the id the form fixes for that element |
| `E22` | the id of an element is not the one its keys give | make the id from the keys: the name; `from->to` for a link; `METHOD path` for an operation |
| `E23` | a value in keys is not a non-empty string | write every key value as a non-empty string |
| `E24` | the org figure does not have exactly one root (a block without a parent) | give every block but one a parent |
| `D1_pair` | the contracts (the operation contracts and the world contract) and the figures do not say the same for the named element and field | decide which side is right and change the other; the line gives the value and the place on the text side and the value in the figure |
| `D2_roles` | an operation without a role gate lets every role in, but one of its write expressions allows fewer roles than all the roles the operation contracts name | give the write expression all of those roles, or add a role gate to the operation and make the expression enforce it |

## Stages of the bundle (`chain build`)

<!-- ref:chain_stage -->
| stage | what it runs |
|---|---|
| `contract` | contract check (J, S) |
| `flow` | flow check (F) |
| `inherit` | flow against intended behaviour (N) |
| `conform` | binary against contract and flow |
| `audit_flow` | audit written on every success path, in the flow |
| `audit_mouth` | the same in the binary |
| `gates` | gate steps of the binary against the contract |
| `allow` | the allow table made from the contract's expressions |
| `whole` | whole figures (once for the whole set) |

A stage state is `ok`, `ng`, `unmodeled` (the check cannot read it: not admitted), `error` (the check crashed: not admitted) or `absent` (whole only: `whole figures absent` when `--figures` is not given). A mouth that fails a stage is listed under `rejected`; the line for it names the stage. A rejected mouth is not in the store.

## Messages of `conform`

<!-- ref:conform_msg -->
| message starts with | meaning | fix |
|---|---|---|
| `paths exist only in the binary / only in the contract and flow` | the mouth has a path the contract and flow do not (or the other way round) | build the mouth again with `emit` from the current contract and flow |
| `param ...` (numbers only) | an input type or limit differs (for example `path.id` str vs int) | emit again |
| `the number of called procedures differs` | the binary calls a different number of library procedures | emit again with the same library |
| `the mouth compares a route string ...` | the route check of the mouth does not match the contract route | emit again |
| `cannot read: ...` | an input file could not be read; often a name not in the contract | run `flow check` first |
