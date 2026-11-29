# Which Python-view forms reach a running Bled binary?

On Windows x64 with CPython 3.12.13, all **64/64** fixtures read back as the same flow. The emitter produced **53** BLEX binaries. All **53** ran to the expected response in the reference VM. The public `bled emit` command wrote all **53** binaries, each byte-for-byte equal to the corresponding tested binary.

Measured on 2026-11-28 on a working tree based on public commit `9369965` with support for bare procedure returns in the CLI. The earlier counts of 23/64 and 52/64 were recorded before and after the emitter was extended. The original 64 inputs could not be located. This table defines a new, reproducible inventory. Its counts apply to the specific snippets and inputs below. The relationship between individual rows and the historical suite is unknown.

An independent re-run applied the fix and the fixtures to a clean export of `9369965` and reproduced every row. A separate branch test (seed `68427921`) loaded the file written by `bled emit`: the same procedure returned JSON `null` on its early return for input 32 and the integer 33 for input 33.

## Reproduce the table

From the repository root, using only Python's standard library:

```sh
python -X utf8 -B repro/decompile_forms.py --check-docs
python -X utf8 -B repro/decompile_forms.py --json
```

The first command reruns every row and checks both published tables. The second prints JSON with each case's expected value, verdicts and refusal messages. The full [fixtures](../repro/_decompile_forms.py) and [runner](../repro/decompile_forms.py) are included.

| Column | What a `yes` establishes |
|---|---|
| Read back | The public reader accepts the Python snippet with the sample flow header. Rendering that flow back into readable Python and reading it again preserves canonical JSON, including distinctions between booleans, integers and floats. No raw fallback was used. |
| Emit | The emitter writes a BLEX mouth from the recovered flow. |
| CLI | `bled emit` accepts the contract and flow and writes exactly the bytes in the Emit column. |
| Run | The reference VM verifies and executes the emitted bytes. It stops normally with HTTP 200, the expected typed JSON body and the expected database calls. |

`no` means the stage refused the case. A dash means there was no binary to run. Each case uses the sample `GET /notes` contract, declares the library parts it uses, and receives one fixed fake database row. The response contains both that row and the independently specified case result. The runner also checks the context call followed by one `list_notes` call for tenant `t1`. The scope is the compiler and reference VM; sealing, native execution and a real database are separate checks.

## Results by form

| # | Form ID | Python snippet in the probe | Read back | Emit | CLI | Run |
|---:|---|---|---|---|---|---|
| 1 | `const.none` | `value = None` | yes | yes | yes | yes |
| 2 | `const.bool` | `value = False` | yes | yes | yes | yes |
| 3 | `const.int` | `value = 17` | yes | yes | yes | yes |
| 4 | `const.text` | `value = 'notes'` | yes | yes | yes | yes |
| 5 | `const.float` | `value = 1.5` | yes | no | no | - |
| 6 | `const.list` | `value = flow.c([3, 1])` | yes | no | no | - |
| 7 | `local` | `x = 11`<br>`value = x` | yes | yes | yes | yes |
| 8 | `attribute` | `value = user.tenant_id` | yes | yes | yes | yes |
| 9 | `subscript` | `value = ['a', 'b'][1]` | yes | yes | yes | yes |
| 10 | `list` | `value = [2, 'x']` | yes | yes | yes | yes |
| 11 | `dict` | `value = {'n': 4}` | yes | yes | yes | yes |
| 12 | `setitem` | `value = {'n': 1}`<br>`value['n'] = 3` | yes | yes | yes | yes |
| 13 | `cmp.eq` | `value = 2 == 2` | yes | yes | yes | yes |
| 14 | `cmp.ne` | `value = 2 != 2` | yes | yes | yes | yes |
| 15 | `cmp.lt` | `value = 3 < 2` | yes | yes | yes | yes |
| 16 | `cmp.le` | `value = 3 <= 3` | yes | yes | yes | yes |
| 17 | `cmp.gt` | `value = 3 > 2` | yes | yes | yes | yes |
| 18 | `cmp.ge` | `value = 2 >= 3` | yes | yes | yes | yes |
| 19 | `cmp.in` | `value = 'a' in ['b', 'a']` | yes | yes | yes | yes |
| 20 | `cmp.not_in` | `value = 'a' not in ['a']` | yes | yes | yes | yes |
| 21 | `identity.none` | `value = user is None` | yes | yes | yes | yes |
| 22 | `identity.not_none` | `value = user is not None` | yes | yes | yes | yes |
| 23 | `identity.object` | `xs = [1]`<br>`value = xs is xs` | yes | no | no | - |
| 24 | `identity.not_object` | `xs = [1]`<br>`ys = [1]`<br>`value = xs is not ys` | yes | no | no | - |
| 25 | `bool.and` | `value = 'left' and 'right'` | yes | yes | yes | yes |
| 26 | `bool.or` | `value = '' or 'right'` | yes | yes | yes | yes |
| 27 | `bool.not` | `value = not (3 == 3)` | yes | yes | yes | yes |
| 28 | `conditional` | `value = 'yes' if 1 < 3 else 'no'` | yes | yes | yes | yes |
| 29 | `if.truthy` | `if [1]:`<br>`value = 'yes'`<br>`else:`<br>`value = 'no'` | yes | yes | yes | yes |
| 30 | `if.compare` | `if 3 < 2:`<br>`value = 'yes'`<br>`else:`<br>`value = 'no'` | yes | yes | yes | yes |
| 31 | `method.lower` | `value = 'Ab'.lower()` | yes | yes | yes | yes |
| 32 | `method.strip` | `value = ' ab '.strip()` | yes | yes | yes | yes |
| 33 | `method.split` | `value = 'a:b'.split(':')` | yes | yes | yes | yes |
| 34 | `method.replace` | `value = 'aba'.replace('a', 'x')` | yes | yes | yes | yes |
| 35 | `method.startswith` | `value = 'abc'.startswith('ab')` | yes | no | no | - |
| 36 | `method.endswith` | `value = 'abc'.endswith('bc')` | yes | yes | yes | yes |
| 37 | `method.count` | `value = 'ababa'.count('a')` | yes | yes | yes | yes |
| 38 | `method.removesuffix` | `value = 'abc'.removesuffix('bc')` | yes | yes | yes | yes |
| 39 | `method.get` | `value = {'a': 4}.get('a')` | yes | yes | yes | yes |
| 40 | `method.items_value` | `value = list({'a': 4}.items())` | yes | no | no | - |
| 41 | `method.pop` | `xs = [2, 7]`<br>`last = xs.pop()`<br>`value = [last, xs]` | yes | yes | yes | yes |
| 42 | `method.clear` | `xs = [2]`<br>`r = xs.clear()`<br>`value = [xs, r]` | yes | yes | yes | yes |
| 43 | `method.setdefault` | `d = {'a': 4}`<br>`x = d.setdefault('b', 7)`<br>`value = [x, d]` | yes | yes | yes | yes |
| 44 | `method.append` | `xs = [2]`<br>`r = xs.append(7)`<br>`value = [xs, r]` | yes | yes | yes | yes |
| 45 | `builtin.len` | `value = len(['a', 'b'])` | yes | yes | yes | yes |
| 46 | `builtin.int` | `value = int('17')` | yes | yes | yes | yes |
| 47 | `builtin.bool` | `value = bool('')` | yes | yes | yes | yes |
| 48 | `builtin.sorted` | `value = sorted([3, 1, 2])` | yes | yes | yes | yes |
| 49 | `builtin.sum` | `value = sum([2, 5])` | yes | yes | yes | yes |
| 50 | `builtin.sum_start` | `value = sum([2, 5], 4)` | yes | no | no | - |
| 51 | `for.name` | `value = 0`<br>`for x in [2, 7]:`<br>`value = x` | yes | yes | yes | yes |
| 52 | `for.items` | `value = []`<br>`for pair in {'a': 3}.items():`<br>`value = [pair[0], pair[1]]` | yes | yes | yes | yes |
| 53 | `for.unpack` | `value = 0`<br>`for a, b in [[2, 7]]:`<br>`value = b` | yes | no | no | - |
| 54 | `try.except` | `try:`<br>`value = {'a': 3}['missing']`<br>`except (KeyError,):`<br>`value = 'caught'` | yes | no | no | - |
| 55 | `main.return` | `return {'items': [rows, 7]}` | yes | no | no | - |
| 56 | `proc.call` | `value = fns.echo('ok')`<br>`def echo(x):`<br>`return x` | yes | yes | yes | yes |
| 57 | `proc.return_bare` | `value = fns.empty()`<br>`def empty():`<br>`return` | yes | yes | yes | yes |
| 58 | `commit` | `flow.commit()`<br>`value = 'after'` | yes | no | no | - |
| 59 | `ctx` | `value = flow.ctx().tenant_id` | yes | yes | yes | yes |
| 60 | `rows` | `value = db.rows('list_notes', [user.tenant_id], ['text', 'text'])` | yes | yes | yes | yes |
| 61 | `builtin.min` | `value = min([7, 2])` | yes | yes | yes | yes |
| 62 | `builtin.max` | `value = max([2, 7])` | yes | yes | yes | yes |
| 63 | `builtin.abs` | `value = abs(flow.c(-3))` | yes | yes | yes | yes |
| 64 | `builtin.all` | `value = all([True, False])` | yes | yes | yes | yes |

## Reading the boundaries

- **Procedure returns (56–57).** `bled emit` writes both the procedure returning a value and the procedure with a bare `return`. The latter returns JSON `null` to the caller. `main` still requires `flow.end` on its success path (55).
- **Eleven cases stop at the emitter.** They are the float and list constants (5–6), object identity with two non-null operands (23–24), `str.startswith` (35), consuming `dict.items()` as a value (40), `sum` with a start value (50), tuple unpacking in a loop target (53), `try` (54), `return` in `main` (55), and the explicit `flow.commit()` expression (58).
- **Context changes the result.** Building a list (10), identity tests against `None` (21–22), and iterating over `items()` with one loop variable (52) all run. Row 54 uses the reader's tuple spelling, `except (KeyError,):`. The shorter `except KeyError:` was separately tried and refused at readback.
