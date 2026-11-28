"""Run the checked-in source fragments with their independent reference tools."""
from decimal import Decimal
from speed_scopes import ACTIVE, observe
from pathlib import Path
import os
import re
import shutil
from importlib import metadata
import sqlite3
import sys
from tempfile import TemporaryDirectory

from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


class MissingReference(Exception):
    pass


class ReferenceDeclined(Exception):
    """The native application opened the probe but declined to invoke it."""


class ReferenceError(Exception):
    pass


# Runners are only for repository fixtures. User-provided source goes through
# bled.ingest.observe; the public CLI never invokes any of these tools.
TOOLS = {
    "csharp": ("mcs", "--version"), "swift": ("swift", "--version"),
    "clojure": ("clojure", "-e", "(println (clojure-version))"),
    "erlang": ("erl", "+S", "2", "-noshell", "-eval",
               'io:format("Erlang/OTP ~s",[erlang:system_info(otp_release)]),halt().'),
    "latex": ("latex", "--version"),
    "go": ("go", "version"), "powershell": ("pwsh", "--version"),
    "javascript": ("node", "--version"), "typescript": ("node", "--version"),
    "python": (sys.executable, "--version"), "java": ("java", "--version"),
    "c": ("gcc", "--version"), "cpp": ("g++", "--version"), "rust": ("rustc", "--version"),
    "ruby": ("ruby", "--version"), "php": ("php", "--version"), "lua": ("lua5.4", "-v"),
    "perl": ("perl", "-e", 'print "Perl $^V"'), "ocaml": ("ocaml", "-version"),
    "r": ("Rscript", "--version"), "julia": ("julia", "--version"), "dart": ("dart", "--version"),
    "fortran": ("gfortran", "--version"), "prolog": ("swipl", "--version"),
    "make": ("make", "--version"),
    "bash": ("bash", "--version"), "awk": ("gawk", "--version"),
    "cobol": ("cobc", "--version"), "verilog": ("iverilog", "-V"),
    "systemverilog": ("iverilog", "-V"), "vhdl": ("ghdl", "--version"),
}


def call(command, work, stdin=None, allowed=(0,), with_status=False):
    if under_pressure():
        raise ReferenceError("memory pressure flag is set")
    if not shutil.which(str(command[0])):
        raise MissingReference(str(command[0]))
    env = os.environ.copy()
    if command[0] == "clojure":
        env["JAVA_TOOL_OPTIONS"] = "-Xmx128m -XX:+UseSerialGC -XX:CompressedClassSpaceSize=32m -XX:ReservedCodeCacheSize=48m"
    if command[0] == "erlc":
        env["ERL_FLAGS"] = "+S 2"
    r = run_capped([str(arg) for arg in command], 8 if command[0] == "dotnet" else 4, 60, cwd=str(work), env=env,
                   stdin_bytes=stdin.encode() if stdin is not None else None)
    if r.returncode not in allowed or r.timed_out:
        raise ReferenceError(f"{Path(command[0]).name} exit {r.returncode}: {(r.stderr or r.stdout).strip()[:500]}")
    if with_status:
        return r.returncode
    return r.stdout, r.stderr


def version(lang, work):
    import layer2_extended as extra
    if lang in extra.IDS:
        return extra.version(lang, work, call, MissingReference)
    if lang == "plpgsql":
        if not os.environ.get("BLED_LAYER2_PG"):
            raise MissingReference("isolated PostgreSQL connection (BLED_LAYER2_PG)")
        return "PostgreSQL " + call(["psql", "-XAt", "-c", "show server_version"], work)[0].strip()
    if lang == "csharp":
        return (call(TOOLS[lang], work)[0].splitlines()[0] + " / " +
                call(["mono", "--version"], work)[0].splitlines()[0])
    if lang in ("gcode", "sparql"):
        package = {"gcode": "pygcode", "sparql": "rdflib"}[lang]
        try:
            return package + " " + metadata.version(package)
        except metadata.PackageNotFoundError as exc:
            raise MissingReference(package) from exc
    if lang == "opencl":
        try:
            import pyopencl as cl
        except ImportError as exc:
            raise MissingReference("pyopencl") from exc
        from layer2_domains import opencl_device
        try:
            device = opencl_device()
        except cl.LogicError as exc:
            raise MissingReference(f"OpenCL ICD: {exc}") from exc
        if device is None:
            raise MissingReference("CPU OpenCL device")
        return f"{device.platform.name} {device.driver_version} (CPU)"
    if lang in ("html", "css"):
        probe = "try {console.log(require('jsdom/package.json').version)} catch {console.log('absent')}"
        tag = call(["node", "-e", probe], work)[0].strip()
        if tag == "absent":
            raise MissingReference("jsdom")
        return "jsdom " + tag
    if lang in ("x86", "arm", "riscv"):
        try:
            import unicorn
        except ImportError as exc:
            raise MissingReference("unicorn") from exc
        llvm = call(["llvm-mc", "--version"], work)[0].splitlines()[0].strip()
        return f"{llvm} + Unicorn {unicorn.__version__}"
    if lang == "sql":
        return "SQLite " + sqlite3.sqlite_version
    if lang in ("xpath", "xslt"):
        try:
            from lxml import etree
        except ImportError as exc:
            raise MissingReference("lxml") from exc
        library, ver = (("libxml2", etree.LIBXML_VERSION) if lang == "xpath"
                        else ("libxslt", etree.LIBXSLT_VERSION))
        return library + " " + ".".join(map(str, ver))
    probe = ["java", "-Xmx64m", "-XX:+UseSerialGC", "--version"] if lang == "java" else TOOLS[lang]
    out, err = call(probe, work)
    return (out.strip() or err.strip()).splitlines()[0]


def _pred(lang, source, data, work):
    csv = ",".join(str(x) for x in data)
    program = source + "\n"
    exe = work / ("case.exe" if sys.platform == "win32" else "case.bin")
    compiler = None
    if lang in ("javascript", "typescript"):
        file = "case.js" if lang == "javascript" else "case.ts"
        program += f"for (const x of [{csv}]) console.log(Number(free(x)));"
        command = ["node", "--disable-wasm-trap-handler", "--max-old-space-size=128", file]
    elif lang == "python":
        file, command = "case.py", [sys.executable, "-I", "case.py"]
        # Observe the local 'free' at return. The only host input is flow.input.
        program += '    return free\nclass Flow:\n    def input(self, name):\n        return {"amount": x}[name]\nflow = Flow()\n'
        program += f"for x in [{csv}]: print(int(main()))"
    elif lang in ("c", "cpp"):
        file = "fee.c" if lang == "c" else "fee.cpp"
        program += '#include <stdio.h>\nint main(void) { int xs[] = {' + csv + '};\n'
        program += 'for(unsigned i=0;i<sizeof xs/sizeof xs[0];i++) printf("%d\\n",(int)free_fee(xs[i])); }'
        compiler = [TOOLS[lang][0], file, "-o", exe]
        command = [exe]
    elif lang == "rust":
        file, compiler, command = "fee.rs", ["rustc", "fee.rs", "-o", exe], [exe]
        program += 'fn main() { for x in [' + csv + '] { println!("{}", free(x) as u8); } }'
    elif lang == "java":
        file = "Main.java"
        program = ("class Main { public static void main(String[] args) { Fee fee = new Fee(); "
                   "for(int x:new int[]{" + csv + "}) System.out.println(fee.free(x)?1:0); }}\n" + source)
        command = ["java", "-Xmx128m", "-XX:+UseSerialGC", "-XX:ActiveProcessorCount=2",
                   "-XX:CompressedClassSpaceSize=32m", "-XX:ReservedCodeCacheSize=48m", file]
    elif lang == "php":
        file, command = "case.php", ["php", "case.php"]
        program += f'foreach ([{csv}] as $x) echo (int)free($x), PHP_EOL;'
    elif lang == "swift":
        file, command = "fee.swift", ["swift", "fee.swift"]
        program += "for x in [" + csv + "] { print(free(x) ? 1 : 0) }"
    elif lang == "csharp":
        file, compiler, command = "Fee.cs", ["mcs", "Fee.cs"], ["mono", "Fee.exe"]
        program += ('class Program { public static void Main() { var f = typeof(Fee).GetMethod("Free", '
                    'System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance); '
                    'foreach(var x in new int[]{' + csv + '}) System.Console.WriteLine('
                    '(bool)f.Invoke(new Fee(), new object[]{x}) ? 1 : 0); } }')
    elif lang == "clojure":
        file, command = "fee.clj", ["clojure", "fee.clj"]
        program += "(doseq [x [" + csv + "]] (println (if (free x) 1 0)))"
    elif lang == "erlang":
        file, compiler = "fee.erl", ["erlc", "fee.erl"]
        expr = 'lists:foreach(fun(X) -> io:format("~B~n",[case fee:free(X) of true -> 1; false -> 0 end]) end,[' + csv + ']),halt().'
        command = ["erl", "+S", "2", "-noshell", "-pa", ".", "-eval", expr]
    elif lang == "go":
        file, command = "fee.go", ["go", "test", "-p=1", "-v", "fee.go", "fee_test.go"]
        test = ('package fee\nimport ("fmt"; "testing")\nfunc TestFee(t *testing.T) {'
                'for _, x := range []int{' + csv + '} { if free(x) {fmt.Println("v=1")} else {fmt.Println("v=0")} }}')
        (work / "fee_test.go").write_text(test)
    elif lang == "powershell":
        file, command = "fee.ps1", ["pwsh", "-NoProfile", "-NonInteractive", "-File", "fee.ps1"]
        program = "foreach ($amount in @(" + csv + ")) {\n" + source + "\n[int]$free\n}"
    elif lang == "ruby":
        file, command = "case.rb", ["ruby", "case.rb"]
        program += f"[{csv}].each {{ |x| puts(free(x) ? 1 : 0) }}"
    elif lang == "lua":
        file, command = "case.lua", ["lua5.4", "case.lua"]
        program += "for _, x in ipairs({" + csv + "}) do print(free(x) and 1 or 0) end"
    elif lang == "perl":
        file, command = "case.pl", ["perl", "case.pl"]
        program = f'for my $amount ({csv}) {{\n{source}\nprint(($free ? 1 : 0), "\\n");\n}}'
    elif lang == "ocaml":
        file, command = "case.ml", ["ocaml", "case.ml"]
        program += ';; List.iter (fun x -> print_endline (if free x then "1" else "0")) [' + csv.replace(",", ";") + '];;'
    elif lang == "r":
        file, command = "case.R", ["Rscript", "--vanilla", "case.R"]
        program += f'cat(as.integer(free(c({csv}))), sep="\\n")'
    elif lang == "julia":
        file, command = "case.jl", ["julia", "--startup-file=no", "case.jl"]
        program += f'foreach(x -> println(Int(free(x))), [{csv}])'
    elif lang == "dart":
        file, command = "case.dart", ["dart", "case.dart"]
        program += 'void main() { for(final x in [' + csv + ']) { print(free(x) ? 1 : 0); } }'
    elif lang == "fortran":
        file, compiler, command = "fee.f90", ["gfortran", "fee.f90", "-o", exe], [exe]
        program += 'program test\nlogical, external :: free_fee\n'
        program += '\n'.join(f"print '(I1)', merge(1,0,free_fee({x}))" for x in data) + '\nend program\n'
    elif lang == "prolog":
        file, command = "case.pl", ["swipl", "-q", "-s", "case.pl", "-g", "probe", "-t", "halt"]
        program += f"probe :- forall(member(X,[{csv}]), (free(X) -> writeln(1) ; writeln(0)))."
    else:
        raise ReferenceError(f"missing driver {lang}")
    (work / file).write_text(program, encoding="utf-8")
    if compiler:
        call(compiler, work)
    lines = call(command, work)[0].splitlines()
    if lang == "go":
        lines = [line[2:] for line in lines if line.startswith("v=")]
    if len(lines) != len(data) or any(x.strip() not in ("0", "1") for x in lines):
        raise ReferenceError(f"invalid predicate output: {lines!r}")
    return [x.strip() == "1" for x in lines]


def _clock(lang, source, waves, work):
    outputs = []
    for wave in waves:
        if lang == "vhdl":
            steps = []
            for t in wave:
                steps.append(" ".join(f"{s} <= '{t[s]}';" for s in ("clk", "d", "alt"))
                             + ' wait for 1 ns; write(l, q); writeline(output,l);')
            program = source + "\nuse std.textio.all; entity tb is end; architecture test of tb is "
            program += "signal clk,d,alt,q: bit; begin dut: entity work.ff port map(clk,d,alt,q); "
            program += "process variable l: line; begin wait for 1 ns; " + " ".join(steps) + " wait; end process; end;"
            (work / "ff.vhd").write_text(program)
            call(["ghdl", "-a", "--std=08", "ff.vhd"], work)
            call(["ghdl", "-e", "--std=08", "tb"], work)
            run = ["ghdl", "-r", "--std=08", "tb"]
        else:
            steps = []
            for t in wave:
                steps.append(f"d={t['d']}; alt={t['alt']}; clk={t['clk']}; #1; " + '$display("%b",q);')
            program = source + "\nmodule tb; reg clk,d,alt; wire q; ff dut(clk,d,alt,q); initial begin "
            program += "clk=0; d=0; alt=0; #1; " + " ".join(steps) + " $finish; end endmodule"
            (work / "ff.v").write_text(program)
            mode = "-g2012" if lang == "systemverilog" else "-g2005"
            call(["iverilog", mode, "-s", "tb", "-o", "sim", "ff.v"], work)
            run = ["vvp", "sim"]
        outputs.append(observe(lambda: [int(x) for x in call(run, work)[0].splitlines() if x in ("0", "1")]))
    return outputs


def reference(lang, source, kind, data):
    import layer2_extended as extra
    if lang in extra.IDS:
        return extra.execute(lang, source, kind, data, call)
    with TemporaryDirectory() as temp:
        work = Path(temp)
        if kind == "subtract":
            if ACTIVE.get() is not None:
                import psycopg
                with psycopg.connect("") as conn:
                    conn.execute("create function pg_temp.fee(amount integer) returns integer language plpgsql as $$" + source + "$$")
                    def execute_batch():
                        return [r[0] for r in conn.execute("select pg_temp.fee(x) from unnest(%s::integer[]) "
                                "with ordinality t(x,i) order by i", (data,), prepare=True)]
                    return observe(execute_batch)
            # pg_temp lasts only for this psql connection.
            query = ("create function pg_temp.fee(amount integer) returns integer language plpgsql as $$"
                     + source + "$$;\nselect pg_temp.fee(x) from unnest(array[" + ",".join(map(str, data))
                     + "]) with ordinality as t(x, i) order by i;")
            out = observe(lambda: call(["psql", "-XqAt", "-v", "ON_ERROR_STOP=1"], work, query)[0])
            return [int(line) for line in out.splitlines()]
        if kind == "counter":
            snippets = [source + "\\addtocounter{section}{" + str(delta) +
                        "}\\typeout{BLEDVALUE=\\arabic{section}}" for delta in data]
            program = "\\documentclass{article}\n\\begin{document}\n" + "\n".join(snippets) + "\n\\end{document}\n"
            (work / "counter.tex").write_text(program)
            def counters():
                out = call(["latex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", "counter.tex"], work)[0]
                return [int(x) for x in re.findall(r"^BLEDVALUE=(-?[0-9]+)$", out, re.MULTILINE)]
            return observe(counters)
        if kind in ("cell", "margin", "move", "bindings", "store"):
            import layer2_domains as domain
            if kind in ("cell", "margin"):
                return domain.dom(kind, source, data, work, call)
            return {"move": domain.move, "bindings": domain.bindings, "store": domain.store}[kind](source, data)
        if kind == "add32":
            from layer2_asm import run_instruction
            return run_instruction(lang, source, data, work, call)
        if kind == "outdated":
            (work / "Makefile").write_text(source, encoding="utf-8")
            results = []
            for files in data:
                for name, timestamp in files.items():
                    path = work / name
                    path.touch()
                    os.utime(path, (timestamp, timestamp))
                if "build" not in files:
                    (work / "build").unlink(missing_ok=True)
                rc = observe(lambda: call(["make", "-rRq", "build"], work, allowed=(0, 1), with_status=True))
                results.append(rc == 1)
            return results
        if kind == "predicate":
            return _pred(lang, source, data, work)
        if kind == "edge":
            return _clock(lang, source, data, work)
        if kind == "rounded":
            program = ("identification division.\nprogram-id. sample.\ndata division.\n"
                       "working-storage section.\n" + source + "\nprocedure division.\n")
            for x in data:
                program += f'compute AMOUNT rounded = {x}\n on size error display "overflow"\n'
                program += ' not on size error display AMOUNT\nend-compute\n'
            (work / "field.cob").write_text(program + "stop run.\n")
            exe = work / "field"
            call(["cobc", "-free", "-x", "field.cob", "-o", exe], work)
            raw = observe(lambda: call([exe], work)[0].splitlines())
            return [s if s == "overflow" else format(Decimal(s), "f") for s in raw]
        if kind == "select":
            results = []
            for tables in data:
                conn = sqlite3.connect(":memory:")
                try:
                    conn.execute("create table orders(id text, amount integer)")
                    conn.executemany("insert into orders values (:id,:amount)", tables["orders"])
                    results.append(observe(lambda: sorted(x for x, in conn.execute(source))))
                finally:
                    conn.close()
            return results
        if kind in ("nodes", "first-text"):
            from lxml import etree
            results = []
            if kind == "first-text":
                # Import the unchanged fixture. The observer requests the text
                # serialization so whitespace and ampersands remain observable.
                (work / "fixture.xsl").write_text(source, encoding="utf-8")
                observer = ('<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">'
                            '<xsl:import href="fixture.xsl"/><xsl:output method="text" encoding="UTF-8"/>'
                            '</xsl:stylesheet>')
                (work / "observe.xsl").write_text(observer, encoding="utf-8")
                transform = etree.XSLT(etree.parse(str(work / "observe.xsl")))
            xpath = etree.XPath(source) if kind == "nodes" else None
            for doc in data:
                root = etree.fromstring(doc.encode())
                if kind == "nodes":
                    results.append(observe(lambda: ["".join(n.itertext()) for n in xpath(root)]))
                else:
                    results.append(observe(lambda: str(transform(root))))
            return results
        if kind == "awk":
            return observe(lambda: [call(["gawk", source], work, "\n".join(rows) + ("\n" if rows else ""))[0].splitlines()
                                    for rows in data])
        if kind == "echo-if":
            return observe(lambda: [call(["bash", "--noprofile", "--norc", "-c", "amount=$1\n" + source, "case", str(x)], work)[0].splitlines()
                                    for x in data])
        raise ReferenceError(f"missing driver {lang}")
