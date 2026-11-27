# Decompile: flow -> readable Python -> flow

The flow file is the source of truth of an operation. `bled.decompile` gives a second way to read
and edit it: it writes the flow as plain Python, lets a person edit that Python, and turns the edit
back into a flow. The edited flow then goes through the same chain as any other flow (emit, admit,
seal). Nothing in this tool can make a binary run that the chain has not admitted.

## Commands

```
python -m bled.decompile to-python examples/notes/op_0000000a03.flow.json -o a03.py
python -m bled.decompile to-flow a03.py --like examples/notes/op_0000000a03.flow.json -o a03.flow.json
python -m bled.decompile run a03.py --contract examples/notes/op_0000000a03.contract.json --db returns.json
```

- Exit code 2 is an input that cannot be read (one line: file, what is wrong, how to fix, a smallest example); 1 is a refusal of the text or flow.
- `to-python <flow file> [-o x.py]` writes the Python view. One step is one statement.
- `to-flow <x.py> --like <original flow file> [-o flow file]` reads the edited Python back.
  `--like` supplies what a Python statement cannot carry (the header keys of the flow file).
  A statement that has no flow counterpart is refused with its line number and the reason
  (exit code 1); nothing is guessed.
- `run <x.py> --contract <contract> [--db <fake returns>] [--req <request>]` runs the Python view and
  prints the status, the body and the list of expression calls. The request and the fake
  returns have the form described at the top of `bled/runref.py`. No database is started.
  **`run` does not execute the Python text, and does not interpret the flow either.** It reads `x.py` with `ast` as
  data and turns the accepted forms into a flow (the same path as `to-flow`). Then the emitter (`bled.emit`) writes that
  flow as a binary, and the reference runtime (`bled.refvm`) runs the binary: the same path as the binary that is sealed.
  There is one meaning of a flow, in the emitter and the shared library; `run` has no second copy of it (no limits, input
  checks, method table or row check of its own). A form that the emitter cannot write yet is refused with its line
  (exit code 1): `line 3: this form cannot be made into a binary yet, so it is not run ...`; nothing of it is run by another
  means. Text that is not in the form of the view (`import`, `lambda`, a comprehension, `().__class__`, a call of `open`) is
  refused by `to-flow`'s reading, with its line. The package contains no `exec`, `eval` or `compile`, and a test scans its source
  for them. When the binary stops with no answer (for example its heap of 80 KiB is used up) the output has status 0, an empty
  body and `stop`.

## The fake database file (`--db`)

`run` starts no database: what each expression of the contract returns is given in a JSON file, one entry per expression
key of **this** contract (the keys are in `exprs[].key` of the contract file):

```
echo '{"list_notes": {"status": 0, "cols": ["", "[{\"id\":\"1\",\"title\":\"hello\"}]"]}}' > db.json
python -m bled.decompile run a01.py --contract examples/notes/op_0000000a01.contract.json --db db.json --req req.json
```

| expression | `status` | `cols` |
|---|---|---|
| a read (`db.rows`) | 0 | `["", "<a JSON list of rows>"]`; every row has exactly the columns the contract declares for the expression (`cols` of the expression), or the binary answers 500 |
| a write (`db.write`) | 0 | `["", "<the number of rows it changed>"]`, for example `["", "1"]` |
| an authorization (`flow.authz`) | 0 | `["", "true", ...]`: one `true` or `false` for each gate named in the step |
| an audit, an outbox or a queue entry | 0 | `["", "1"]` |
| any expression, to see the failure | not 0 | the binary answers 500 |

`cols[0]` is the gate mark (empty = pass). An expression that is not in the file returns no rows (a read) or 0 rows changed
(a write). The login context is a signed-in admin when the file has no `ctx` entry. `examples/notes/dev.db.json` is a
different thing: it holds the entries of all the sample operations at once, so `run` refuses it for one operation
(`the fake returns name 'insert_note', ... which this contract does not have`): keep only the entries of the contract you run.
A file that is missing, empty, not JSON or not of this form is refused in one line with the file, what is wrong and a smallest
example (exit code 2); the same holds for the contract, the request file and the Python file. No input makes a traceback.

## What the Python view looks like

```python
def main():
    flow.authz(expr='authz_facts', gates=['g2'])
    flow.gate(gate='g2')
    user = flow.ctx()
    note_id = flow.input('path.id')
    flow.check(branches=['input_path'])
    r = db.write('delete_note', [user.tenant_id, note_id])
    if (r.rowcount == 0):
        flow.fail(branch='not_found', msg=['text'], det=None)
    db.audit('audit_note_delete', ['success', 'note', note_id, {'rowcount': r.rowcount}])
    flow.end(branch='ok', v=r)
```

| Python | flow |
|---|---|
| `name = expression` | `set` |
| `x[key] = expression` | `setitem` |
| `if ...: / else:` | `if` |
| `for name in expression:` | `for` |
| `name = flow.input('query.title')` | `in` |
| `name = flow.body(['title'])` | `body` |
| `flow.authz(...)`, `flow.gate(...)`, `flow.check(...)`, `flow.fail(...)`, `flow.end(...)` | the step of the same name |
| `db.rows(key, [args], [types])`, `db.write`, `db.audit`, `db.outbox`, `db.enqueue` | the expression call of the same name |
| `flow.ctx()` | the context of the signed-in user |
| `a.b`, `a[b]`, `[..]`, `{..}`, comparisons, `and` / `or` / `not`, `len(x)` | the matching expression |

Anything else (`while`, `lambda`, `import`, a call of an unknown `db.` kind, a top-level statement)
is refused by `to-flow`.

## Keys that Python cannot show

A step can have keys that have no Python form (for example a `marker` that a tool added). They travel
in the code, as a wrapper around the one statement they belong to:

```python
    with flow.keys({'marker': 'reviewed'}):
        note_id = flow.input('path.id')
```

The wrapper is part of the statement: delete the statement and the key goes with it, move the statement
and the key moves, add a statement and it has no key. There is no position that a key is glued to, and
no comment carries anything, so `ast.unparse`, a formatter or a tool that drops comments keeps the keys.
The keys of `main` or of a procedure are its first statement, `flow.keys({...})`.
Refused with the line: a `with` that is not `flow.keys` around exactly one statement, `flow.keys` anywhere
but first in a def, a wrapper around a statement that cannot carry keys (`flow.end(...)`: there a key is an
argument), a key that the statement already says, and a leftover `# flow-keys:` comment (the first form of
this tool; it is no longer read, because a comment can be lost without a trace). A key that JSON cannot
hold (NaN, infinity) makes `to-python` refuse.

## Names

Python reads an identifier through NFKC, so a full-width `a` is the name `a`. A flow name that NFKC would
change is never written as an identifier (the step is kept as `flow.raw_step(...)`, which keeps the
spelling), and `to-flow` refuses a name that NFKC would change, with the line:
`line 3: the name 'a' (full-width) is changed by NFKC to 'a' ...`. Look-alike letters that NFKC leaves
alone (for example a Cyrillic `a`) are different names, as they are in Python.

## The round trip is checked every time

- `to-python` reads the text it wrote back with the `to-flow` code and compares the flow with the original
  (`1`, `1.0` and `true` count as different). If they differ, nothing is written and the refusal says
  where (`flow/main/steps/6/cond/1: '==' became '!='`).
- `to-flow` writes the flow it got as Python again and reads it again. If that is not the same flow,
  nothing is written and the refusal says where.

## After an edit

1. `to-flow` gives the edited flow.
2. `bled flow check`, `bled emit` and `bled chain build` treat it like any flow. An edit that the
   contract does not allow (an expression that is not declared, a refusal code that differs, a value
   that is set and never read) is refused there.
3. The edited flow together with the old binary is refused by the chain: the binary must be byte for
   byte what the emitter gives for the flow.

## What is checked (tests/test_decompile.py)

- Every operation of the published examples goes flow -> Python -> flow and comes back the same.
- The Python view, run by `bled.decompile.runtime` (which is the emitter and the reference runtime), gives the same status,
  body and expression calls as the sealed binary, for inputs made from the contract; a form with no binary is refused
  with its line.
- Edits brought back are admitted by the chain and run like the edited Python; edits against the
  contract are refused; an edited flow with the original binary is refused.
- Versions of the rules with one fault each are caught by these checks.
- The source of the package is scanned: no `exec`, `eval`, `compile`, `__import__`, process or loader. `run` refuses
  text that tries to escape (`().__class__`, `import`, `open`) and nothing of it runs.
- A key on a step travels with its statement (delete, insert, move) and survives `ast.unparse`; a name that
  NFKC would change is never merged with another name.
- Flows with a role condition, `notin`, a `numbers` entry of the contract and body fields with `min`, `max`
  and `enum` go flow -> Python -> flow unchanged and run like the binary.
- `to-python` refuses a version of the rules with one fault each (it names the place that differs).

## Not implemented yet

- `run` refuses what the emitter cannot write yet. Of the 64 forms the view can say (`to-flow` reads them), the emitter writes
  23 and refuses 41: method calls (all 14: `lower strip split replace startswith endswith count removesuffix get items pop clear
  setdefault append`), `and` / `or` / `not` / a conditional expression as a value, a comparison as a value (the emitter writes it
  only as the condition of an `if`), `commit`, calls of the procedures of the flow (`fns.name(...)`), a builtin other than
  `len`, a float or a list as a constant, `try`, `return`, an `if` on `is` / `is not` or on a value that is not a comparison,
  and `for a, b in ...` (the emitter stops with a TypeError, which `run` reports as the same refusal). Cause: `run` has no second
  implementation of the flow any more. Line to close it: the emitter learns the form (the methods that the shared library already has
  first), and the view runs it at once.
- A refusal names the line of the outermost statement that holds the form (a `for` that holds a method call is named by the
  `for`). Line to close it: the emitter's error carries the step path.
- Header keys of the flow file (everything outside `main` and `procs`) come from `--like`, not from the
  Python text. Line to close it: none needed while the flow file stays the source of truth.
- Key order inside a step is not kept when a key travels in `flow.keys` (the keys come back after the Python
  keys); two flows that differ only in the order of keys are the same flow for every check here.
