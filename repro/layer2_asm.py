"""Assemble the actual fixture and execute exactly one instruction in an independent emulator."""
import re
from speed_scopes import observe


def run_instruction(lang, source, rows, work, call):
    import unicorn as uc
    from unicorn.arm64_const import UC_ARM64_REG_W0, UC_ARM64_REG_W1
    from unicorn.riscv_const import UC_RISCV_REG_A0, UC_RISCV_REG_A1
    from unicorn.x86_const import UC_X86_REG_EAX
    profiles = {
        "x86": (["--triple=i386", "--x86-asm-syntax=intel"], uc.UC_ARCH_X86, uc.UC_MODE_32,
                "eax", UC_X86_REG_EAX, UC_X86_REG_EAX),
        "arm": (["--triple=aarch64"], uc.UC_ARCH_ARM64, uc.UC_MODE_ARM,
                "w1", UC_ARM64_REG_W1, UC_ARM64_REG_W0),
        "riscv": (["--triple=riscv32", "--mattr=-c"], uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32,
                  "a1", UC_RISCV_REG_A1, UC_RISCV_REG_A0),
    }
    flags, arch, mode, name, src, dest = profiles[lang]
    listing = call(["llvm-mc", *flags, "--show-encoding"], work, source + "\n")[0]
    encodings = re.findall(r"encoding: \[([0-9a-fx, ]+)\]", listing)
    if len(encodings) != 1:
        raise ValueError(f"expected one instruction encoding, got {listing}")
    code = bytes(int(part, 16) for part in encodings[0].split(","))
    machine = uc.Uc(arch, mode)
    address = 0x10000
    machine.mem_map(address, 4096)
    machine.mem_write(address, code)
    def run_register_inputs():
        values = []
        for row in rows:
            machine.reg_write(dest, 12345)
            machine.reg_write(src, row[name])
            machine.emu_start(address, address + len(code), timeout=100000, count=1)
            values.append(machine.reg_read(dest))
        return values
    return observe(run_register_inputs)
