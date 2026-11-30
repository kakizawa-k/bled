"""Exercise the Rust order CLI with its native and Bled-generated shipping implementations."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from discount_shipping import ENTRY, order_cases
from rust_shipping import ROOT, run
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


def build(work):
    example = ROOT / "examples" / "shipping"
    order = work / ("order.exe" if os.name == "nt" else "order")
    wasm, unit, module = (work / ("fee." + suffix) for suffix in ("wasm", "unit", "py"))
    run(["rustc", "--edition=2021", example / "order.rs", "-o", order], work)
    run(["rustc", "--edition=2021", "--crate-type=cdylib", "--target", "wasm32-unknown-unknown",
         "-C", "opt-level=s", "-C", "panic=abort", example / "shipping.rs", "-o", wasm], work)
    cli = [sys.executable, "-X", "utf8", "-B", "-m", "bled", "wasm"]
    run([*cli, "translate", wasm, "-o", unit], ROOT)
    run([*cli, "to-python", unit, "--entry", ENTRY, "-o", module], ROOT)
    return order, module


def expect_error(order, python, module, expected):
    if under_pressure():
        raise RuntimeError("memory pressure flag is set")
    result = run_capped([str(arg) for arg in (order, "python", "5100", "101", python, module)],
                        2, 15, cwd=str(order.parent))
    if result.returncode != 1 or result.stdout or result.stderr.strip() != expected:
        raise ValueError(f"expected exit 1, no receipt and {expected}; got {result}")
    print(f"{expected}: exit 1, no receipt")


def main():
    cases = order_cases()
    with TemporaryDirectory(prefix="bled order ") as tmp:
        work = Path(tmp)
        order, module = build(work)
        for subtotal, discount in cases:
            net = max(0, subtotal - discount)
            fee = 0 if net >= 5000 else 600
            expected = f"fee_yen={fee} total_yen={net + fee}"
            for backend, trailing in [("native", []), ("python", [sys.executable, module])]:
                actual = run([order, backend, subtotal, discount, *trailing], work)
                if actual != expected:
                    raise ValueError(f"{backend} {subtotal=} {discount=}: {expected=}, {actual=}")
            if subtotal == 5100 and discount in (99, 100, 101, 5101):
                print(f"{subtotal=} {discount=}: {expected}")
        print(f"{len(cases)} orders matched the expected receipt through both backends")
        expect_error(order, work / "absent-python", module, "shipping_python_start_failed")
        expect_error(order, sys.executable, work / "absent-module.py", "shipping_python_call_failed")
        probe = work / "probe.py"
        probe.write_text(f"def {ENTRY}(a, d): return 'invalid'\n", encoding="utf-8")
        expect_error(order, sys.executable, probe, "shipping_python_invalid_reply")
        # A distinct fee proves the order really uses the worker reply for both fields.
        probe.write_text(f"def {ENTRY}(a, d): return 17\n", encoding="utf-8")
        receipt = run([order, "python", 5100, 101, sys.executable, probe], work)
        if receipt != "fee_yen=17 total_yen=5016":
            raise ValueError(f"substituted fee did not reach receipt: {receipt}")
        print("substituted fee reached the receipt: " + receipt)


if __name__ == "__main__":
    main()
