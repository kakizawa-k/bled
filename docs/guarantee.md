# Guarantee: only binaries that match their contract and diagrams run

The word is "guarantee" in the sense of a chain of checks and a signature. It is not a proof. Every claim below is a count over a finite list of checks written by the same kind of agent that built the system.

## The chain

```
contract + flow part (diagram) + shared table
   -> emitter -> mouth binary
   -> bundle of checks (10 stages) : a mouth that fails any stage, or cannot be read, does not enter. A mouth also has to be byte for byte the binary the emitter makes again from the current contract and flow
        (contract, flow, inheritance, conformance, audit flow, audit of the mouth, gates, allow table)
        + for a set of mouths: the whole-system figure check, in both directions (every contract against the figures, and every figure element against the contracts; if no figure exists the result says so and the store cannot be sealed; if it fails, nothing is written)
   -> store -> sealing tool
        the sealing tool re-runs every check from the store's contents; it does not trust the build's report
        it derives the route table and the allow table from the contracts
        -> bundle -> signature over bundle hash, library hash, version, floor and the SQL fingerprint of the expressions
   -> runtime build: the Python side verifies the seal first; a failed seal means no build
   -> at start of each worker, in machine code: signature, version >= floor inside the seal, version >= floor inside the code, bundle hash, library hash. Any mismatch: the worker does not load.
```

## The seal

- Ed25519 (RFC 8032). The signature is made with OpenSSL; verification runs in the runtime's machine code. The verifying side holds only the public key, so it cannot mint seals. A keyed-hash (HMAC) seal was rejected for this reason: whoever can verify could forge.
- The **floor** (versions older than this are not loaded) lives in two places: inside the signed seal, and as an immediate value in the executable's code, put there at build time. Nothing the starting party controls (environment variable, argument, file) can lower it.
- The bundle contains the route table, the route strings, the mouth binaries and the allow table, in the runtime's own data layout. The route and allow tables are derived from contracts. Changing any byte of a sealed bundle without the key stops it loading, as do removing one entry, adding one, pointing a route at another mouth, or widening the allow table.
- Not chosen: a stateful hash-based scheme (a reused leaf allows forgery), RSA and ECDSA (larger code, less direct to cross-check), and inheriting libsodium (the available C compiler targets only WebAssembly, so no path to x86-64 machine code).
- Test keys only exist so far. Custody of the real secret key is not designed. Rolling back to an older version is stopped only through the floor, and the floor's expiry is an open question. Ten remaining trust roots are listed in the design document that will accompany the code.

## Results (coordinator re-run, seed 73519, 2026-11-27)

34 lines passed, 1 failed, 1 finding.

| Line | Result |
|---|---|
| G1a: mouths passing conformance enter the chain | **FAIL**: 35 of 42 enter. The 7 that do not (6 fail a contract check that says a write-type mouth must have a success branch that calls a write expression; 1 fails another contract check) are mouths that a check never called before this work now rejects. It is not yet decided whether those contracts are wrong or the check is too strict |
| G1c: faults in the binary side | 36 seeded, 0 entered |
| G1d: faults in the contract side | 40 seeded, 0 entered |
| G2a: binaries that call expressions their contract does not list | 30, all rejected; the allow table is built from the contract |
| G2b: binaries placed without the build do not load | 24 placed, none loaded in the builder's run†; **the database-backed half was not run** |
| G3: binaries with the gate removed | 140, all rejected |
| G4a: machine-code Ed25519 vs OpenSSL | 1,000 valid and 1,000 invalid signatures, 0 differences |
| G4b: public test vectors | 1,024 |
| G4c: situations in which a seal must not load | 10 kinds × 20, all refused |
| G6: faults in the chain itself | 31 seeded, all caught |
| G9: speed after / before | 1.0000 |
| Finding | Statements for branches a mouth does not implement are checked by nothing: of 10 contracts with that statement's status code changed, 9 were admitted |

**The conformance hole (found 2026-11-27 afternoon) is closed.** The path-by-path comparison (conformance) did not look at every instruction of the binary, so a rewritten constant or condition of a flow could leave the original binary passing (2 mouths: 5 constants, 2 conditions; before the change, 524 of 5,026 flow rewrites passed over 41 mouths, 92 after a first change). What admits a binary now: (1) at admission and again at sealing, **only a binary that is byte for byte the one the emitter makes again from the current contract and flow** passes; (2) the emitter puts a 32-byte SHA-256 over contract, flow and expression numbers (without the `note` and `why` fields, independent of key order and white space) into the binary, so changing the source in one place changes the binary the emitter makes; (3) the path-by-path comparison stays as a second, independent check. Evidence (coordinator re-run, full count on the current tree): **34,919 rewrites** of values of the contracts and flows of 23 sample operations (6 + 14 + 3 with a range on a body field) (text added or removed, a number by one, a boolean flipped, null, a key removed or renamed, a list element removed, swapped or repeated, a step removed or swapped, a condition inverted, a called expression replaced, arguments reordered), each entered together with the original binary: **0 passed**. With the equality stage taken out: 2,117 pass (the line is red when the check is removed). The emitter is a fixed function (the same binary hash from other processes, hash seeds and working directories). Not rejected by mistake: the samples, 1 template and 240 variants all pass. Cost: one check of one mouth takes 1.07 to 1.17 times as long as before the match was added† (it was 2.04 times before a stage that could not be shown to matter was removed; the fingerprint and the form check cover the same values). A separate line (strengthening the path-by-path comparison itself, against 41 mouths made from an original product; coordinator re-run): of 43,878 rewrites (12 kinds 5,026, every value 38,852) 524 passed before and 228 after, all of the same meaning by a brute-force over the branch directions (none left unshown); of 16,905 values outside the vocabulary 0 passed; 7 of 7 versions with one condition wrong are found. It is not in the public tree yet.

Builder's report, not re-run†: Ed25519 verification is 638 instructions and 0.17 ms.

## An independent attempt to break it

A reader that had not built the chain tried to break it (2026-11-27: the chain 17:05 to 17:25, the database side 17:05 to 17:14). It is written down here as it came out, because it is how this project checks itself: someone other than the builders tries to break it, the breaks are published, they are closed, and the same attempt is made again.

**The core was not broken.** 37,288 rewrites of values of contracts, flows and expression numbers, each entered together with the original binary: 0 passed. About 98 attacks.

**Around the core, 6 breaks, each reproduced twice:**

| id | what broke | state |
|---|---|---|
| P01 | A binary placed as `shared` entered the sealed bundle without passing the checks | repaired; confirmation in progress (the coordinator has not re-run it) |
| P06 | A runtime executable could be built by calling the build tool directly for a bundle with no seal, and it ran | closed: the build tool refuses a list of mouths with no seal before it writes the executable (coordinator re-run, new tests: 28 in all for the seal, the figures, the runtime and the instructions) |
| P03 | A shared library that differs from the right one was accepted | closed: only a library that equals, to the byte, one rebuilt from the current package is accepted, and the fingerprint of each mouth carries the table of part names. 21 different libraries passed before, 0 now; 521 rewrites of single bytes of the library (whole range): 0 passed; 6 mouths built for an old library are refused by the match to a re-emit |
| P04 | The id of a contract is 32 bits wide; two contracts whose ids collide were merged into one in the bundle | repaired; confirmation in progress |
| P02 | An environment variable could replace the version floor of the seal and overwrite the key | closed: the roots of trust are arguments of the building side only. A table lists every place of the public tree that reads an environment variable: 0 of them can weaken the checks of the chain, the seal or the runtime (a test fails when a variable that is not in the table appears) |
| P05 | The tool that builds the runtime read values from files outside the seal | closed: before building, it checks every seal in the place, and reads nothing from a file outside the seal. The 6 assertions used for checking input were made ordinary checks |

**Self-test misses:** breaking any of 6 stages of the chain (gates, allow table, the re-run at sealing, the result of the whole figures, route, expressions of `shared`) left the self-test green. Repaired; confirmation in progress.

**The database-side guard: 1 break** (reproduced twice). A mouth's role could put in a statement that moves forward the time of the constraint check, and a write without the declared audit was then committed. Closed (coordinator re-run, 17:31 to 17:39): the request row holds a mark "an expression is running"; the check at commit refuses when it ran in that time, so moving the check forward or putting it later changes nothing. 197 attack kinds (5 kinds that shift the time of the check were added): 0 got through; with the net removed 52 get through; 15 faulty versions, all 15 found (including one with the added check removed); rewriting one field of the contract at a time, 93 ways: unnoticed 24 → 0; the text of the expressions that enter the database is made from the contract too, and 62 databases with a changed text were all found; 10 tests. Findings seen once each: a large object remains for the next connection; a function that writes to the write-ahead log; a session lock that remains; a notification function; row-count statistics that include other tenants can be read. Doubts: the attack verdict may not look at the kind of error; the attacks were about 30 kinds (the line was 40). Not implemented yet: the functions the mouth's role may run limited to the allowed ones; counting the verdict by the kind of error; aims at races between two or more connections; the case where something is put in before a two-phase commit.

**What is not yet shown.** A second independent read, on the tree after these repairs, is running and has no result. The repairs marked "confirmation in progress" are the builders' repairs; this document does not call them closed.

## Not implemented yet

Database-backed placement check (G2b second half); a check for statements about unimplemented branches; rollback protection through a seal expiry; the database refusing a mouth's call by a per-mouth allow table (the same thing as putting the operation into the request route of `docs/architecture.md`); the declaration for a success that writes nothing (`effect: none`) in the public package (6 mouths do not enter without it; a prepared difference exists); fixing the 7 contracts of G1a (the same lines as above: 35 of 42 enter).
