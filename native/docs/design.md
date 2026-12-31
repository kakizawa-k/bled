# Two inputs and the verification boundary

[日本語](design.ja.md) · [Usage](../README.md)

## Build operations

`project.bled` reads the source set in filename order. It checks for duplicate JSON keys, UTF-8, revisions, expression numbers, declarations, provenance, inputs, audits, permissions, SQL tokens and prohibited inherited shapes. `emit.bled`, `steps.bled` and `expressions.bled` generate operations. `library.bled` reads the [shared definitions](library.md) in `library/shared.blib`, checks arguments, control flow and dependencies, then links reachable procedures. It does not take Python macros as input.

`blex.bled` checks BLEX 3 structure, instruction boundaries, references and stack behavior. `path_flow.bled` and `path_binary.bled` follow the flow and decoded instructions separately and compare events and outcomes for the same choices. They use bounded loop modeling and analysis budgets and reject unsupported cases. Both share a host, conventions and some utilities. Independent third-party validation remains necessary. `bundle.bled` builds the routes and permissions. `world.bled` and `figures.bled` check the world and the four figures. `compare` also requires exact re-emission.

HTTP responses come from `vm.bled` interpreting BLEX with a mock database. Commands taking external BLEX files only diagnose structure or compare paths. `candidate.json` explicitly sets `approved: false`.

## Build the compiler

The [C17 single executable](single.md) starts with the C source of an initial translator and value library. `src/c17_emit.bled` emits C statements for validated BTO1 control flow and calls. `src/value_emit.bled` translates value operations in `values/src` into C17. A C compiler builds a single executable from the two translation units. Use `standalone seed` to compare both starting files with the results of translating the current Bled sources. Shared components include the instruction checker, so this comparison is a self-test.

The standard build with C++, the VM and direct machine code proceeds in the following order.

1. The C++20 seed in `bootstrap/seed.cpp` translates the subset needed to bring up the first tool.
2. `tool.bled` reads UTF-8, tokenizes, parses, resolves names and checks arities. `cpp.bled` emits C++ for the stand-alone compiler and `bto.bled` emits portable BTO1.
3. The stand-alone version and the version running in `bledvm` translate the same modules again. The build compares the bytes of generated C++ and BTO1 independently. This comparison excludes OS binaries built by the C++ compiler.
4. On Windows x64 the [direct build](direct.md) also compares the bytes of the compiler executable produced by Bled with the next generation built by that executable. The latter rebuilds the original BTO1 image.

The tool language provides `fn`, `let`, `if`, `while`, `for`, `return`, `break` and `continue`. Functions are top-level and the entry point is `fn main(args)`. Values include null, booleans, signed 64-bit integers, finite doubles, byte strings, lists, string-keyed maps and mutable buffers. Lists, maps and buffers share references. Iteration takes a shallow snapshot of the list. Empty collections and strings, zero, false and null are false in conditions. `&&` and `||` short-circuit and return booleans.

For tools, `let result=attempt check_input(x);` returns `{"ok":true,"value":v}` for the result of a Bled function and `{"ok":false,"error":s}` for an explicit `fail` or a failed `require` in the callee. Arguments are evaluated first, left to right. Errors in arguments, indexing, value types, file operations and execution limits still terminate the tool. Effects are never rolled back. This syntax applies only to the tool language. The service language and BLEX are unchanged. The new instruction has BTO1 opcode 19. An older VM rejects programs containing this opcode. Keep the distributed VM and tool image together.

BTO1 starts with `BTO1` followed by three little-endian 32-bit words for the constant count, function count and entry point. Constants 0 through 2 mean null, false and true. Further entries have tag `i` and an eight-byte integer or tag `s`, a four-byte length and UTF-8. Each function stores a four-byte name index, two-byte arity, two-byte slot count and four-byte instruction count. Instructions contain one opcode byte and a four-byte operand. Branches use absolute instruction indices within their function. Loading validates all operands and stack depths on reachable control paths. Limits include 384 frames, 1,048,576 instructions per image and three billion executed instructions per invocation. `--check` does not authenticate a program. Only execute trusted BTO1 tools.
Conditional expressions such as `let x = if condition { a } else { b };` evaluate only the selected arm in both backends.
