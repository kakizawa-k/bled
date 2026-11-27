# Concept: contract and diagrams

## Why not code

A model can write a request handler in seconds. It can also write the tests for it, and a confident summary that everything passes. Review time, not writing time, is what runs out. Bled therefore moves the source of truth out of the code: the code (a binary) is derived from, and checked against, a contract and diagrams that people can read.

## The two parts are one

- **Contract**: text describing one unit (one operation). It lists the inputs and their checks, who may call it, which expressions it calls and in what order, its branches, how the response is assembled, and the promises visible from outside (the tables it reads and writes, the outward effects, the audit records it produces).
- **Diagrams**: four whole-system figures covering what a single contract cannot hold: structure and ownership, relations, correlation, and dependency. The contracts and the figures are one pair: the operation contracts and one world contract have to say the same as the figures, and a machine checks it before anything is sealed (`reference_figures`).
- Together they describe the software from top to bottom in text and figures. They are the trust root: they are what a binary is checked against.

**Names are assigned by machine.** Neither part holds function names. Stable identifiers are numbered automatically, so renaming cannot silently change what a contract refers to.

## What "the same system" means

The check that a new system may replace an old one is: touch both in the same way, and get the same results. The old system, the contract and the diagrams are the yardstick. Branches that no input touched are unchecked, so agreement on inputs is not equivalence; `docs/measurement_rules.md` says how the gaps are measured.

## Two paths

| Path | Steps | Use |
|---|---|---|
| Required path | Write the contract and diagrams for a requirement; a model writes a binary with the same behaviour; check that results are the same | New development, and migration |
| Machine path | Derive contract and diagrams from the existing system; the translating compiler takes a copy from the existing code, guided by them; check that results are the same | Moving an existing system |

If the decompiler can turn Bled into a language, the reverse direction also exists, so that a backend can mix languages or move between them through Bled. The measurable question for the machine path is not whether Bled runs, but how accurate the derived contract and diagrams, and the translating compiler, can be made. See `docs/whole_figures.md` and `docs/translate.md`.

## Producing contracts and diagrams from an existing system

The aim is that a machine derives 80 to 90%, scripts raise it to 100%, and a model writes at most 10%. Material: records of running the original system with machine-made inputs, the tests, and the code. Run records are the main source because reading code alone misses effects (for example, writes performed by triggers). Scripts written by a model, and fields written directly by a model, are counted separately.
