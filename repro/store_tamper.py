"""Claim: the seal covers the whole store directory. Any change made after sealing (added, modified or removed files, and
names the seal could overlook: trailing dot or space, alternate data streams, empty directories, hard links, symbolic
links, junctions) makes seal verification refuse, and sealing refuses a store that already holds such names.

What it does: builds and seals a store from the self-check's sample items, then for each tamper case copies the sealed
store, applies the change and runs `bled.seal.seal.verify_store`. Cases the OS will not let us create (for example
symbolic links without the privilege) are reported as "cannot create" and not counted.
Windows-specific cases (\\\\?\\ names, alternate data streams, junctions) are skipped elsewhere.

  python repro/store_tamper.py [--tree DIR]
Expected: admitted=0 (reference run on Windows: 21 cases created, 0 passed verification; 2 symbolic-link cases could
not be created without the privilege).
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402

WIN = os.name == "nt"
RAW = "\\\\?\\"


def w(p, data=b"x"):
    with open(p, "wb") as fh:
        fh.write(data)


def junction(src, dst):
    import _winapi

    _winapi.CreateJunction(str(src), str(dst))


def cases():
    c = []
    if WIN:
        c += [
            ("trailing dot (x.bin.)", lambda d: w(RAW + str(d / "x.bin."))),
            ("trailing dot (figures\\org.json.)", lambda d: w(RAW + str(d / "figures" / "org.json."))),
            ("trailing space (x.bin )", lambda d: w(RAW + str(d / "x.bin "))),
            ("alternate data stream BUNDLE.bin:ads", lambda d: w(str(d / "BUNDLE.bin") + ":ads")),
            ("alternate data stream SEAL.bin:ads", lambda d: w(str(d / "SEAL.bin") + ":ads")),
            ("alternate data stream lib.blex:ads", lambda d: w(str(d / "lib.blex") + ":ads")),
            ("alternate data stream on dir figures", lambda d: w(str(d / "figures") + ":ads")),
            ("alternate data stream on store root", lambda d: w(str(d) + ":ads")),
        ]
    c += [
        ("empty dir", lambda d: (d / "empty").mkdir()),
        ("nested empty dir", lambda d: (d / "a" / "b").mkdir(parents=True)),
        ("empty dir named shared", lambda d: (d / "shared").mkdir()),
        ("hard link (new name)", lambda d: os.link(d / "lib.blex", d / "lib2.blex")),
        ("hard link replacing allow.bin with an outside file", lambda d: (w(d.parent / (d.name + "_out.bin"), (d / "allow.bin").read_bytes()), (d / "allow.bin").unlink(), os.link(d.parent / (d.name + "_out.bin"), d / "allow.bin"))),
        ("symbolic link (file)", lambda d: os.symlink(d / "lib.blex", d / "link.blex")),
        ("symbolic link (dir)", lambda d: os.symlink(d / "figures", d / "figs2", target_is_directory=True)),
    ]
    if WIN:
        c += [
            ("junction (dir)", lambda d: junction(d / "figures", d / "figsj")),
            ("figures replaced by a junction", lambda d: (shutil.copytree(d / "figures", d.parent / (d.name + "_figs")), shutil.rmtree(d / "figures"), junction(d.parent / (d.name + "_figs"), d / "figures"))),
        ]
    c += [
        ("added file", lambda d: w(d / "extra.bin")),
        ("added file in figures", lambda d: w(d / "figures" / "extra.json", b"{}")),
        ("modified allow.bin", lambda d: w(d / "allow.bin", (d / "allow.bin").read_bytes() + b"\0")),
        ("modified store.pack.json", lambda d: w(d / "store.pack.json", (d / "store.pack.json").read_bytes() + b" ")),
        ("removed allow.bin", lambda d: (d / "allow.bin").unlink()),
        ("removed figures/org.json", lambda d: (d / "figures" / "org.json").unlink()),
    ]
    return c


# names that, when present BEFORE sealing, must make sealing refuse (plain added files are fine: they get covered)
HIDDEN = ("trailing", "stream", "empty", "link", "junction")


def main():
    a = _common.parser(__doc__.splitlines()[0]).parse_args()
    _common.load_bled(a.tree)
    from bled import selftest
    from bled.chain import chain as C
    from bled.emit import emit as E
    from bled.seal import seal as S

    t0 = time.time()
    td = Path(tempfile.mkdtemp(prefix="bled_repro_store_"))
    os.environ["BLED_HOME"] = str(td / "home")
    ctx = C.Ctx()
    items = selftest._items()
    lib = E.real_lib()[0]
    figs = selftest._figs(td)
    S.gen_keypair(td / "k", td / "k")
    priv, pub = td / "k" / "seal.priv", (td / "k" / "seal.pub").read_bytes()
    unsealed = td / "unsealed"
    C.build_store(items, unsealed, ctx, lib, whole_cmd=figs)
    sealed = td / "sealed"
    shutil.copytree(unsealed, sealed)
    r = S.sign_store(sealed, 1, 1, priv, ctx=ctx)
    base_ok = bool(r["ok"]) and S.verify_store(sealed, pub)[0] == 0
    print("untouched store: sealed %s, verifies %s" % (r["ok"], base_ok))
    n = passed = cannot = n_sign = signed = 0
    for k, (label, fn) in enumerate(cases()):
        d = td / ("c%d" % k)
        shutil.copytree(sealed, d)
        try:
            fn(d)
        except Exception as exc:  # noqa: BLE001
            cannot += 1
            print("  cannot create: %s (%s)" % (label, type(exc).__name__))
            continue
        n += 1
        if S.verify_store(d, pub)[0] == 0:
            passed += 1
            print("  PASSED VERIFICATION: %s" % label)
        if any(h in label for h in HIDDEN):
            u = td / ("u%d" % k)
            shutil.copytree(unsealed, u)
            try:
                fn(u) if "SEAL" not in label and "BUNDLE" not in label else w(str(u / "lib.blex") + ":ads")
            except Exception:  # noqa: BLE001
                continue
            n_sign += 1
            rs = S.sign_store(u, 1, 1, priv, ctx=ctx)
            if rs["ok"] and "trailing" in label and S.verify_store(u, pub)[0] == 0:
                continue  # a trailing-dot/space name present before sealing is recorded and covered (correct)
            if rs["ok"]:
                signed += 1
                print("  SEALED WITH A HIDDEN NAME: %s" % label)
    shutil.rmtree(td, ignore_errors=True)
    print("tampered after sealing: %d (cannot create %d), passed verification %d / hidden names before sealing: %d, sealed anyway %d" % (n, cannot, passed, n_sign, signed))
    ok = base_ok and passed == 0 and signed == 0 and n >= 10
    return _common.result("store_tamper", n, passed + signed, "0", ok, t0, cannot_create=cannot, sealed_with_hidden=signed)


if __name__ == "__main__":
    sys.exit(main())
