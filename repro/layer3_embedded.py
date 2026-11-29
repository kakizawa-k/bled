"""Compiled embedded source functions and straight-line target machine code."""
from pathlib import Path
from tempfile import TemporaryDirectory

from layer2_asm import assemble
from layer2_reference import call


def native(lang, source, data, work):
    exe = work / "probe.exe"
    if lang == "c":
        driver = ('\n#include <stdio.h>\n#include <inttypes.h>\nint main(void) {\n'
                  '    uint32_t x;\n    while (scanf("%" SCNu32, &x) == 1) printf("%" PRIu32 "\\n", field(x));\n'
                  '    return 0;\n}\n')
        file = work / "probe.c"
        command = ["cc", "-std=c17", "-O2", "-Wall", "-Werror", file, "-o", exe]
    elif lang == "cpp":
        driver = ('\n#include <iostream>\nint main() {\n    std::uint32_t x;\n'
                  "    while (std::cin >> x) std::cout << next_slot(x) << '\\n';\n}\n")
        file = work / "probe.cpp"
        command = ["c++", "-std=c++17", "-O2", "-Wall", "-Werror", file, "-o", exe]
    else:
        driver = ('\nuse std::io::{self, BufRead};\nfn main() {\n'
                  '    for line in io::stdin().lock().lines() {\n'
                  '        let line = line.unwrap();\n        let mut cols = line.split_whitespace();\n'
                  '        let bytes = [cols.next().unwrap().parse().unwrap(), cols.next().unwrap().parse().unwrap()];\n'
                  '        println!("{}", sample(bytes));\n    }\n}\n')
        file = work / "probe.rs"
        command = ["rustc", "--edition=2021", "-O", file, "-o", exe]
    file.write_bytes((source + driver).encode())
    call(command, work)
    lines = [" ".join(map(str, row)) for row in data] if lang == "rust" else list(map(str, data))
    return [int(x) for x in call([exe], work, "\n".join(lines) + "\n")[0].splitlines()]


def target_run(dest, kind, source, data):
    import unicorn as uc
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_PC
    from unicorn.riscv_const import UC_RISCV_REG_A0, UC_RISCV_REG_PC
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP
    arch, mode, reg, pc = {
        "x86": (uc.UC_ARCH_X86, uc.UC_MODE_32, UC_X86_REG_EAX, UC_X86_REG_EIP),
        "arm": (uc.UC_ARCH_ARM64, uc.UC_MODE_ARM, UC_ARM64_REG_X0, UC_ARM64_REG_PC),
        "riscv": (uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32, UC_RISCV_REG_A0, UC_RISCV_REG_PC),
    }[dest]
    count = len(source.strip().splitlines())
    if not 1 <= count <= 8:
        raise ValueError("outside straight-line instruction budget")
    with TemporaryDirectory() as tmp:
        code = assemble(dest, source, count, Path(tmp), call)
    start, page = 0x10000, 0x30000
    machine = uc.Uc(arch, mode)
    # Each instance translates one block of at most eight instructions.
    machine.ctl_set_tcg_buffer_size(16 * 1024 * 1024)
    machine.mem_map(start, 4096, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    machine.mem_write(start, code)
    machine.mem_map(page, 4096, uc.UC_PROT_READ)
    ptr = None

    def check_read(cpu, access, address, size, value, state):
        if ptr is None or not ptr <= address < address + size <= ptr + 2:
            raise ValueError(f"{dest}: unexpected data read")

    read_hook = machine.hook_add(uc.UC_HOOK_MEM_READ, check_read)

    def run(arg):
        machine.reg_write(reg, arg)
        machine.emu_start(start, start + len(code), timeout=100000, count=count)
        if machine.reg_read(pc) != start + len(code):
            raise ValueError(f"{dest}: basic block did not reach its end")
        return machine.reg_read(reg)

    try:
        values = []
        for item in data:
            if kind != "decode-u16":
                values.append(run(item))
                continue
            observations = []
            for ptr in (page + 1, page + 4094):
                machine.mem_write(ptr, bytes(item))
                observations.append(run(ptr))
            if observations[0] != observations[1]:
                raise ValueError(f"{dest}: byte decoding depends on alignment")
            values.append(observations[0])
        return values
    finally:
        machine.hook_del(read_hook)
