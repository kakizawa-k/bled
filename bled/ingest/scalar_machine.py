"""Emit straight-line integer operations for x86-32, AArch64, and RV32I.

Input and result are canonical 32-bit words in EAX, X0, or A0, with the
upper half of X0 zero. Signed values use 32-bit two's complement. The
block ends at the next instruction and may use flags, W1/W2, or T0.
"""

from .observe import Plan
from .predicate_machine import TARGETS, emit as emit_predicate


INPUT_RANGES = {
    "subtract": (-(2**30), 2**30),
    "counter": (-(2**30), 2**30),
    "fee": (0, 2**31 - 1),
    "bounded-predicate": (-16, 15),
    "invocations": (0, 256),
}
FEE_MAX = 2047
WORKGROUP_MAX = 15


def _arithmetic(target, instruction, n):
    if target == "x86":
        return f"{instruction} eax, {n}\n"
    if target == "arm":
        return (f"movz w1, #{n & 0xffff}\nmovk w1, #{n >> 16}, lsl #16\n"
                f"{instruction} w0, w0, w1\n")
    # The low ADDI field is signed, so its carry belongs in the high field.
    high = (n + 0x800) >> 12
    low = n - (high << 12)
    return f"lui t0, {high}\naddi t0, t0, {low}\n{instruction} a0, a0, t0\n"


def _fees(target, yes, no):
    delta = yes - no
    # The comparison leaves a 0/1 selector. Calculate no + selector * delta.
    if target == "x86":
        return f"imul eax, eax, {delta}\nadd eax, {no}\n"
    if target == "arm":
        return f"mov w1, #{delta}\nmov w2, #{no}\nmadd w0, w0, w1, w2\n"
    return f"sub a0, zero, a0\nandi a0, a0, {delta}\naddi a0, a0, {no}\n"


def _invocations(target, n):
    if target == "x86":
        return f"imul eax, eax, {n}\n"
    if target == "arm":
        return f"mov w1, #{n}\nmul w0, w0, w1\n"
    if n == 1:
        return "addi a0, a0, 0\n"
    # Starting with the first (always set) bit, double the partial product
    # and add the original operand for each remaining set bit.
    instructions = ["addi t0, a0, 0"]
    for bit in bin(n)[3:]:
        instructions.append("slli a0, a0, 1")
        if bit == "1":
            instructions.append("add a0, a0, t0")
    return "\n".join(instructions) + "\n"


def emit(plan, target):
    """Emit one bounded integer observation, or return None if unsupported."""
    kind, args = plan.kind, plan.args
    if target not in TARGETS or kind not in INPUT_RANGES:
        return None
    n = args.get("n")
    if type(n) is not int:
        return None
    if kind in ("subtract", "counter"):
        if args.keys() == {"n"} and 0 <= n < 2**30:
            return _arithmetic(target, "sub" if kind == "subtract" else "add", n)
    elif kind == "invocations":
        if args.keys() == {"n"} and 1 <= n <= WORKGROUP_MAX:
            return _invocations(target, n)
    elif kind == "bounded-predicate":
        if args.keys() == {"op", "n"} and 0 <= n <= 15:
            return emit_predicate(Plan("predicate", args), target)
    elif args.keys() == {"op", "n", "yes", "no"}:
        yes, no = args["yes"], args["no"]
        if all(type(fee) is int and 0 <= fee <= FEE_MAX for fee in (yes, no)):
            comparison = emit_predicate(Plan("predicate", {"op": args["op"], "n": n}), target)
            if comparison is not None:
                return comparison + _fees(target, yes, no)
    return None
