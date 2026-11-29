"""Compare the same Rust source compiled natively and translated to Python via Bled."""
import json
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from bled.wasm_entry import core


def run(argv, cwd):
    if under_pressure():
        raise RuntimeError("memory pressure flag is set")
    result = run_capped([str(a) for a in argv], 2, 120, cwd=str(cwd))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}")
    return result.stdout.strip()


def main():
    source = ROOT / "examples" / "shipping" / "shipping.rs"
    amounts = [0, 1, 4998, 4999, 5000, 5001, 5002, 2**31 - 1, 2**31, 2**32 - 1]
    rng = random.Random(5000)
    amounts.extend(rng.randrange(2**32) for _ in range(64))
    print(run(["rustc", "--version"], ROOT))
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        native = work / ("shipping.exe" if os.name == "nt" else "shipping")
        wasm, unit, python = (work / ("shipping." + suffix) for suffix in ("wasm", "unit", "py"))
        rust = ["rustc", "--edition=2021", "-C", "opt-level=s", "-C", "panic=abort", source]
        run([*rust, "-o", native], work)
        run([*rust, "--crate-type=cdylib", "--target", "wasm32-unknown-unknown", "-o", wasm], work)
        cli = [sys.executable, "-X", "utf8", "-B", "-m", "bled", "wasm"]
        run([*cli, "translate", wasm, "-o", unit], ROOT)
        run([*cli, "to-python", unit, "--entry", "shipping_fee", "-o", python], ROOT)
        vm = core.VM(core.unpack(unit.read_bytes()))
        entry = vm.entry("shipping_fee")
        args = list(map(str, amounts))
        original = [int(line) for line in run([native, *args], work).splitlines()]
        # Ordinary isolated CPython loads only the generated file. No Bled runtime is supplied.
        driver = ("import json,runpy,sys; fee=runpy.run_path(sys.argv[1])['shipping_fee']; "
                  "print(json.dumps([fee(int(a)) for a in sys.argv[2:]]))")
        generated = json.loads(run([sys.executable, "-I", "-B", "-c", driver, python, *args], work))
        print("subtotal  Rust  Bled  Python")
        for i, (amount, ref, py) in enumerate(zip(amounts, original, generated, strict=True)):
            bled, = vm.call(entry, [amount])
            expected = 600 if amount < 5000 else 0
            if not (type(py) is int and expected == ref == bled == py):
                raise ValueError(f"subtotal {amount}: expected {expected}, Rust {ref}, Bled {bled}, Python {py}")
            if i < 10:
                print(f"{amount:10} {ref:4} {bled:5} {py:7}")
        print(f"{len(amounts)} inputs matched")


if __name__ == "__main__":
    main()
