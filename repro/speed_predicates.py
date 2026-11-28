"""Paired steady-state threshold benchmark. Files are input to the named native tool."""
from pathlib import Path
import random
import re
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from layer2_reference import call

TEMPLATES = Path(__file__).with_name("speed")
# filename, build command if needed, run command. Compiled optimizing builds
# receive their inputs at runtime; no timing includes reading inputs.txt.
PROGRAMS = {
    "c": ("fee.c", "gcc -O2 fee.c -o probe", "./probe"),
    "cpp": ("fee.cpp", "g++ -O2 fee.cpp -o probe", "./probe"),
    "objc": ("fee.m", "gcc -O2 -std=gnu11 fee.m -lobjc -o probe", "./probe"),
    "rust": ("fee.rs", "rustc -O fee.rs -o probe", "./probe"),
    "javascript": ("fee.js", "", "node --disable-wasm-trap-handler fee.js"),
    "typescript": ("fee.ts", "", "node --disable-wasm-trap-handler fee.ts"),
    "python": ("fee.py", "", "PYTHON -I fee.py"),
    "java": ("Main.java", "javac -J-Xmx128m -J-XX:+UseSerialGC -J-XX:ActiveProcessorCount=2 -J-XX:CompressedClassSpaceSize=32m -J-XX:ReservedCodeCacheSize=48m Main.java", "java -Xmx128m -XX:+UseSerialGC -XX:ActiveProcessorCount=2 -XX:CompressedClassSpaceSize=32m -XX:ReservedCodeCacheSize=48m Main"),
    "csharp": ("Fee.cs", "mcs -optimize+ Fee.cs", "mono Fee.exe"),
    "go": ("fee_test.go", "go test -c fee.go fee_test.go -o probe", "./probe -test.v"),
    "ruby": ("fee.rb", "", "ruby fee.rb"),
    "php": ("fee.php", "", "php fee.php"),
    "swift": ("fee.swift", "swiftc -O fee.swift -o probe", "./probe"),
    "kotlin": ("fee.kt", "kotlinc fee.kt -include-runtime -d probe.jar", "java -jar probe.jar"),
    "dart": ("fee.dart", "", "dart fee.dart"),
    "elixir": ("fee.exs", "", "elixir fee.exs"),
    "scala": ("fee.scala", "", "scala -nc fee.scala"),
    "clojure": ("fee.clj", "", "clojure fee.clj"),
    "haskell": ("fee.hs", "", "runghc fee.hs"),
    "fsharp": ("fee.fsx", "", "dotnet fsi --exec fee.fsx"),
    "ocaml": ("fee.ml", "", "ocaml -I +unix unix.cma fee.ml"),
    "fortran": ("fee.f90", "gfortran -O2 fee.f90 -o probe", "./probe"),
    "r": ("probe.R", "", "Rscript --vanilla probe.R"),
    "julia": ("fee.jl", "", "julia --startup-file=no fee.jl"),
    "matlab": ("probe.m", "", "octave-cli --quiet --no-init-file probe.m"),
    "lua": ("fee.lua", "", "lua5.4 fee.lua"),
    "perl": ("fee.pl", "", "perl fee.pl"),
    "powershell": ("fee.ps1", "", "pwsh -NoProfile -NonInteractive -File fee.ps1"),
    "ada": ("probe.adb", "gnatmake -q -O2 probe.adb", "./probe"),
    "erlang": ("probe.erl", "erlc fee.erl probe.erl", "erl +S 2 -noshell -s probe run -s init stop"),
    "pascal": ("probe.pas", "fpc -Mdelphi -O2 probe.pas", "./probe"),
    "gdscript": ("fee.gd", "", "godot4 --headless --path . --script fee.gd"),
    "prolog": ("fee.pro", "", "swipl -q -s fee.pro -g probe -t halt"),
    "lean": ("fee.lean", "", "lean --run fee.lean"),
}


def write_program(work, key, source):
    filename, _, _ = PROGRAMS[key]
    if key == "gdscript":
        (work / "project.godot").write_text('config_version=5\n[application]\nconfig/name="Speed"\n')
    if key in ("go", "ada", "erlang", "matlab"):
        extra = {"go": "fee.go", "ada": "free.adb", "erlang": "fee.erl", "matlab": "freeFee.m"}[key]
        (work / extra).write_text(source, encoding="utf-8")
    if key == "pascal":
        # The fixture's routine is private to its unit. Time it inside that unit.
        body, trailer = source.rsplit("end.", 1)
        if trailer.strip():
            raise ValueError("unexpected unit trailer")
        body = body.replace("implementation", "implementation uses SysUtils;")
        (work / "fees.pas").write_text(body + (TEMPLATES / "fee.pas.inc").read_text())
        program = "program Probe; uses Fees; begin end."
    else:
        template = {"typescript": "fee.js", "cpp": "fee.c", "objc": "fee.c"}.get(key, filename)
        program = (TEMPLATES / template).read_text(encoding="utf-8").replace("@@SOURCE@@", source)
        header, init, expression = "", "", "free_fee(xs[i])"
        if key == "objc":
            header = ('#include <objc/runtime.h>\n__attribute__((objc_root_class)) @interface Fee\n'
                      '- (int)freeFee:(int)amount;\n@end')
            init = 'Fee *fee=class_createInstance(objc_getClass("Fee"),0);'
            expression = "[fee freeFee:xs[i]]"
        program = program.replace("@@HEADER@@", header).replace("@@INIT@@", init).replace("@@CALL@@", expression)
    (work / filename).write_text(program, encoding="utf-8")


def bulk(key, source, plan):
    generator = random.Random(8217)
    xs = [generator.randrange(16) for _ in range(4096)]
    expected = sum(1 + i % 127 for i, x in enumerate(xs) if x >= 7)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "inputs.txt").write_bytes("".join(f"{x}\n" for x in xs).encode())
        write_program(work, key, source)
        _, build, command = PROGRAMS[key]
        if build:
            call(build.split(), work)
        args = command.split()
        if args[0] == "./probe":
            args[0] = str(work / "probe")
        if args[0] == "PYTHON":
            args[0] = sys.executable
        out, _ = call(args, work)
    rows = re.findall(r"^B\s+(\d+)\s+(\d+)\s*$", out, re.MULTILINE)
    if len(rows) != 10 or any(int(total) != expected or int(ns) <= 0 for ns, total in rows):
        raise ValueError(f"{key}: invalid prepared samples: {rows!r}")
    clock = process_time_ns if key == "lua" else perf_counter_ns
    bled = []
    for r in range(10):
        total = 0
        start = clock()
        for i, x in enumerate(xs):
            if plan.execute(x):
                total += 1 + i % 127
        elapsed = clock() - start
        if total != expected:
            raise ValueError("invalid Bled checksum")
        if r >= 5:
            bled.append(elapsed)
    return {"workload": "threshold4096", "count": len(xs), "checksum": expected,
            "native_ns": [int(ns) for ns, _ in rows[5:]], "bled_ns": bled}
