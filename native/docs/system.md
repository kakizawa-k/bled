# Bled in a single executable

[日本語](system.ja.md) · [Contents](../README.md) · [ZIP checks](package.md) · [Command migration](commands.md)

The `bin/bledc.exe` in `Bled-native` and `bin/bledc` in `Bled-native-linux` compile Bled directly to Windows x64 and Linux x86-64 executables. Bled source defines the compiler, value operations and operating system interface. Running or rebuilding from the kit needs no separate Bled library, VM, Python, C compiler or linker. The Windows compiler uses KERNEL32 and SHELL32. Ordinary Windows tools with integrated values decode their arguments in Bled and import 23 functions from KERNEL32. Linux uses the standard loader and glibc. The Linux test environment is Ubuntu 24.04.

When the bundled OS source matches the reviewed version, ordinary tools and rebuilt compilers use shorter sequences for block access, length, and word and byte reads and writes. These check the handle, liveness, index and, where relevant, write access and byte range. A failed check transfers to the original function with its arguments unchanged. The development driver, DB fixtures and tools built with explicit external value sources retain the original path.

With all nine reviewed value sources, two constant or local loads can share a call with a binary operation or array indexing and an optional store or conditional branch. No jump target may fall inside a group. If types, remaining instructions or stack capacity do not meet the fast path's conditions, the original operations run in order. The optional `value_pairs` metadata counts selected locations at build time. Runtime fallback frequency is not measured.

Rebuilding the compiler regenerates the standard value and OS modules for both systems from source. The compiler includes the two unlinked modules for each target only when 22 reviewed inputs and the resulting bytes match. Ordinary `compile TARGET tool` checks the target and contents of these internal objects and compiles and links the application on every invocation. No external cache is read. An older compiler without these modules, `--values`, and mock services use the ordinary generation path. Corrupt embedded modules stop the build. This integrity check assumes a trusted compiler. Verify the compiler distribution separately.

The standard tool compiler can keep local changes in registers for some loops over a single read-only list of small integers. It checks the readable span, each index and each element type. A low instruction budget commits only completed iterations before resuming the original loop. A failed arithmetic, type or index guard discards speculative work and runs the original instructions. The optional `array_loops` count describes generated sites.

Contiguous loops adding or subtracting unsigned bytes from a string or buffer may use SSE2 in 16-byte groups. A scalar tail handles the remaining bytes. This requires a checked readable span, sufficient instructions, and an in-range monotone result. The optional `reductions.byte_sum` counts generated sites.

Some loops pushing one small integer into a list or appending a packed 1, 2, 4 or 8 byte integer use the existing writable capacity. The ordinary primitive handles growth after any initial reservation. Every completed iteration commits once. Insufficient space, budget or an arithmetic guard failure resumes the original instructions. `reductions.push` and `reductions.append` count selected sites.

A loop summing or subtracting integers from a read-only map may reuse a value for the same remainder during that loop. Keys may come from a stable string list or the decimal text of the remainder, optionally with a fixed prefix. The compiler checks all assignments and both paths of a conditional key. For at least 16 remaining iterations and divisors from 1 to 4,096, the runtime can use free stack slots to remember only the immediate integers it has read. Changes to tables between loops are visible. On an unavailable key, a type or range mismatch, or insufficient instruction budget, the first unfinished iteration runs normally. The selected expression retains its original instruction count. `reductions.lookup` counts compiled sites.

If there are too few free slots, the runtime may request up to 4,096 scratch words from the standard stack allocator. The current height must be at most 8,192 words, with at least one iteration and its instruction budget available per class. Capacity still grows by doubling, up to 4,194,304 words. The runtime checks the read-only span before use and issues no calls while the span is live.

Some recurrences on nonnegative 31-bit integers can compute two successive states from one starting value. The runtime commits lookups, arithmetic and instruction charges in the original order. For decimal keys, it can check the actual length and all bytes of the prefix and digits without assembling each temporary string. The final visible key retains its original spelling. These optimizations require the verified built-in value implementation.

Some counter loops index an ordered map using the decimal text of a nonnegative remainder. The compiler can reuse a verified key position until the loop exits. New keys follow ordinary insertion order. Bounds on integers, instruction budget, table size and existing free stack space are checked before committing a new count. The divisor must be positive, at most 4,096 and fit in spare stack slots. Unsupported iterations resume at the original loop header. `reductions.histogram` counts selected sites at compile time.

Some arithmetic and sequence-writing loops use multiply and shift operations for division and remainder by a known positive constant. Quotients truncate toward zero. The normal path handles zero divisors and unproven ranges.

A read-only table walk using one cursor and an additive total can skip observed repeats. Neither the total nor the iteration counter may affect the path or the cursor. Every skipped period consumes its observed instruction cost. The guards cover minimum and maximum intermediate totals. `reductions.walk` counts candidate sites.

A constant stride can also rotate an index through a power-of-two range within a list. A loop may add or subtract one such element per step using brackets or `get` with a small integer default. The compiler checks the loop, the range, the stride and the available instruction budget. The runtime verifies the selected integers, waits for the starting index to repeat, and charges the original cost for whole turns and the final partial turn. Unproven cases keep the original instructions and errors.

A sequence that multiplies the previous value by a constant and takes the remainder can append four terms at once to a list or byte buffer. This requires a modulus of `2^b−1`, products that fit immediate integers, and a single assignment followed by an append. Generated code checks the current value, remaining iterations, writable space and instruction budget. For an empty byte buffer with room for less than one item, a verified resize can reserve space for at least 64 remaining iterations when all of them fit the instruction budget and the 32 MiB byte limit. The logical size stays unchanged. Execution repeats the frame and span checks before any write. The ordinary loop handles further growth and trailing terms. `reductions.packed` counts candidate sites.

For `let s=bytes(buf)`, the compiler can reuse the storage when the buffer has a single owner and the old value cannot be read again. Replacing the source local is also eligible. Shared inputs, occupied destinations, insufficient instruction budget or insufficient space fall back to the original instructions. `reductions.freeze` counts generated sites. Runtime guards decide whether to copy.

Forward branches entering a loop, including exits from a preceding loop, now reach its type, range and budget checks. A normal back edge still uses the ordinary header after fallback. Writers may retry after growing their storage. `reductions.forward_edges` counts the forward branches redirected to those guards.

A sequential list scan can test four integers at a time against a fixed boundary and count the items in each arm. The update must be an addition or subtraction of a stable amount. The code checks bounds, every tag, instruction cost by arm, the range of intermediate sums and the final sum before committing. Uncertain cases use the ordinary loop. `reductions.list_scan` counts generated sites.

When a multiplicative recurrence stores each term modulo a second positive constant, the original term stays available for the next iteration. The emitter uses exact integer operations on four terms at a time after verifying the ranges. For an empty list and 64–1,048,576 additions with sufficient fuel, it can reserve space once and revalidate the frame and span. `reductions.projected` and `reductions.preallocate` count generated sites for the extra modulo and the reservation respectively. They do not count runtime hits.

When the last owner releases a list or map, the embedded runtime can skip groups of eight values that provably hold no references. The first uncertain group and all remaining elements use the ordinary ownership checks. The read span is bounded. Linking reconstructs and checks every instruction from the initial guards through the index update. This path is disabled for custom value modules.

## Operations on two immediate integers

In an already combined expression, if both operands are signed 62-bit immediate integers, comparison and bitwise operations can work directly on their stored representation. When addition or subtraction leaves that range, repeat the checked operation on the original operands. Preserve any result that fits a signed 64-bit integer. Only shorten multiplication when both operands are nonnegative and below 2^30. Division and remainder use the original checks for a zero divisor. Otherwise divide both scaled operands with their factor of four intact and use the ordinary integer constructor for the quotient.

The instruction budget and error order stay the same. Branches can test a boolean or immediate integer directly. On assignment, acquire the new value before releasing any previous reference. External value implementations do not use this combination.

## Summing selected counter values

For a checked unit step with a strict upper bound, a branch can add or subtract the current counter. The other arm can use the same counter or a fixed integer. The compiler recognizes all six comparisons on the counter or its signed remainder. Direct comparisons use a clipped arithmetic progression or a single point. Remainder comparisons reuse one block to compute the hit count and the sum of selected indices at both endpoints. It reuses the register loop's exit and charges the instructions actually taken, including the extra jump on each true arm when both arms exist.

The endpoints and an optional fixed price must fit signed 32 bits. The accumulator must start in [-2^60, 2^60), and the span must be positive and below 2^28. The remaining instruction budget must cover the entire interval, including the final test. The signed remainder uses the magnitude of a nonzero divisor. If any check fails, execution continues from the original header with no charges or writes from the attempted reduction.

The compiler stages the entire optional reduction with its fallback and links in a separate buffer. If it exceeds 1,024 bytes it discards the staged code and emits the original checked loop.

## Choosing an interval reduction inside another loop

A selected reduction can keep the checked start of the next interval in a general-purpose register. The compiler may reorder two pure local updates when the destinations are distinct, each update is independent of the other and neither replaces the call result. A failed guard replays the original order. The division of the second endpoint uses the first index already checked in the current iteration.

The native compiler can combine a call with its enclosing counter loop
when a stable integer selects among two to sixteen equality tests and
a default arm. Every arm must cover the same range with the same
operands. The comparison and the signs of the two amounts may vary.
The first matching label wins. A small dense range uses a table that
also includes holes and a default entry. Other ranges use ordered tests.

Each iteration checks the frame, available stack space, integer tags,
all argument expressions, a nonempty unsigned 32-bit interval, a positive
32-bit divisor, the scaled products and the possible partial sums. It
charges the comparisons actually performed, all taken jumps and the
full loop cost. The first incomplete iteration resumes on its original
instructions with its original budget. This path uses the standard
runtime and the same 1,024-byte code limit as other nested loops.

## Interval reductions inside a loop

The compiler can combine one call to a pure integer reduction with local updates in a counted outer loop. It checks the entire verified callee and caller loop. A reduction starts at zero, steps by one, and adds or subtracts a fixed term, optionally under a comparison of the index or its remainder. The narrower unsigned divisions for periodic counts require a nonnegative start, a larger endpoint and a positive modulus, both endpoint and modulus fitting in 32 bits.

Each iteration checks argument evaluation, the arithmetic range and the remaining instruction budget. Eight fixed callee instructions cover initialization, the final test, the load of the result and the return. Only a complete iteration commits its locals and budget. Failed guards resume at the original header of that iteration. I/O in the callee, multiple calls and a modified loop bound are excluded. The extra code is capped at 1,024 bytes per loop.

A nonnegative outer counter advancing by one may carry up to two remainders for positive constant divisors. The ordered comparison of a one-element interval needs one remainder test. If an addition uses the remainder of the returned sum, a single element contributes either zero or the signed remainder of a fixed term. This reuse excludes changing terms and stops at the first overwrite of the returned value. For longer intervals the compiler computes the remainder of the whole sum. The instruction charge is the same in all cases.

For equality, a unit-step loop tests membership in the half-open interval. For a nonnegative start, positive divisor m and target t in [0,m), the count before x is x/m plus one when x%m exceeds t. The general path uses full-width division at both endpoints. An out-of-range target has zero matches. A nested call may use 32-bit division after validating the full endpoint and period. It compares a singleton directly and counts a shorter interval by the distance from its last item to the previous match. Longer intervals use two prefixes. Wider values retain 64-bit division. If the additional code does not fit, the default path remains available. Inequality complements this count. The compiler charges the original instructions for the executed branches, including selector calls and any jump past the other arm.

For ordered comparisons of remainders in a nested reduction, a length of two through m needs only the end remainder. Subtract the length and add one period if that crosses zero. If the additional code does not fit, the compiler can use the longer calculation or fall back to the original instructions.

A counted unit-step loop can add or subtract a choice of two stable integer loads. The expression may be saved to a separate local before use. Both branch targets and all invariant slots must match. A saved local containing a heap value goes through ordinary stores. Once all iterations, the final test and the extra true-arm jumps fit the budget and every sum is safe, the compiler re-evaluates the final condition for nonempty ranges to retain the last selected value. Empty ranges and failed guards preserve ordinary evaluation. For a repeated call returning only the total, verify that the initial sum is zero and that any temporary is local to the call. A cached remainder of one amount cannot be used for two varying amounts.

Some multiplicative recurrences can store the remainder of each state modulo another positive constant in groups of four. Writes of 1, 2, 4, or 8 bytes keep the original full state for the next step and the final local. Reserving an empty buffer causes a new type, length, and span check. The ordinary loop can handle short tails and growth.

In the interpreter for verified BLEX images, each instruction still costs one unit of fuel. An unconditional jump sets the next address directly. A call with at most two arguments moves the arguments off the caller's stack and retains its prefix. Each frame gets fresh zeroed locals. Returns use the callee's output count even when it differs from the caller's. Execution can stop and resume at an instruction boundary, including entry to and return from a shared library function.

The native compiler keeps up to 32 pairs of stack instruction prefixes per word module. Every access still checks the slot and calculates the offset from the current frame. Short offsets use one byte through 127. Larger offsets use four bytes. The compiler also prepares fixed argument moves for the target calling convention. No cached form is shared across compilation states.

Native tools and the compiler can read directly into the payload of a string when both the platform and the value sources match the checked versions. The first 32 bytes are reserved for private metadata. Regular-file checks, the 32 MiB limit, the end-of-file check and name validation still apply. External value modules, database tests and the development driver keep the original reader.

When the built-in value sources match the checked implementation, the UTF-8 counter can scan the initial ASCII bytes in groups of 16. Strings from 16 bytes through 32 MiB qualify. The runtime checks the read-only span before accessing it and scans a partial group one byte at a time. The regular decoder resumes at the first byte with the high bit set and checks sequence lengths and continuation bytes. An embedded zero counts as one character. The validity rules and errors are unchanged.

While starting a program with at least 512 constants, the built-in runtime may reserve up to 4 MiB for the strings in its constant table. The bound adds 35 bytes per possible entry to the serialized data length. Each string keeps its own checked handle, payload length, zero terminator and UTF-8 validation. An unavailable or exhausted reservation falls back to individual allocations. A resized block receives independent storage. The runtime releases the reservation once at exit. This path requires the checked platform and value sources.

The built-in runtime can keep a private list of unsigned integers in four bytes per element when a single function aggregates it. The compiler must verify that the list starts empty, remains private and has only known reads. Eligible scans include selecting a charge after validating each amount and comparing the difference of two columns at the same index. If code space cannot accommodate the writers and readers together, the compiler keeps the ordinary list layout.

If every producer in a single-use group yields at most 65,535 and all values are nonnegative, the compiler may instead keep two bytes per item. A wider or unproved column rules out that layout for the entire group. The runtime uses the actual width for capacity checks, scalar indexing and the final short group. Vector reads extend unsigned values before comparing them. Incomplete construction keeps the ordinary list behavior.

When the embedded value library matches the compiler's recorded sources, the generated runtime checks the instruction balance directly at each charge. Exhaustion calls the same error handler through the original helper. For internal checks with a constant message, it evaluates the predicate once and retrieves the message only on failure. Dynamic messages keep the ordinary call. The literal table and each reference remain checked.

When two checked local or literal reads feed a single pure operation, the runtime can borrow both inputs. The old slot stays live until any result reference has been acquired. A store or conditional jump consumes its own instruction only if the preceding operation succeeds. An incoming jump into the group prevents fusion. The fallback runs one instruction at a time if the frame, available space or remaining budget requires it. Equality still uses the original recursive comparison and depth limit.

For the same embedded runtime the compiler checks the order and arity of each primitive declaration. The compiler builds a lookup table from the primitive declarations. At startup the dictionary hash selects the first slot. A match requires the same length and all bytes to agree. On a collision, the runtime probes the next slot. It preserves the dictionary key metadata. Calling a primitive still checks its identifier and argument count. The public primitive list stays in declaration order and is rebuilt on request. The 256 slots for single-byte strings start empty, and each string is allocated when first used. A subsequent read acquires a reference to the cached string. A separate or modified value library continues to use the original implementation.

An application built with the matching embedded system runtime starts with 512 to 4,096 slots in its handle table, depending on the number of constants. The table doubles when it fills up. Handle validation, reuse, read-only checks and the limit of 16,777,216 slots are unchanged.

When deleting a key in the embedded value library, the runtime closes the gap in the probe sequence and adjusts indices for later entries. Removing the last entry leaves every other index unchanged. Aliases see the same change, the surviving keys stay in insertion order, and a key inserted again appears at the end.

For a checked purchase and discount, the compiler can sum the positive part of the difference. It verifies both function bodies, both validators and the same increasing index. The fast path checks the two input columns and charges each original instruction, including the extra jump for every positive difference. Invalid inputs, low fuel or insufficient frame space resume the original loop before any change to its state.

For a sum of positive differences of two unsigned 32-bit byte columns, AVX2 can process eight rows at once. Subtracting the smaller input from the first input gives an exact nonnegative difference. The compiler widens the results before summing them and counts positive differences separately for the instruction budget. Tail rows use the scalar path.

A standalone application may repeat a reduction over the same two unchanged columns in the final loop of the entry function. The compiler requires a single call site, direct column arguments held in stable locals, and a phase free of writes to the columns, including writes through aliases. It reserves a separate numeric record per selected loop. On the first successful scan it records the bounds, sum of positive differences and positive count. With the same end and a start that advances by 0 through 64 rows, it removes the contribution of the omitted rows. Otherwise it scans again. The full span and the original instruction count are checked each time. Nothing survives process exit. `reductions.net_ranges` counts the loops selected when compiling. Runtime hits are not recorded.

During BTO1 evaluation and testing, an eligible loop may add or subtract the positive difference between two validated inputs in one scan. The evaluator first executes ordinary iterations. At least 256 more items must remain. It checks the numeric domain, lengths, stack, available call depth, local variables and fuel. The inputs may be lists or strings containing four-byte words. Single stepping, leaf tracing, invalid data or insufficient fuel keep the ordinary path. A successful scan counts the final test, each positive branch and all calls to built-in functions.

During evaluation and testing, a verified built-in call can take one to three arguments directly from the operand stack. Integer instruction sequences can continue across such calls. They use the same built-ins and virtual host. Each call consumes one instruction before execution. Discarding the returned value costs a separate instruction. The evaluator keeps the argument list for fail, require, calls with zero, four or five arguments, single stepping and leaf tracing.

An initially empty list may store each integer in four bytes when the program fills it with a proven recurrence and only reads it in a final checked reduction. The compiler requires one producer, no aliases or other uses, and the matching built-in value implementation. Both amount checks must accept the entire unsigned 32-bit range. All selected readers and writers must fit before the compiler commits this choice. `reductions.private_writers` and `reductions.private_reads` report loop counts at compile time.

At run time, the producer checks exclusive ownership, an empty list, bounds, fuel and writable space. For a nonempty range it can reserve even a single group. A failed guard returns to ordinary execution. Rounding the allocation to groups of four does not round the logical length, last term or fuel charge. Original instructions can read an integer on an interrupted or out-of-bounds scan. For longer sequences, a prefix of 1,048,576 terms can be stored as an ordinary list before the next push runs the original instructions. The public list layout, length limit and exported functions remain unchanged.

The built-in index reader reuses the type check for the length and handles nonnegative inline integer keys directly. Negative and boxed keys still use the general integer conversion. A list lookup always shares a heap element. A four-byte column uses the bounded little-endian reader, including its byte-by-byte tail when the last machine word is incomplete. Map keys, out-of-range errors and optional list defaults keep their usual behavior.

Integer list sums may read one or two lists with the same increasing index. Each list has at most 1,048,576 entries. The fast path checks the initial total, then checks every integer tag and a signed 40-bit bound, including the tail. These bounds also cover every intermediate result of left-to-right addition or subtraction. A mismatch leaves all locals and the instruction budget unchanged for ordinary execution. The optional AVX2 path uses four 64-bit lanes after checking CPU and OS support.

An unconditional sum can add or subtract one column of little-endian unsigned 32-bit integers, a pair of columns or their difference. Only an index that advances by one and a stable end are eligible. The runtime checks the full input span and the original instruction budget before reading. It widens each value to 64 bits before adding. For mixed signs it checks the extremes of every possible partial sum, including the first update of a two-step expression. If a check fails, the original loop runs from the unchanged position.

For a buffer or byte string, `unpack(a,i*4,4)` reads a little-endian unsigned 32-bit value. A regular list is invalid. Check the range 0 through 4,294,967,295 before encoding, since `pack` writes the low bytes. Some validated selectors and direct conditional increments can scan one or two columns. The compiler checks each type and the full byte extent, processes groups of eight when AVX2 is available, and handles short tails one value at a time. Subtraction preserves signed differences across the full unsigned input range. For a positive cutoff t, the vector comparison uses max(x,y)−y to avoid unsigned wraparound. For t at or below zero, a direct comparison x−y<t can count y−x≥1−t instead. If the positive cutoff fits in 32 bits the two columns share a single vector loop. The original order is restored before processing the remaining values. Other cutoffs use the scalar comparison. Insufficient fuel or an invalid span resumes the original loop before any update.

A checked selector over one or two read-only lists can validate an inclusive bound of the form 2^k minus one. Every selected element is examined. When a clamped difference is used, the second column is subtracted from the first and positive differences are counted separately. The compiler emits a scalar path and can use AVX2 for groups of four with scalar tails. Failed guards resume ordinary execution before changing the total or the instruction balance.

A selector may call a validator that checks the integer type and the inclusive range from zero to a constant. The compiler checks every instruction of the callees. For a half-open interval with unit stride it can count the outcomes together after checking input domains, call frames, the instruction budget and arithmetic. For a checked difference clamped to zero, it counts strictly positive differences separately to charge their extra jumps. A failed guard returns to the original instructions. The BTO evaluator also preserves the maximum call depth and primitive counts.

For integer operands with proven bounds, the compiler can compute the product in `a+(b*c)` first to avoid a register transfer. When a shared remainder feeds a multiplication in the next update of a loop-carried value, it can take the general-purpose register of an independent additive accumulator. `reductions.residue_reg` counts such register assignments.

For a positive literal divisor the compiler can use a short multiply when it proves that the product fits in a signed 64-bit word and that rounding preserves the quotient. Consecutive assignments may use the quotient and remainder of the same operands, or use the multiple already available when subtracting a remainder from its dividend. Writes create distinct operand versions. `reductions.compact_division` counts emitted short divisions. `shared_division` and `multiple` count uses of the companion result and of an available multiple, respectively.

For a loop that updates x by multiplying by a fixed factor, adding an offset and taking a remainder, then adds or subtracts each term from a running total, Bled may derive four pairs of coefficients at run time. It requires a positive divisor, a nonnegative factor, an initial term and offset that are both nonnegative or both nonpositive, and bounds on every intermediate value and the total tick count. Every term is evaluated. Short runs, tails and other inputs use scalar operations. The coefficient preparation and grouped loop count toward the existing code and loop limits. `reductions.affine` counts generated sites.

The compiler can keep values across iterations when an index steps by one toward a fixed exclusive bound. It first checks the types, magnitude of each operation and cost of the whole loop. For a stable positive divisor it can prepare a multiplier that preserves truncation toward zero. If the bounds fail at entry, a separate checked loop can still handle individual iterations. Both loops count toward the code and loop limits. The fields `reductions.bounded` and `reductions.bounded_retry` count emitted sites.

For left-associated additions, subtractions and products followed by division or remainder by a local variable, the checked loop may retain intermediate values in signed 64-bit registers. It checks overflow after each operation. Zero divisors, the minimum signed dividend, results that cannot be stored immediately and short budgets resume at the ordinary entry. The field `reductions.unboxed` counts expressions using this lowering.

For short sequences of integer assignments in a loop, the standalone compiler can keep operands in volatile registers and stage up to six assignments in unused stack space. A later assignment reads the most recent staged value. The generated code checks the frame, types, capacity, instruction balance, arithmetic range and divisors. If a check fails, the ordinary instructions resume at the start of the sequence without publishing the staged values. When the entire body and its comparison are recognized, the compiler can also emit the back edge. Each completed iteration commits its own locals and instruction cost. A failed iteration restarts from its own header. Calls, branches into the middle, other value types, or expressions outside the supported range keep the ordinary path. These optimizations are subject to the same per-loop and overall byte limits.

A standalone application can reuse prefix counts of pairwise differences or sums in a final, read-only phase. All eligible calls must pass the same ordered pair of live local variables. The compiler excludes writes, other callers and indirect calls that could affect those variables. On AVX2 systems, the first suitable scan of at least 256 and at most 1,048,576 pairs builds 256 private counters. Input tags and ranges are checked before publishing the table. Only interior boundaries use it. Every lookup checks both spans, the operation, the prefix length and the remaining instruction budget. At least 32 trailing pairs are checked individually. Other cases continue with the ordinary scan. A checked caller with a single iteration and at most one relevant call per path can skip construction. No object pointer is stored in the table. This optimization is independent of function names, source values and the answers to queries.

Two equal-stride list reads can also compare two columns directly, or compare their sum or difference with a fixed boundary. Both reads must use the same increasing index. The generated loop validates both spans and keeps temporary results private until every check passes. Four-at-a-time processing requires immediate integers in [−2^60, 2^60) in both columns. This guarantees representable pairwise sums and differences. The scalar path checks overflow on each pair. Remaining elements and failed checks use the original instructions with their normal costs and diagnostics.

A standalone application can compare four signed 64-bit list elements at once when the threshold and the additions or subtractions are invariant. At startup CPUID checks XSAVE, OSXSAVE, AVX and AVX2. XCR0 must enable both XMM and YMM state. The generated program retains the SSE2 path for machines without these features. The compiler can also emit SSE2 alone when the code budget is tight. All element tags, arithmetic bounds and logical instruction costs must pass before committing the result.

On Windows the three shared array walk routines and both startup feature detection routines have individual unwind records. Linux preserves the loader's exit callback across feature detection.

Repeated comparisons over a single list can reuse counts during a final read-only phase in a standalone application. Selection is limited to 128 functions, 4,096 instructions, a final loop spanning at most 256 instruction offsets, and eight call sites. Aliased writes, calls with unknown effects, different list arguments and jumps into argument sequences prevent reuse. The development driver and database builds never select this path.

For an aligned prefix of at least 256 elements, the first eligible call builds 256 counters when the CPU, OS and tagged endpoints allow it. It initially records only in-range values and counts low outliers separately. After 16 consecutive groups of four with at least one in-range value, it records all four lanes of each remaining group, clamping outliers to the two end buckets. Both paths check all tags before publishing the completed prefix sums. The same prefix length can reuse exact counts for thresholds from 127 below to 126 above the anchor. No heap pointer is retained. Other queries scan normally. Up to three trailing elements follow the original code. Logical instruction costs and intermediate arithmetic limits still apply before committing. The compiler resolves branch labels and checks short displacements against −128 through +127. The shared helper fits in 512 bytes, counts against the total loop budget and has a separate unwind record on Windows.

For the last counted loop, the compiler may prove a zero initial counter, a unit increment, a stable bound and at most one scan call on each path through an iteration. It then checks depth two, the verified entry slot below the current frame and sufficient stack space. If the bound is the immediate integer one, the ordinary scan checks every item without building the table. This choice stores no values or references and preserves the type, arithmetic and instruction limits. The `list_once` count reports sites with this runtime selection. If it would exceed the 1024-byte per-loop limit or the aggregate budget, emission is retried without this selection.

The minimum signed 64-bit integer can be written as `-9223372036854775808`. Only this magnitude requires reading the sign with the digits. Ordinary unary minus retains its instruction charge. Out-of-range literals fail during parsing. Negation of the minimum and division of the minimum by −1 fail during evaluation.

## Try a kit

Extract a ZIP from a trusted source into an empty folder. Open PowerShell in `Bled-native`. Choose unused file and directory names.

~~~powershell
.\bin\bledc.exe selftest
.\bin\bledc.exe new shop.bled --run
.\bin\bledc.exe test examples\tickets.bled --cases tests\tickets.cases.json --cases tests\tickets.additional.json --min-4xx 2
.\bin\bledc.exe compile win64 mock examples\notes.bled --out my-notes
.\my-notes\bled-app.exe --cases tests\notes.cases.json
~~~

On Linux, work inside `Bled-native-linux`.

~~~sh
./bin/bledc selftest
./bin/bledc new shop.bled --run
./bin/bledc test examples/tickets.bled --cases tests/tickets.cases.json --cases tests/tickets.additional.json --min-4xx 2
./bin/bledc compile linux64 mock examples/notes.bled --out my-notes
chmod +x my-notes/bled-app
./my-notes/bled-app --cases tests/notes.cases.json
~~~

These commands check the compiler, simulate a request, test 62 requests, build an executable and run 18 requests through it. Mark the Linux output of `--out` executable. The ZIP stores the executable permission. Include the accompanying license and attribution files when distributing a binary.

## Rebuild tools and the compiler

A Bled tool starts at `fn main(args)`. The existing `compile PROJECT --out NEW_DIR` still produces BLEX comparison files. This example builds the language test, a new compiler and a Linux distribution ZIP. The second generation compiles a third generation from the same source and compares the executable and all five accompanying files.

~~~powershell
.\bin\bledc.exe compile win64 tool src\core.bled tests\language.bled --out sample
.\sample\bled-app.exe 引数 test
.\bin\bledc.exe compile win64 tool --source-dir src --values values\src --out generation2
.\generation2\bled-app.exe compile win64 tool --source-dir src --values values\src --compare generation2
.\bin\bledc.exe package native linux64 . --out compiler-linux.zip
.\bin\bledc.exe package check compiler-linux.zip
.\bin\bledc.exe package native linux64 . --compare compiler-linux.zip
~~~

To ship a tool or a mock service use, for example, `package executable win64 mock examples/notes.bled --out notes.zip`. Use `--list` for a preview. `package check` checks the ZIP and executable structures, file list and notices. To rebuild from source, use `--compare`. Neither of these commands signs or approves a release. Mock execution uses no live database or listening port.

## Editing the compiler

- The compiler lives in `src/*.bled`. `--source-dir` reads the direct children in name order. `values/src/*.bled` implements integers, decimals, strings, containers, errors and tool execution state. Omitting `--values` selects the value source embedded in the current compiler.
- `package native` reads the sources and data once and builds a new executable from those bytes. It ignores an existing executable. Use this path to embed edited value sources in the next compiler. Templates for optional C and C++ exports come from the running compiler.
- `src/system/common.bled` and either `win64.bled` or `linux64.bled` implement the operating system interface. Neither a tool nor a value module can name raw addresses or select OS calls. The compiler accepts only its three embedded system sources. Review any changes to these in a trusted full source tree, then repeat the initial build. Review the Bled code and value sources you intend to run as well. These are local programs with file access. They run without a sandbox.

## Initial build from full source

Work from the root of `Bled-source` with CMake 3.20 or later and a C17 compiler. Use MSVC x64 on Windows or GCC or Clang on Linux. This initial build uses the generated C17 translator under `native/single/seed`. Normal rebuilds from a kit skip that step. The full comparison build also constructs a C++ VM and installs the same executable as `bin/bledc-native`.

~~~sh
cmake -S native/system -B build-system -DCMAKE_BUILD_TYPE=Release
cmake --build build-system --config Release --parallel 2
ctest --test-dir build-system -C Release --output-on-failure
cmake --install build-system --config Release --prefix local-kit
~~~

`system-seed` regenerates the initial C17 translator and value operations from Bled and compares them. `system-rebuild` reproduces the compiler executable. `system-selftest`, `system-sample` and `system-files` check existing service construction, tool input, output and failures, decimal boundaries, four-digit decimal and hexadecimal conversions, JSON byte classification and file creation.

## Local integer expressions and branches

After trying the existing reductions the compiler can keep up to four updated local variables and the loop counter in registers. This path accepts a strict upper bound, unit increments, a body of straight-line integer expressions and forward branches, and no calls or indexed access. A raw integer condition is false exactly at zero. Comparisons can feed a branch without writing a Boolean local. A comparison can also assign a fresh Boolean local and immediately branch on it when the loop has no other use of that local. The first assignment must be unconditional. The old value must be null at entry. The saved value retains its Boolean type, including after the loop. For a loop adding and subtracting the same integer expression on alternating indices, the compiler can subtract two prefix totals of even and odd pairs. This requires nonnegative bounds and an invariant operand up to 2^24, a bounded initial sum, a proof for all intermediate values, and enough instructions for both branches in their actual proportions. The last temporary value remains available. When the index is compared to an invariant, both arms can update the same total with constant steps or with the signed index. The compiler can count the matching indices or sum them and preserve the last saved Boolean or index. Existing reductions for direct comparisons keep priority. The invariant may be any tagged integer. The compiler clamps the cut to the interval. Index contributions require both endpoints in [-2^24, 2^24]. Constant steps of magnitude at most 2^24 allow any tagged endpoints up to 2^25 iterations apart. The starting sum must fit a signed 61-bit integer. The runtime checks these bounds and the precise instruction cost before committing the result. Otherwise it runs the ordinary loop.

A loop that adds a fixed integer offset to an index and subtracts it again can use a series sum when every intermediate integer fits its original representation. A repeated read of an unchanged string list can count both outcomes over one period of at most 4,096 entries. Both forms check the instruction budget and preserve the final index, temporary values and sum. An unsupported type, partial period shorter than one cycle, or an unsafe intermediate value uses the original instructions. The local and operand stack, integer tags, temporary lifetimes and arithmetic range are checked. Each iteration reserves its longest path and pays for only the statements executed. When fuel is low, the ordinary loop evaluates the next header. An arithmetic guard can discard the speculative work and restart the original code with the original state.

## Integer loops

This optimization applies to `compile win64 tool` and `compile linux64 tool` with integrated values. The compiler matches verified BTO1 instructions with a monotonic counter, an invariant limit, a fixed increment or decrement and optional accumulation. The optional fields `integer_loops` and `integer_loop_bytes` count emitted candidates and additional bytes. A candidate can take a fallback path at runtime.

Some increasing unit-step loops count matching iterations by interval. Remainder-based intervals require a nonnegative start and a positive period. The generated code checks the frame, immediate tags, arithmetic ranges and exact instruction costs along the taken branches before committing the result and budget. Failed proofs use individual checked steps or the original instructions. The limit remains three billion tool instructions. A small function selecting one of two values may be folded into the loop. The compiler checks the complete instruction sequence, arguments and return paths. The runtime checks stack space and call depth, charging for the original call and return as well as the selected path. Accumulated integer expressions can contain up to six operands and five binary operations. Each operation is checked in its original evaluation order. A sum of remainders over a nonnegative interval with a positive period may use full periods and a tail. A zero divisor or out-of-range intermediate result takes the original instruction path. Loops with external calls, custom `--values` modules, database fixtures and development launchers are excluded.

With an increasing unit-step index and an exclusive limit, the native backend can sum a scaled and shifted index or remainder. It preserves the distinction between (x + offset) * rate and x * rate + offset. A negative index gives a nonpositive remainder for either sign of the divisor. Bound the sum of magnitudes after each operation in source order, check intermediate and final values and retain the original instruction cost. If any proof fails, retry the original loop with unchanged locals and budget.

When a nonnegative index contributes a product of two remainders to the sum, native code can advance both positions from the initial remainders. It checks the periods, product bounds, count, accumulated value and original instruction cost. Unproved cases retain the original loop.
