"""Bounded register, ring-index and byte-order observations for three ISAs."""
KINDS = {"register-field", "ring-next", "decode-u16"}


def operands(kind, token):
    if kind == "decode-u16":
        order = {"from_le_bytes": "little", "from_be_bytes": "big"}.get(token)
        return {"order": order} if order else None
    if not (token.isascii() and token.isdecimal() and len(token) <= 3):
        return None
    n = int(token)
    # C and C++ literals with leading zeroes are octal.
    if token != str(n):
        return None
    if kind == "register-field" and 0 <= n <= 27:
        return {"shift": n}
    if kind == "ring-next" and n in (1, 3, 7, 15, 31, 63, 127, 255):
        return {"mask": n}
    return None


def execute(kind, args, value):
    if kind == "decode-u16":
        if (not isinstance(value, list) or len(value) != 2
                or any(type(b) is not int or not 0 <= b <= 255 for b in value)):
            raise ValueError("expected exactly two unsigned bytes")
        return int.from_bytes(bytes(value), args["order"])
    if type(value) is not int or not 0 <= value <= 0xffffffff:
        raise ValueError("expected an unsigned 32-bit word")
    if kind == "register-field":
        return (value >> args["shift"]) & 31
    return (value + 1) & args["mask"]


def emit(kind, args, target):
    if target not in ("x86", "arm", "riscv"):
        return None
    if kind == "register-field":
        shift = args["shift"]
        return {"x86": f"shr eax, {shift}\nand eax, 31\n",
                "arm": f"ubfx w0, w0, #{shift}, #5\n",
                "riscv": f"srli a0, a0, {shift}\nandi a0, a0, 31\n"}[target]
    if kind == "ring-next":
        mask = args["mask"]
        return {"x86": f"add eax, 1\nand eax, {mask}\n",
                "arm": f"add w0, w0, #1\nand w0, w0, #{mask}\n",
                "riscv": f"addi a0, a0, 1\nandi a0, a0, {mask}\n"}[target]
    low, high = (0, 1) if args["order"] == "little" else (1, 0)
    return {"x86": (f"movzx edx, byte ptr [eax + {high}]\nmovzx eax, byte ptr [eax + {low}]\n"
                    "shl edx, 8\nor eax, edx\n"),
            "arm": (f"ldrb w1, [x0, #{high}]\nldrb w0, [x0, #{low}]\n"
                    "orr w0, w0, w1, lsl #8\n"),
            "riscv": (f"lbu t0, {high}(a0)\nlbu a0, {low}(a0)\n"
                      "slli t0, t0, 8\nor a0, a0, t0\n")}[target]
