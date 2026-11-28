"""Assemble and execute scalar machine observations with a fixed word ABI."""

from bled.ingest.observe import Plan
from bled.ingest.scalar_machine import FEE_MAX, INPUT_RANGES, TARGETS, WORKGROUP_MAX, emit
from bled.measure.memcap import guard_input
from layer2_reference import MissingReference
from layer3_embedded import target_run
from layer3_predicate_machine import runtime


WORD = 2**32
SIGNED = {"subtract", "counter"}


def execute(target, source, kind, inputs):
    """Reject noncanonical register results before interpreting their values."""
    guard_input(source, 4096, "scalar assembly")
    lo, hi = INPUT_RANGES[kind]
    if len(inputs) > 4096 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError(f"expected at most 4096 {kind} inputs between {lo} and {hi}")
    words = [x % WORD for x in inputs]
    try:
        values = target_run(target, kind, source, words)
    except ImportError as exc:
        raise MissingReference("unicorn") from exc
    if len(values) != len(inputs) or any(type(x) is not int or not 0 <= x < WORD for x in values):
        raise ValueError(f"{target}: expected a canonical 32-bit word in the whole result register")
    if kind in SIGNED:
        return [x if x < WORD // 2 else x - WORD for x in values]
    if kind == "bounded-predicate":
        if any(x not in (0, 1) for x in values):
            raise ValueError(f"{target}: expected a Boolean result word")
        return [x == 1 for x in values]
    maximum = FEE_MAX if kind == "fee" else WORKGROUP_MAX * hi
    if any(x > maximum for x in values):
        raise ValueError(f"{target}: {kind} result is outside the supported range")
    return values


def controls():
    """Check signed and immediate boundaries plus arithmetic and ABI faults."""
    cap = 2**30
    maximum = 2**31 - 1
    cases = [
        ("subtract", {"n": cap - 1}, [-cap, -1, cap - 1, cap], [-maximum, -cap, 0, 1]),
        ("counter", {"n": cap - 1}, [-cap, -1, 0, cap], [-1, cap - 2, cap - 1, maximum]),
        ("subtract", {"n": 2048}, [-1, 0, 2048, 2049], [-2049, -2048, 0, 1]),
        ("counter", {"n": 65536}, [-65537, -65536, 0], [-1, 0, 65536]),
        ("fee", {"n": 2048, "op": ">=", "yes": 0, "no": 2047}, [0, 2047, 2048, maximum], [2047, 2047, 0, 0]),
        ("fee", {"n": maximum - 1, "op": ">", "yes": 2047, "no": 0}, [0, maximum - 1, maximum], [0, 0, 2047]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 1, 15], [False, False, True, True, True]),
        ("bounded-predicate", {"n": 15, "op": ">"}, [-16, 0, 14, 15], [False, False, False, False]),
        ("invocations", {"n": 1}, [0, 1, 255, 256], [0, 1, 255, 256]),
        ("invocations", {"n": 15}, [0, 1, 255, 256], [0, 15, 3825, 3840]),
    ]
    wrong_boolean = {"x86": "or eax, 256\n", "arm": "orr w0, w0, #0x100\n", "riscv": "ori a0, a0, 256\n"}
    for target in sorted(TARGETS):
        for kind, args, inputs, expected in cases:
            code = emit(Plan(kind, args), target)
            if execute(target, code, kind, inputs) != expected:
                raise ValueError(f"{target}: incorrect {kind} observation for {args}")
        # The wrong operator must change the value at the equality boundary.
        strict = emit(Plan("fee", {"n": 7, "op": ">", "yes": 0, "no": 6}), target)
        inclusive = emit(Plan("fee", {"n": 7, "op": ">=", "yes": 0, "no": 6}), target)
        if (execute(target, inclusive, "fee", [6, 7, 8]) != [6, 0, 0]
                or execute(target, strict, "fee", [6, 7, 8]) != [6, 6, 0]):
            raise ValueError(f"{target}: failed to detect the fee equality mutation")
        code = emit(Plan("counter", {"n": 7}), target)
        if execute(target, code, "subtract", [0, 7, 8]) == [-7, 0, 1]:
            raise ValueError(f"{target}: failed to detect replacing subtraction with addition")
        code = emit(Plan("bounded-predicate", {"n": 0, "op": ">="}), target)
        try:
            execute(target, code + wrong_boolean[target], "bounded-predicate", [-16, -1, 0, 15])
        except ValueError as exc:
            if "Boolean result word" not in str(exc):
                raise
        else:
            raise ValueError(f"{target}: invalid Boolean was accepted")

    if execute("arm", "lsr x0, x0, #32\n", "subtract", [-cap, -1, 0, cap]) != [0, 0, 0, 0]:
        raise ValueError("AArch64: input was sign-extended beyond its 32-bit word")
    # A sign-extended X0 has the correct low bits but violates the word ABI.
    code = emit(Plan("subtract", {"n": 7}), "arm") + "sxtw x0, w0\n"
    try:
        execute("arm", code, "subtract", [-1, 0])
    except ValueError as exc:
        if "canonical 32-bit word" not in str(exc):
            raise
    else:
        raise ValueError("AArch64: a noncanonical result register was accepted")
