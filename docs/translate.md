# Translating compiler, decompiler, and migration

Record progress for each source language, target language and operation. The [discounted shipping fee example](../examples/shipping/README.md) exercises the same inputs on the original, the Bled VM and the generated code.

Status: research prototype. † marks the builder's unconfirmed report.

## Five layers for language migration

| Layer | Evidence to collect |
|---|---|
| 1. Ingest | Compile the source and translate the selected function into a verified Bled representation. |
| 2. Compare | Run the original and Bled on identical inputs and compare their results. |
| 3. Export | Run the generated code independently of Bled and compare it with the original. |
| 4. Integrate | Connect the translated code to the original application and exercise value and error handling. |
| 5. Qualify a migration | Define the scope and acceptance criteria, then validate large-scale migration under real load, failures and recovery. |

The following results cover the discounted shipping function with two unsigned 32-bit inputs. Layers 2 and 3 use the same 142 subtotal and discount pairs.

| Direction | 1. Ingest | 2. Compare | 3. Standalone | 4. Integration | 5. Qualification |
|---|---|---|---|---|---|
| Rust → Python | Verified unit | 142/142 | 142/142 (CPython) | Untested | Untested |
| Rust → JavaScript | Verified unit | 142/142 | 142/142 (Node.js) | Untested | Untested |
| C → Python | Verified unit | 142/142 | 142/142 (CPython) | Untested | Untested |
| C → JavaScript | Verified unit | 142/142 | 142/142 (Node.js) | Untested | Untested |

## Migration: copy everything, compare against the original

1. Lift the existing system to contracts and diagrams (machine first, a model for the remainder).
2. Produce a copy of every operation: by the translating compiler where it can, by a model otherwise.
3. Compare each copy with the original on the same inputs: response (status and normalised body), database changes including audit records, effects sent outward (destination, body, count, order). Inputs come from recorded successful requests and from rejection cases generated from the contract.
4. Switch per operation, with shadow mode and automatic fallback. Partly measured (see "Other measured pieces"): the switching itself and the hand-over of unbuilt branches pass; random mixing fails; shadow mode and fallback under real traffic are not measured. The original stays until the end. For a system that is replaced at once, the final check is to run the copy beside the original on real requests, read only.

### Coverage: the copy knows what it has verified

A copy does not only match or mismatch. It carries the range it was built for and verified: each branch of its contract is marked built or not built. For an input that falls in a branch it has not built, the copy answers an explicit "not implemented" (a 5xx-class answer), and the request can be handed to the original. Such inputs are never counted as matches. The share "built branches / known branches" is part of acceptance.
A related prototype that translates from execution records answers "unsupported" for ranges it did not observe. In its comparison, a search that was only ever observed returning one or more results is judged "unsupported" when it returns none. On a different set of inputs it had 16 mismatches among 186 comparisons†; the mismatches came from things the record did not capture (authority checks inside Python, state outside the database).
Why it matters: it lets part of a backend be moved while the rest stays in Python, Rust, Go or C, because each side knows what it covers. A replacement of a whole system at once does not need it, but a mixed-language backend does.
Weak points: the unbuilt-branch statement of a contract is checked by nothing yet (`docs/guarantee.md`); for an unbuilt branch of one write operation, 4 of 10 inputs answered "not implemented" explicitly and the rest did not†.

### Intended changes versus unexplained ones

A migration deliberately changes some behaviour (for example, a copy that is stricter than the original, or one that does not serve routes the original did). Such differences are written as **declarations** in the figure of the operation, and accepted in advance as design differences. Acceptance then has these rules: a difference that has a declaration is allowed; a mismatch with no declaration fails; a difference that loosens a permission is not allowed even when declared.
So far: 40 corrected figures carry 86 declarations and 0 undeclared differences†. Where results are concerned the evidence is thin: for an operation that removes a category, 5 declarations were matched by 0 inputs that actually showed the difference, since no input that steps on a declared difference was run. There is no example yet in which only declared changes appeared in results while an unexpected change mixed into the same migration was identified. The design has two correction steps (when the figures are derived, and when the translating compiler runs); only the first exists.

## Translating compiler

It takes a copy of the original code, guided by contracts and diagrams: unit boundaries, inputs and outputs, gates and expressions come from the contract and diagrams; the computation comes from the original code; where the code disagrees with the contract, the contract wins and the difference is declared (see above); the output is then checked against contract and diagrams.

Today it is small (syntax rules about 1,000 lines, emitter about 1,100 lines). Test target: a public library written in Python, 163 rows. Coordinator re-run (seed 88243; fault seeds 4409, 915, 77; 2,832 s), round 3:

| Measure | Result |
|---|---|
| Lines | 3 of 10 pass (the ones about unseen groups, the generic/specific split 81.8%, and inheriting native pieces) |
| Rows reaching the original's result | **8 of 163** (line: 60). 5 more produced code that did not match |
| Syntax node kinds handled | 45 of 111 |
| Value type × operation pairs | 945 of 1,635 matched; 303 mismatched; 327 could not be measured (no label) |
| Built-in functions | 148 in the table; 41 have parts; 18 of those match fully |
| Methods | 218: 132 have parts, 51 match, **104 have parts but mismatch** |
| Special (data-model) methods | 5 of 134 |
| Calls whose callee cannot be resolved | 14.5% |

Round 2 (seed 88243) for comparison: unresolved callee 17.7%; 53 mismatches and 4 stops on the mismatch line; 6 of 163 produced, 1 produced but mismatched; functions the tool emits without stopping: 145 before round 2, 324 after it, 491 after round 3.
Why rows stall (coordinator, exhaustive count of 207 stalled rows in 150 bundles of causes): closing 5 bundles frees 33 rows, 11 bundles 60, 20 bundles 82, 34 bundles 100, 88 bundles 150, all 150 bundles 207. There are 7 roots: the Python-specific part (180 rows), the generic part (125), value types (107), value parts (103), base objects (95), the runtime (80), try/except (17); a row can have several.
Inheritance: checksum and hash primitives (CRC-32, Adler-32, SHA-256, MD5, binary-to-text helpers) are inherited through a host-call interface. The own runtime has no host-call instruction, so they were compared on the reference runtime only. Of 40 base modules, source is at hand for 1.
Next: a second route that reads the instruction sequence the Python compiler emits (111 kinds in 3.12) instead of writing one rule per syntax form. Lines fixed in advance: translate 90% of the instructions used by closure functions; 80 of 111 syntax kinds (round 3 got 45); more than 491 functions produced without stopping. Result of this route (builder's report; the coordinator's re-run had not returned)†: syntax kinds 64 of 111 (line 80; the syntax-tree route reached 45); case coverage 76.4% (line 85%); functions produced without stopping 607 (491 before); rows reaching the original's result 11, the same as before. Lines that passed: the instructions that closure functions use, 84 of 88 kinds (95.5%); seeded faults, 26 put in and all 23 that surfaced found. Generators, closures, `with`, exceptions and comprehensions each needed one rule per instruction meaning, not one per syntax form; class construction does not come out of the instruction sequence. What still stalls rows is on the execution side: functions passed as values (7,279 cases), raises that are not static (3,324) and base objects. The builder looked at names and stalls of the unseen group before the freeze, which breaks the protocol. A parallel round that fills the execution-side parts by table is running.

### Other measured pieces

| Piece | Result (coordinator re-run) |
|---|---|
| Second translating route (into a middle form, then a mouth binary plus expressions) | seed 60611: 18 passes, 3 failures. The failing lines include T3 (operations translatable through a success branch: 42, line 474) and T6 (seeded tool faults) |
| Table of what a translation of a library would need | seed 9137: 55 passes, 3 failures. 1,143 library function kinds; 781 need a shared part, of which 114 exist |
| Copy-and-compare from contract and diagram files alone, end to end | 4 operations (3 reads, 1 write): 4 of 4 pass, 66 to 94 s each |
| Translation from execution records | 223 operations translated (the builder's count, confirmed by the re-run). Comparison mismatches (16 of 186 to 200 comparisons†) and seeded-fault results are the builder's |
| Switching mechanism (seed 9137) | C1 (switching three operations 100 times under load) and C2 (unbuilt branches handed to the original) pass; **C5 fails** (random per-request mixing: a once-a-day marker is kept in a different place in the original and in the copy) |
| Outbound calls and background jobs | 9 passes, 0 failures |
| Parallel production of copies | 12 of 13 lines. The failing one: under load the acceptance machine ended with an error for no reason; run alone it passed twice |
| Decompiler, later round | builder's report†: 134 passes, 4 failures; computation through the decompiler took 1.38 to 4.99 times the time of the same computation in numpy for a whole request, 0.84 to 1.08 times by the clock inside the mouth. The coordinator's re-run is not recorded |


## Decompiler

Purpose: let people read what a mouth does, and let other languages coexist with Bled. A requirement fixed in advance: its output must not be an order of magnitude slower than idiomatic code in the target language, so instruction sequences are lifted to the target's idioms instead of transcribed. Neither purpose has been measured end to end.

### Where the decompiler is (round 2, coordinator re-run, 2026-11-27 afternoon)

The route that exists produces Python from a contract's flow and reads it back. For all 42 mouths, the Python read back gives the original flow (42 of 42). The other lines are **not reached**: running the produced Python and comparing its results with the original's, restoring an edit into the binary, speed against idiomatic code, and choosing a library for the target. Over all lines: PASS 1, FAIL 13. In particular, the edit round-trip check described next was not part of this round; the numbers there are from earlier prototypes.

### Edit round-trip check

Before conversion, each lifted function is measured: what it computes and where it puts its answer. Lifting rules are per kind of computation, and each rule measures a function by probing (for matrix product: the product C is checked against the inputs A and B placed at the end of the region; for sorting: two cells are found, the answer address and the element count). After a person or model edits the lifted code, the same rules re-measure it, and only functions that still match are swapped back into the original binary form. Examples recorded in the design notes, not re-run by the coordinator†: rewriting how a matrix product is written is accepted; an edit that is correct as a computation but moves the answer address (from 65,536 to 73,728) is refused. In the prototype, 4 lifted computations can be rewritten and restored with the same behaviour, and edits of constants alone can be restored†.
Weak points: a constant edit to a value the contract does not allow is also restored, since the check does not compare with the contract; structural edits (operators, branches) cannot be restored. Plan: the check "binary against contract and diagrams, directly" is the same check, so it is built once.

## Inheriting from other languages (first trial, coordinator re-run, 2026-11-27 afternoon)

Route: source in C, an existing compiler to WebAssembly, then conversion of the WebAssembly instruction sequence into a Bled binary by instruction rules. Nothing is written per function.

Target: a cryptographic library built to WebAssembly: 26 functions, 0 imports to the outside. All 26 were converted by the instruction rules alone (0 written by hand per function). The converted instruction sequence is 1.41 times the WebAssembly one. Comparison with the WebAssembly runtime on the same inputs: SHA-256, HMAC and a constant-time compare, 104 inputs each, and 24 memory allocations: 0 mismatches. Against a second yardstick, the language's standard hash: 0 mismatches. With one rule made wrong, in 5 versions: the comparison caught all 5.

**What does not hold yet: the current binary form (BLEX 3) alone fits only 40 of the 63 instruction kinds in use (63.5%).** Additions needed: 64-bit integers, indirect calls, overlapping copies, growable memory, a trap instruction, and bit counting. Against the 172 instructions of the minimal WebAssembly specification: 50 fit, 54 need additions, and 68 (floating point) were not tried. Comparisons passed for 63.5% of the kinds in use, not for the whole route. Floating point, recursion, calls to the outside and exceptions are in a second trial that had not returned when this page was written; nothing is claimed for them.

## Not done

Second translating route; the decompiler beyond reading back (running the produced code against the original, restoring edits, speed against idiomatic code, choosing a library; reading by independent readers); the additions to the binary form that inheritance needs; the second inheritance trial; switching under real traffic; a full copy of a real system; translating the declared-difference step into the compiler.
