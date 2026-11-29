"""Assemble the actual fixture and execute exactly one instruction in an independent emulator."""
import re


FLAGS = {"x86": ["--triple=i386", "--x86-asm-syntax=intel"],
         "arm": ["--triple=aarch64"], "riscv": ["--triple=riscv32", "--mattr=-c"]}


def assemble(lang, source, count, work, call):
    listing = call(["llvm-mc", *FLAGS[lang], "--show-encoding"], work, source + "\n")[0]
    encodings = re.findall(r"encoding: \[([0-9a-fx, ]+)\]", listing)
    if len(encodings) != count:
        raise ValueError(f"expected {count} instruction encodings, got {listing}")
    return bytes(int(part, 16) for line in encodings for part in line.split(","))


def run_instruction(lang, source, rows, work, call):
    import unicorn as uc
    from unicorn.arm64_const import UC_ARM64_REG_W0, UC_ARM64_REG_W1
    from unicorn.riscv_const import UC_RISCV_REG_A0, UC_RISCV_REG_A1
    from unicorn.x86_const import UC_X86_REG_EAX
    profiles = {
        "x86": (uc.UC_ARCH_X86, uc.UC_MODE_32,
                "eax", UC_X86_REG_EAX, UC_X86_REG_EAX),
        "arm": (uc.UC_ARCH_ARM64, uc.UC_MODE_ARM,
                "w1", UC_ARM64_REG_W1, UC_ARM64_REG_W0),
        "riscv": (uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32,
                  "a1", UC_RISCV_REG_A1, UC_RISCV_REG_A0),
    }
    arch, mode, name, src, dest = profiles[lang]
    code = assemble(lang, source, 1, work, call)
    machine = uc.Uc(arch, mode)
    address = 0x10000
    machine.mem_map(address, 4096)
    machine.mem_write(address, code)
    values = []
    for row in rows:
        machine.reg_write(dest, 12345)
        machine.reg_write(src, row[name])
        machine.emu_start(address, address + len(code), timeout=100000, count=1)
        values.append(machine.reg_read(dest))
    return values
