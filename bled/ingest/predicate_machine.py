"""Emit a nonnegative int32 comparison as a straight-line instruction block.

The caller supplies the operand in EAX (x86-32), W0 (AArch64), or A0
(RV32I). The block leaves exactly 0 or 1 in EAX, X0, or A0 respectively
and ends at the next instruction. AArch64 also clobbers W1 and NZCV,
RV32I clobbers T0, and x86-32 modifies flags.
"""


TARGETS = frozenset({"x86", "arm", "riscv"})


def emit(plan, target):
    """Return LLVM assembly for one supported comparison, or None."""
    if target not in TARGETS or plan.kind != "predicate" or plan.args.keys() != {"n", "op"}:
        return None
    n, op = plan.args["n"], plan.args["op"]
    if type(n) is not int or not 0 <= n < 2**31 or op not in (">", ">="):
        return None

    inclusive = op == ">="
    if target == "x86":
        condition = "ge" if inclusive else "g"
        return f"cmp eax, {n}\nset{condition} al\nmovzx eax, al\n"
    if target == "arm":
        condition = "ge" if inclusive else "gt"
        return (f"movz w1, #{n & 0xffff}\nmovk w1, #{n >> 16}, lsl #16\n"
                f"cmp w0, w1\ncset w0, {condition}\n")

    # ADDI sign-extends its 12-bit immediate, so round the high field
    # upward when the low field would otherwise encode a negative value.
    high = (n + 0x800) >> 12
    low = n - (high << 12)
    compare = "slt a0, a0, t0\nxori a0, a0, 1\n" if inclusive else "slt a0, t0, a0\n"
    return f"lui t0, {high}\naddi t0, t0, {low}\n" + compare
