# Compare BSL1 payloads and public signatures

[日本語](public.ja.md) · [Getting started](../README.md) · [Runtime tables](guard.md)

These commands regenerate the bytes that Bled places under a signature and check existing, detached Ed25519 signatures. They have no private key handling, key generation, signing, complete store verification or execution approval. Results include `approved: false` and `store_checked: false`.

## Generate and compare an unsigned payload

```powershell
.\bin\bledc.exe compile examples\notes --out notes-build
.\bin\bledc.exe seal payload examples\notes --candidate notes-build --version 12 --floor 8 --out review.bsl1
.\bin\bledc.exe seal inspect review.bsl1
.\bin\bledc.exe seal compare examples\notes review.bsl1 --candidate notes-build --version 12 --floor 8 --minimum 10
```

`payload` checks and recompiles the project, then writes 120 unsigned bytes to a new file. With `--candidate` the compiler checks the specified unsigned output directory against its regenerated contents. `compare` regenerates and compares all 120 bytes, including the version and floor you specified.

- `--version` and `--floor` take decimal values from 0 to 18,446,744,073,709,551,615 with no extra leading zeros. The floor cannot exceed the version. JSON reports use decimal strings to preserve precision.
- `--minimum` is a separate lower bound supplied by the comparing party. It defaults to zero. A version bound and the validity of a signature require separate checks.
- `inspect` reads the structure of a 120-byte payload or 184-byte BSL1 record. An additional 64-byte field sets `has_signature_field` to true. It makes no signature check and reports `signature_checked` as false. Never use this information to approve a release.

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 4 | BSL1 |
| 4 | 8 | Version |
| 12 | 8 | Floor |
| 20 | 32 | Bundle SHA-256 |
| 52 | 32 | Shared library SHA-256 |
| 84 | 32 | SQL expression and argument name SHA-256 |
| 116 | 4 | Operation count |

Integers are big-endian. The expression digest follows operation number and expression key order, preserving SQL arrays, argument names and the original JSON whitespace convention.

## Check an existing detached signature

```powershell
.\bin\bledc.exe seal signature public.bin message.bin signature.bin
```

Supply the public key (32 bytes), message (0 through 1,048,576 bytes) and signature (64 bytes) as raw binary files. The algorithm is pure Ed25519. PEM, hexadecimal text, Ed25519ctx and Ed25519ph are unsupported. Exit codes are 0 for a match, 1 for a mismatch and 2 for invalid files or arguments. The caller must independently establish trust in the public key and check the complete file set.

This research implementation ports the verification path of `seal/ed25519_ref.py`. It follows [RFC 8032 §5.1.7](https://www.rfc-editor.org/rfc/rfc8032#section-5.1.7) with an additional non-identity, prime-order subgroup check on the public key. SHA-512 follows [FIPS 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final). The [test vectors](../tests/public-vectors.json) contain only the public keys, messages and signatures from [RFC 8032 §7.1](https://www.rfc-editor.org/rfc/rfc8032#section-7.1). Internal operations have data-dependent timing. Never use secret inputs. No third party has audited this port. Keep the existing independent checks and approval procedure.
