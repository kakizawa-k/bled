"""Run the original ISA comparisons with LLVM MC and Unicorn."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import isa_comparison_inputs as fixture, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_asm import assemble
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, call
from layer3_evidence import digest, input_digest
from layer3_predicate_machine import runtime


def sources(language):
    return [fixture.source(language, n) for n in (7, 8)]


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language=lang, kind="predicate", sources=sources(lang), inputs=inputs, expected=expected)
            for lang in fixture.TARGETS]


def native(language, source, inputs):
    """Observe the full result register and the straight-line calling contract."""
    guard_input(source, 4096, "ISA comparison source")
    if len(inputs) > 256 or any(type(x) is not int or not 0 <= x <= fixture.MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 256 nonnegative Int32 amounts")
    try:
        import unicorn as uc
        from unicorn import arm64_const as arm, riscv_const as rv, x86_const as x86
    except ImportError as exc:
        raise MissingReference("unicorn") from exc

    profiles = {
        "x86": (uc.UC_ARCH_X86, uc.UC_MODE_32, x86.UC_X86_REG_EAX, x86.UC_X86_REG_EAX, x86.UC_X86_REG_EIP,
                x86.UC_X86_REG_EFLAGS, (2, 0x8D7), 0x8D5, (x86.UC_X86_REG_EBX, x86.UC_X86_REG_ECX, x86.UC_X86_REG_EDX)),
        "arm": (uc.UC_ARCH_ARM64, uc.UC_MODE_ARM, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_PC,
                arm.UC_ARM64_REG_NZCV, (0, 0xF0000000), 0xF0000000, (arm.UC_ARM64_REG_X3,)),
        "riscv": (uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32, rv.UC_RISCV_REG_A1, rv.UC_RISCV_REG_A0, rv.UC_RISCV_REG_PC,
                  None, (None,), 0, (rv.UC_RISCV_REG_A2,)),
    }
    arch, mode, arg, result, pc, flags, flag_seeds, flag_mask, guards = profiles[language]
    count = len(source.strip().splitlines())
    if count not in (3, 4):
        raise ValueError("expected three or four straight-line instructions")
    with TemporaryDirectory() as folder:
        code = assemble(language, source, count, Path(folder), call)
    start = 0x10000
    end = start + len(code)
    cpu = uc.Uc(arch, mode)
    cpu.ctl_set_tcg_buffer_size(16 * 1024 * 1024)
    cpu.mem_map(start, 4096, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    cpu.mem_write(start, code)

    values = []
    for amount in inputs:
        observations = []
        for seed in flag_seeds:
            # The AArch64 ABI reads W1 even with nonzero upper bits in X1.
            binding = amount | (((0xDEADBEEF if seed == 0 else 0xDECAFBAD) << 32) if language == "arm" else 0)
            cpu.reg_write(arg, binding)
            if arg != result:
                cpu.reg_write(result, 0xAABBCCDD_00012345 if language == "arm" else 0x12345)
            for register in guards:
                cpu.reg_write(register, 0x13579BDF)
            if flags is not None:
                cpu.reg_write(flags, seed)
            cpu.emu_start(start, end, timeout=100_000, count=count)
            if cpu.reg_read(pc) != end:
                raise ReferenceError(f"{language}: comparison did not reach its exact end PC")
            if (arg != result and cpu.reg_read(arg) != binding) or any(cpu.reg_read(reg) != 0x13579BDF for reg in guards):
                raise ReferenceError(f"{language}: comparison clobbered a preserved register")
            word = cpu.reg_read(result)
            if type(word) is not int or word not in (0, 1):
                raise ReferenceError(f"{language}: expected a canonical Boolean in the entire result register")
            final_flags = cpu.reg_read(flags) if flags is not None else 0
            if flags is not None and (final_flags ^ seed) & ~flag_mask:
                raise ReferenceError(f"{language}: comparison changed flags outside its arithmetic mask")
            observations.append((word, final_flags & flag_mask))
        if any(item != observations[0] for item in observations[1:]):
            raise ReferenceError(f"{language}: result or arithmetic flags depend on the incoming machine state")
        values.append(observations[0][0] == 1)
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
    if plan.kind == "predicate":
        raise ValueError(f"{language}: importer accepted changed instructions or registers")


def controls(targets=fixture.TARGETS):
    """Check live flags and registers, signed limits, and malformed sequences."""
    maximum = fixture.MAX_AMOUNT
    for language in targets:
        # Include immediate splits that require a negative low RISC-V word.
        for n in (9, 2048, 65536, maximum):
            inputs = sorted({0, n - 1, n, min(maximum, n + 1), maximum})
            for op in (">", ">="):
                code = fixture.source(language, n, op)
                plan = lower(read(language, code))
                expected = [x > n or (op == ">=" and x == n) for x in inputs]
                if plan != Plan("predicate", {"n": n, "op": op}) or not same([plan.execute(x) for x in inputs], expected):
                    raise ValueError(f"{language}: comparison immediate, literal split or condition lost in Bled")
                if not same(native(language, code, inputs), expected):
                    raise ValueError(f"{language}: native comparison disagrees at a boundary")

        source = fixture.source(language, 9)
        if lower(read(language, source.replace("\n", "  \r\n"))) != Plan("predicate", {"n": 9, "op": ">="}):
            raise ValueError(f"{language}: CRLF or horizontal whitespace affected the comparison")
        if language == "x86":
            fault = source.replace("mov eax, 0", "mov eax, 256")
            unsupported = source.replace("setge al", "setae al")
            bad_flag = source.replace("cmp eax, 9", "sbb eax, 9")
        elif language == "arm":
            fault = source.replace("cset w0,", "cset w1,")
            unsupported = source.replace("cmp w1, w2", "cmp w2, w1")
            bad_flag = source.replace("cmp w1, w2", "sub w0, w1, w2")
        else:
            fault = source.replace("slt a0,", "slt a1,")
            unsupported = source.replace("slt a0, a1, t0", "slt a0, a2, t0")
            bad_flag = source.replace("xori a0, a0, 1", "xori a0, a0, 0")
        for changed in (fault, unsupported, bad_flag, source.replace("\n", " ")):
            if changed == source:
                raise ValueError(f"{language}: could not plant a comparison fault")
            _refuse(language, changed)
        try:
            native(language, fault, [8, 9])
        except ReferenceError:
            pass
        else:
            raise ValueError(f"{language}: native result or preserved register fault escaped detection")
        if language == "riscv":
            if not same(native(language, bad_flag, [8, 9]), [True, False]):
                raise ValueError("riscv: replacing the result inversion did not change the comparison")
            continue
        faults = [(bad_flag, "depend on the incoming machine state")]
        if language == "x86":
            direction_flag = source.replace("mov eax, 0", "std")
            _refuse(language, direction_flag)
            faults.append((direction_flag, "outside its arithmetic mask"))
        for changed, diagnostic in faults:
            try:
                native(language, changed, [8, 9])
            except ReferenceError as exc:
                if diagnostic in str(exc):
                    continue
                raise
            raise ValueError(f"{language}: native flag fault escaped detection")


def measure(targets=fixture.TARGETS):
    """Build independent source receipts for the canonical predicate inputs."""
    records = []
    for case in examples():
        language, kind = case["language"], case["kind"]
        if language not in targets:
            continue
        code, inputs, expected = case["sources"], case["inputs"], case["expected"]
        units = [read(language, item) for item in code]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(kind, {"n": n, "op": ">="}) for n in (7, 8)]:
            raise ValueError(f"{language}: comparison immediates did not survive the importer")
        bled = [[plan.execute(x) for x in inputs] for plan in plans]
        observed = [native(language, item, inputs) for item in code]
        if not same(bled, expected) or not same(observed, expected) or same(observed[::-1], expected):
            raise ValueError(f"{language}: source, Bled, oracle or swapped-source check differs")
        records.append(dict(language=language, kind=kind, source_runtime=runtime(language),
                            source_sha256=list(map(digest, code)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=fixture.TARGETS, default=fixture.TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    records = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native ISA comparison sources matched")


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
