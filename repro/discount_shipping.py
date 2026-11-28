"""Compare native, Bled VM and standalone Python fees from the Rust and C sources."""
import argparse
import json
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

from rust_shipping import ROOT, run
from bled.wasm_entry import core


ENTRY = "discounted_shipping_fee"
U32_MAX = 2**32 - 1
EDGES = [(0, 0), (1, 2), (4999, 0), (5000, 0), (5001, 0), (5100, 99),
         (5100, 100), (5100, 101), (5100, 5100), (5100, 5101), (0, U32_MAX),
         (U32_MAX, U32_MAX - 5000), (U32_MAX, U32_MAX - 4999), (2**31, 0)]


def build(work, language, clang):
    example = ROOT / "examples" / "shipping"
    suffix = ".dll" if os.name == "nt" else ".dylib" if sys.platform == "darwin" else ".so"
    library, wasm = work / (language + suffix), work / (language + ".wasm")
    if language == "Rust":
        compiler = ["rustc", "--edition=2021", "--crate-type=cdylib", "-C", "opt-level=s",
                    "-C", "panic=abort", example / "shipping.rs"]
        run([*compiler, "-o", library], work)
        run([*compiler, "--target", "wasm32-unknown-unknown", "-o", wasm], work)
    else:
        compiler = [clang, "-std=c11", "-Os", example / "shipping.c"]
        run([*compiler, "-shared", "-o", library], work)
        run([*compiler, "--target=wasm32-unknown-unknown", "-ffreestanding", "-nostdlib",
             "-Wl,--no-entry", "-Wl,--export=" + ENTRY, "-o", wasm], work)
    return library, wasm


def compare(work, language, clang, cases):
    library, wasm = build(work, language, clang)
    unit, python = wasm.with_suffix(".unit"), wasm.with_suffix(".py")
    cli = [sys.executable, "-X", "utf8", "-B", "-m", "bled", "wasm"]
    run([*cli, "translate", wasm, "-o", unit], ROOT)
    run([*cli, "to-python", unit, "--entry", ENTRY, "-o", python], ROOT)
    # Separate processes keep the native library lifetime local and check that
    # the generated module imports and runs in ordinary isolated CPython.
    outputs = []
    for artifact, loader in [
            (library, "import ctypes; f = getattr(ctypes.CDLL(path), name); "
                      "f.argtypes = [ctypes.c_uint32, ctypes.c_uint32]; f.restype = ctypes.c_uint32"),
            (python, "import runpy; f = runpy.run_path(path)[name]")]:
        driver = ("import json, sys; path, name, pairs = sys.argv[1:]; " + loader +
                  "; print(json.dumps([f(a, d) for a, d in json.loads(pairs)]))")
        values = run([sys.executable, "-I", "-B", "-c", driver, artifact, ENTRY, json.dumps(cases)], work)
        outputs.append(json.loads(values))
    vm = core.VM(core.unpack(unit.read_bytes()))
    entry = vm.entry(ENTRY)
    return [(native, vm.call(entry, [a, d])[0], generated)
            for (a, d), native, generated in zip(cases, *outputs, strict=True)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clang", default="clang", help="Clang executable with native and wasm32 targets")
    args = parser.parse_args()
    rng = random.Random(5100)
    cases = EDGES.copy()
    for _ in range(64):
        subtotal = rng.randint(5002, U32_MAX)
        cases.append((subtotal, subtotal - rng.randint(4998, 5002)))
        cases.append((rng.randint(0, U32_MAX), rng.randint(0, U32_MAX)))
    print(run(["rustc", "--version"], ROOT))
    print(run([args.clang, "--version"], ROOT).splitlines()[0])
    with TemporaryDirectory() as tmp:
        results = [compare(Path(tmp), language, args.clang, cases) for language in ("Rust", "C")]
    print("subtotal  discount  Rust/native VM Python  C/native VM Python")
    for i, ((subtotal, discount), rust, c) in enumerate(zip(cases, *results, strict=True)):
        expected = 0 if max(0, subtotal - discount) >= 5000 else 600
        if any(type(v) is not int or v != expected for v in (*rust, *c)):
            raise ValueError(f"{subtotal=} {discount=} {expected=} Rust {rust} C {c}")
        if i < len(EDGES):
            print(subtotal, discount, *rust, *c)
    print(f"{len(cases)} input pairs matched all six results and the fee rule")


if __name__ == "__main__":
    main()
