"""Measure original signed ISA subtraction instructions with LLVM and Unicorn."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import isa_inputs, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_asm import assemble
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, call
from layer3_evidence import digest, input_digest
from layer3_predicate_machine import runtime
from layer3_scalar_compiled import INT_RANGES


WORD = 2**32


def sources(language):
    return [isa_inputs.source(language, n) for n in (7, 8)]


def examples():
    inputs, expected = vectors("subtract")
    return [dict(language=lang, kind="subtract", sources=sources(lang), inputs=inputs, expected=expected)
            for lang in isa_inputs.TARGETS]


def native(language, source, inputs):
    """Execute one instruction and read a complete signed result word."""
    guard_input(source, 4096, "signed ISA source")
    lo, hi = INT_RANGES["subtract"]
    if len(inputs) > 256 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError("expected at most 256 signed subtraction inputs")
    try:
        import unicorn as uc
        from unicorn.arm64_const import UC_ARM64_REG_NZCV, UC_ARM64_REG_PC, UC_ARM64_REG_X0, UC_ARM64_REG_X1
        from unicorn.riscv_const import UC_RISCV_REG_A0, UC_RISCV_REG_A1, UC_RISCV_REG_PC
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EFLAGS, UC_X86_REG_EIP
    except ImportError as exc:
        raise MissingReference("unicorn") from exc

    profiles = {
        "x86": (uc.UC_ARCH_X86, uc.UC_MODE_32, UC_X86_REG_EAX, UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_EFLAGS, (2, 3)),
        "arm": (uc.UC_ARCH_ARM64, uc.UC_MODE_ARM, UC_ARM64_REG_X1, UC_ARM64_REG_X0, UC_ARM64_REG_PC, UC_ARM64_REG_NZCV,
                (0, 0xF0000000)),
        "riscv": (uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32, UC_RISCV_REG_A1, UC_RISCV_REG_A0, UC_RISCV_REG_PC, None, (None,)),
    }
    arch, mode, argument, result, pc, flags, flag_seeds = profiles[language]
    with TemporaryDirectory() as temp:
        code = assemble(language, source, 1, Path(temp), call)
    address = 0x10000
    end = address + len(code)
    cpu = uc.Uc(arch, mode)
    cpu.ctl_set_tcg_buffer_size(16 * 1024 * 1024)
    cpu.mem_map(address, 4096, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    cpu.mem_write(address, code)

    values = []
    for amount in inputs:
        results = []
        for seed in flag_seeds:
            bits = amount % WORD
            # AArch64's W1 ABI must ignore the upper half of X1. W0 writes
            # must clear the distinct poisoned upper half of X0.
            if language == "arm":
                bits += (0xAB123456 if seed == 0 else 0x179A5312) * WORD
            if argument != result:
                cpu.reg_write(result, 0xBADDAABB_0BADDAAB if language == "arm" else 0x0BADDAAB)
            cpu.reg_write(argument, bits)
            if seed is not None:
                cpu.reg_write(flags, seed)
            cpu.emu_start(address, end, timeout=100_000, count=1)
            if cpu.reg_read(pc) != end:
                raise ReferenceError(f"{language}: the instruction did not reach its end PC")
            if argument != result and cpu.reg_read(argument) != bits:
                raise ReferenceError(f"{language}: subroutine changed the argument register")
            if language == "arm" and cpu.reg_read(flags) != seed:
                raise ReferenceError("arm: subtraction modified NZCV")
            word = cpu.reg_read(result)
            if type(word) is not int or not 0 <= word < WORD:
                raise ReferenceError(f"{language}: expected the entire result register to contain a 32-bit word")
            results.append(word if word < WORD // 2 else word - WORD)
        if any(item != results[0] for item in results[1:]):
            raise ReferenceError(f"{language}: result depends on incoming flags or upper register bits")
        values.append(results[0])
    return values


def _refuse(language, source):
    try:
        unit = read(language, source)
    except ValueError:
        return
    try:
        plan = lower(unit)
    except Unsupported:
        return
    if plan.kind == "subtract":
        raise ValueError(f"{language}: accepted an operation outside the signed subtraction contract")


def controls(targets=isa_inputs.TARGETS):
    """Check signed extremes, changed registers, and incoming/output flag faults."""
    lo, hi = INT_RANGES["subtract"]
    inputs = [lo, -1, 0, 8, 9, 10, hi]
    invalid = {"x86": ("sub ebx, 9", "sub eax, -9", "sbb eax, 9", "sub eax, 1073741825"),
               "arm": ("sub w1, w0, #9", "sub w0, w2, #9", "subs w0, w1, #9", "sub w0, w1, #4096"),
               "riscv": ("addi a1, a0, -9", "addi a0, a2, -9", "addi a0, a1, 9", "addi a0, a1, -2049")}
    for language in targets:
        minimum, maximum = isa_inputs.BOUNDS[language]
        for n in (minimum, 9, maximum):
            code = isa_inputs.source(language, n)
            plan = lower(read(language, code))
            expected = [amount - n for amount in inputs]
            if plan != Plan("subtract", {"n": n}) or not same([plan.execute(x) for x in inputs], expected):
                raise ValueError(f"{language}: changed literal or signed bounds were lost in Bled")
            if not same(native(language, code, inputs), expected):
                raise ValueError(f"{language}: native signed subtraction differs from the oracle")
        for code in invalid[language]:
            _refuse(language, code)

        if language == "x86":
            fault, diagnostic = "sbb eax, 9", "depends on incoming flags"
        elif language == "arm":
            fault, diagnostic = "subs w0, w1, #9", "modified NZCV"
        else:
            fault, diagnostic = "addi a1, a1, -9", "changed the argument register"
        try:
            native(language, fault, [8, 9, 10])
        except ReferenceError as exc:
            if diagnostic not in str(exc):
                raise
        else:
            raise ValueError(f"{language}: native register or flags fault escaped detection")


def measure(targets=isa_inputs.TARGETS):
    """Produce source receipts for the alternate program comparison."""
    records = []
    for example in examples():
        language, kind = example["language"], example["kind"]
        if language not in targets:
            continue
        code, inputs, expected = example["sources"], example["inputs"], example["expected"]
        units = [read(language, item) for item in code]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(kind, {"n": 7}), Plan(kind, {"n": 8})]:
            raise ValueError(f"{language}: did not retain both source immediates")
        bled = [[plan.execute(x) for x in inputs] for plan in plans]
        observed = [native(language, item, inputs) for item in code]
        if not same(observed, expected) or not same(bled, expected) or same(observed[::-1], expected):
            raise ValueError(f"{language}: source, Bled, oracle or swapped-source check differs")
        records.append(dict(language=language, kind=kind, source_runtime=runtime(language),
                            source_sha256=list(map(digest, code)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=isa_inputs.TARGETS, default=isa_inputs.TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    records = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native ISA subtraction inputs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 180, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
