# Building the Bled shared procedures

[日本語](library.ja.md) · [Usage](../README.md) · [Editable definitions](../library/shared.blib)

```powershell
.\bin\bledc.exe lib check library\shared.blib
.\bin\bledc.exe lib plan library\shared.blib
.\bin\bledc.exe lib build library\shared.blib --out shared.blex
```

`plan` reports call order, retained and discarded definitions, dependencies and the fingerprint. `build` creates a new file and a sibling with `.names.json` appended. `lib --out shared.blex` uses embedded definitions. Supply a nonempty JSON array of unique names such as `["begin","route"]` with `--roots roots.json` to select a different dependency closure. The diagnostic command `lib assemble FILE.blexasm --out NEW.blex` also accepts the low-level migration format.

To use revised definitions for an entire application, edit `library/shared.blib` in a copy of the distribution and [rebuild with `--data-dir .`](../README.md). For a stand-alone executable edit `native/library/shared.blib` in the source tree and rebuild with CMake. Standalone `lib build` leaves the embedded definitions in existing tools and projects intact. A deliberate ABI or instruction change will trip the reference checks. Review the reasons before changing expectations. Nothing here signs or approves execution.

## Small example

```text
library 1
export twice 1 1

proc twice(x) -> 1
    return @plus(x, x)
end

proc plus(a, b) -> 1
    return add(a, b)
end
```

- Write one statement per UTF-8 line. Lines starting with `//` are comments. Start with `library ID`. Place any `stmt number arity`, `data name hexbytes` and `export name inputs outputs` declarations before the procedures. Data is aligned to four bytes.
- Arguments, locals and results are BLEX unsigned 32-bit words. Argument order sets local indexes. Add locals with `vars i total`. Assign with `total = add(total, i)`.
- `@name(a, b)` calls a procedure. `ld32.8(p)` has a fixed offset. `&k0` is the address of named data. `vs.12` is twelve bytes beyond shared data. Use `label next`, `goto next`, `when next condition` and `unless next condition` for local control flow. Follow `return` with the declared number of comma-separated results.
- For stack transfers use `keep`, `dup`, `swap`, `drop` and `^` for an existing stack value. Use `^` only before pushing any new values in the statement. The compiler rejects unused results, inconsistent stack depths at joins and unreachable instructions.

## Link order

The editable source contains 169 definitions converted once from five registration groups in Bled. Every build checks all definitions and rejects recursive calls. Callers precede callees. Declaration order breaks ties when several procedures become available together. The default 72 roots retain 143 procedures. The first label at an offset supplies the original ABI name, which may be a trailing label of the preceding procedure. In the default table, zero-based index 88 is `ap_jval_X2` while the definition is called `fail`.

Limits are 1 MiB of source, 400 definitions, 160 retained procedures, 32 locals per procedure, eight inputs and eight outputs per call, 64 KiB of code and 16 KiB of constants. Applications built from contracts and flows always use the embedded definitions.

## Structured procedures

The standard `shared.blib` contains 121 `fn` definitions and 48 `proc` definitions. Both forms use the same procedure table and can call each other. A `fn` here uses BLEX 32-bit words. Tool functions such as `fn main(args)` run in a separate environment with file access.

```text
library 18
export invoice 3 3

fn invoice(price, quantity, rate) -> 3
    vars subtotal tax
    subtotal = price * quantity;
    tax = (subtotal * rate) / 100;
    return subtotal, tax, subtotal + tax;
end
```

```powershell
.\bin\bledc.exe lib run tests\invoice.blib invoice 120 3 10
.\bin\bledc.exe lib run tests\invoice.blib invoice --cases tests\invoice.cases.json
.\bin\bledc.exe lib run tests\invoice.blib triangular 10
.\bin\bledc.exe lib abi
.\bin\bledc.exe lib listing --out shared.json
```

The first `values` array is `[360,36,396]`. Overflow wraps to 32 bits and division truncates. This is an arithmetic example and makes no claims about real tax rules. Next, run three fixtures with expected results and sum 1 through 10. `lib abi` lists constants, shared offsets and expression templates. `lib listing` checks every definition and exports JSON with pre-link instructions, local indices, call names, data and order. Jump destinations are instruction positions relative to the start of each function.

- Between `fn` and `end`, declare any locals first with `vars a b`. They start at zero. Statements include `if condition { … } else { … }`, `while condition { … }`, `break;`, `continue;`, assignment to multiple names and returns. An `if` expression requires two arms and evaluates only the selected one. `&&` and `||` short-circuit and return the selected operand. `and_then(a,b,c)` and `or_else(a,b,c)` can handle several operands.
- Normal arithmetic, comparisons and bit operations are unsigned. Use `lts`, `les`, `gts` and `ges` for signed comparisons. `V(EXC)` and `setV(EXC, value)` access shared variables. `S("k0")` and `SL("k0")` refer to the start and unpadded length of `data k0`. The templates listed by `lib abi` substitute expressions and may evaluate them more than once. Assign the result to a local first when it must be evaluated only once.
- `lib run` links the selected function and its callees, then builds a checked BLEX adapter. Procedures that use requests, responses, DB calls or external calls are excluded. Every invocation starts with a fresh 128 KiB region and read-only constants. Fuel defaults to 1 million instructions with an upper limit of 30 million. `--cases` supports up to 4,096 invocations and 30 million instructions in total. Each row has an `args` input array, an optional `want` output array and an expected `stop` code that defaults to 0. Counts include adapter instructions. Single runs exit with 3 on a VM stop. Stop code 101 means exhausted fuel, 102 means an out-of-bounds access, 106 means zero division and 111 means a write to read-only data.

[Instruction selection](../src/runtime_values.bled) · [Control flow](../src/runtime_functions.bled) · [Runner](../src/runtime_run.bled) · [Example](../tests/invoice.blib)
