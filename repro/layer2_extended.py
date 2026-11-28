"""Independent runners for the second tranche of layer-two fixtures."""
import json
from importlib import metadata
import os
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET


IDS = set("""ada kotlin objc pascal rpg pli abap apex vba elixir scala haskell fsharp matlab sas wolfram
plsql tsql dax powerquery cypher cuda glsl hlsl wgsl metal gdscript verilogams ladder st modelica
cmake hcl nix xquery tla alloy lean openqasm""".split())

PROBES = {
    "ada": ["gnatmake", "--version"], "kotlin": ["kotlinc", "-version"],
    "objc": ["gcc", "--version"], "pascal": ["fpc", "-iV"],
    "elixir": ["elixir", "--version"], "scala": ["scala", "-version"],
    "haskell": ["runghc", "--version"], "fsharp": ["dotnet", "--version"],
    "matlab": ["octave-cli", "--version"], "gdscript": ["godot4", "--version"],
    "lean": ["lean", "--version"], "cmake": ["cmake","--version"],
    "nix": ["nix-instantiate","--version"], "xquery": ["basex","-V","-q","()"],
    "wolfram": ["mathics","--version"], "modelica": ["omc","--version"],
}

# A missing service cannot be inferred from a license or from the source language.
# Describe the exact integration the canonical runner does not provision.
GAPS = {
    "rpg": "IBM i ILE RPG packed-decimal assignment and overflow observer",
    "pli": "Enterprise PL/I FIXED DEC assignment and overflow observer",
    "abap": "SAP ABAP application server/session for CHECK inside a procedure",
    "apex": "authenticated Salesforce Apex sandbox for the static method",
    "vba": "Excel VBA automation host to call the enclosing function",
    "sas": "SAS DATA step session to materialize the filtered dataset",
    "plsql": "Oracle Database session with PL/SQL input and output binds",
    "tsql": "SQL Server session to bind @amount and query @net",
    "dax": "tabular DAX engine with an Amount measure in filter context",
    "powerquery": "Power Query M evaluation host with an amount binding",
    "cuda": "CUDA driver/device and nvcc for the block-indexed kernel",
    "ladder": "PLCopen TC6 ladder simulator that executes the wired network scan",
}

PACKAGES = {"openqasm": "amazon-braket-default-simulator", "cypher": "kuzu",
            "wgsl":"wgpu", "glsl":"moderngl", "hlsl":"moderngl"}


def version(lang, work, call, missing):
    if lang == "metal":
        if sys.platform != "darwin":
            raise missing("Metal requires the macOS reference job")
        driver = Path(__file__).with_name("layer2-metal.swift")
        out = call(["swift",driver],work,allowed=(0,2))[0].strip()
        if out == "NO_DEVICE":
            raise missing("MTLCreateSystemDefaultDevice returned nil on the macOS runner")
        return "Metal / " + out + " / " + call(["sw_vers","-productVersion"],work)[0].strip()
    if lang == "st":
        if not shutil.which("iec2c") or not os.environ.get("BLED_MATIEC_LIB"):
            raise missing("MatIEC iec2c and C runtime library")
        return call(["iec2c","-v"],work)[0].strip().splitlines()[0] + " / " + os.environ.get("BLED_MATIEC_REV","local")
    if lang == "verilogams":
        return call(["openvaf-r","--version"],work)[0].strip() + " / " + next(x.strip("* ") for x in call(["ngspice","--version"],work)[0].splitlines() if "ngspice-" in x)
    if lang in GAPS:
        raise missing(GAPS[lang])
    if lang in PACKAGES:
        pkg = PACKAGES[lang]
        try:
            name = pkg + " " + metadata.version(pkg)
        except metadata.PackageNotFoundError as exc:
            raise missing(pkg) from exc
        if lang in ("glsl", "hlsl"):
            from layer2_gpu import context
            ctx = context()
            name += " / " + ctx.info["GL_RENDERER"] + " / " + ctx.info["GL_VERSION"]
            ctx.release()
            if lang == "hlsl":
                name += " / " + call(["glslangValidator", "--version"], work)[0].splitlines()[0]
        return name
    if lang in ("tla", "alloy"):
        jar = os.environ.get("BLED_" + lang.upper() + "_JAR")
        if not jar or not Path(jar).is_file():
            raise missing(f"{lang} jar (BLED_{lang.upper()}_JAR)")
        import hashlib
        return f"{Path(jar).name} sha256 " + hashlib.sha256(Path(jar).read_bytes()).hexdigest()[:16]
    if lang == "hcl":
        path = shutil.which("bled-hcl-observe")
        if not path:
            raise missing("HashiCorp HCL v2 evaluation helper")
        lines = call(["go","version","-m",path],work)[0].splitlines()
        return next(s.strip() for s in lines if "github.com/hashicorp/hcl/v2" in s)
    out, err = call(PROBES[lang], work)
    lines = (out + "\n" + err).strip().splitlines()
    if lang in ("kotlin", "scala", "elixir"):
        return next((x for x in lines if lang in x.lower() or "kotlinc" in x), lines[-1])
    return lines[0]


def _pred(lang, source, data, work, call):
    csv = ",".join(map(str,data))
    program = source + "\n"
    build = None
    if lang == "ada":
        (work/"free.adb").write_text(source)
        file = "main.adb"
        program = ('with Ada.Text_IO; use Ada.Text_IO; with Free; procedure Main is begin\n' +
                   '\n'.join(f'if Free({n}) then Put_Line("1"); else Put_Line("0"); end if;' for n in data) +
                   '\nend Main;')
        build, cmd = ["gnatmake","-q",file], [work/"main"]
    elif lang == "kotlin":
        file, cmd = "fee.kts", ["kotlinc","-script","fee.kts"]
        program += "for (x in listOf("+csv+")) println(if (free(x)) 1 else 0)"
    elif lang == "objc":
        file = "fee.m"
        program = ('#include <objc/runtime.h>\n#include <stdio.h>\n'
                   '__attribute__((objc_root_class)) @interface Fee\n- (int)freeFee:(int)amount;\n@end\n' +
                   source + '\nint main(void){Fee *f=class_createInstance(objc_getClass("Fee"),0);\n' +
                   '\n'.join(f'printf("%d\\n",[f freeFee:{n}]);' for n in data) + '\nreturn 0;}')
        build, cmd = ["gcc",file,"-lobjc","-o","fee"], [work/"fee"]
    elif lang == "pascal":
        # The routine lives in the unit implementation. Add the observation
        # in the unit initialization section so its private visibility survives.
        body, end = source.rsplit("end.", 1)
        if end.strip():
            raise ValueError("unexpected Pascal unit trailer")
        init = "\n".join(f"writeln(ord(FreeFee({n})));" for n in data)
        (work/"fees.pas").write_text(body + "initialization\n" + init + "\nend.")
        file, program = "probe.pas", "program Probe; uses Fees; begin end."
        build, cmd = ["fpc","-Mdelphi",file], [work/"probe"]
    elif lang == "elixir":
        file, cmd = "fee.exs", ["elixir","--erl","+S 2","fee.exs"]
        program += "Enum.each(["+csv+"], fn x -> IO.puts(if Fee.free(x), do: 1, else: 0) end)"
    elif lang == "scala":
        file, cmd = "fee.scala", ["scala","-nc","fee.scala"]
        program += "List("+csv+").foreach(x => println(if (Fee.free(x)) 1 else 0))"
    elif lang == "haskell":
        file, cmd = "Fee.hs", ["runghc","Fee.hs"]
        program += 'main = mapM_ (\\x -> putStrLn (if free x then "1" else "0")) ['+csv+']'
    elif lang == "fsharp":
        file, cmd = "fee.fsx", ["dotnet","fsi","--exec","fee.fsx"]
        program += 'for x in ['+csv.replace(",",";")+'] do printfn "%d" (if free x then 1 else 0)'
    elif lang == "matlab":
        (work/"freeFee.m").write_text(source)
        file, cmd = "probe.m", ["octave-cli","--quiet","--no-init-file","probe.m"]
        program = 'for x = ['+csv+']; fprintf("%d\\n", freeFee(x)); end'
    elif lang == "wolfram":
        file, cmd = "fee.m", ["mathics","-q","-f","fee.m"]
        program += 'Scan[(Print[Boole[free[#]]]) &, {' + csv + '}]'
    elif lang == "gdscript":
        file, cmd = "fee.gd", ["godot4","--headless","--path",str(work),"--script","fee.gd"]
        (work/"project.godot").write_text('config_version=5\n[application]\nconfig/name="probe"')
        program = "extends SceneTree\n"+source+'\nfunc _init():\n\tfor x in ['+csv+']:\n\t\tprint(int(free_fee(x)))\n\tquit()'
    elif lang == "lean":
        file, cmd = "Fee.lean", ["lean","--run","Fee.lean"]
        program += 'def main : IO Unit := do\n  for x in (['+csv+'] : List Nat) do\n    IO.println (if free x then 1 else 0)'
    else:
        raise ValueError("no predicate reference for "+lang)
    (work/file).write_text(program,encoding="utf-8")
    if build:
        call(build,work)
    out = call(cmd,work)[0]
    return [line.strip()=="1" for line in out.splitlines() if line.strip() in ("0","1")]


def execute(lang, source, kind, data, call):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        if lang == "metal":
            (work/"scale.metal").write_text(source)
            driver = Path(__file__).with_name("layer2-metal.swift")
            return json.loads(call(["swift",driver,work/"scale.metal"],work,json.dumps(data))[0])
        if lang in ("modelica","verilogams","st"):
            from layer2_industrial import run_analog, run_modelica, run_st
            return {"modelica":run_modelica, "verilogams":run_analog, "st":run_st}[lang](source,data,work,call)
        if lang in ("glsl","hlsl","wgsl"):
            from layer2_gpu import observe
            return observe(lang, source, data, work, call)
        if lang in ("tla","alloy"):
            from layer2_logic import observe
            return observe(lang, source, data, work, call)
        if kind == "predicate":
            return _pred(lang,source,data,work,call)
        if lang == "cmake":
            program = source + "\n"
            for key in data:
                program += ('if(DEFINED '+key+')\nmessage("VALUE=${'+key+'}")\nelse()\nmessage("ABSENT")\nendif()\n')
            (work/"probe.cmake").write_text(program)
            out, err = call(["cmake","-P","probe.cmake"], work)
            return [None if x=="ABSENT" else x[6:] for x in (out+err).splitlines() if x=="ABSENT" or x.startswith("VALUE=")]
        if lang == "nix":
            (work/"source.nix").write_text(source)
            keys = " ".join(json.dumps(k) for k in data)
            expr = 'let v = import ./source.nix; in map (k: if builtins.hasAttr k v then toString (builtins.getAttr k v) else null) ['+keys+']'
            (work/"probe.nix").write_text(expr)
            return json.loads(call(["nix-instantiate","--eval","--strict","--json","probe.nix"],work)[0])
        if lang == "hcl":
            return json.loads(call(["bled-hcl-observe",*data], work, source)[0])
        if lang == "xquery":
            (work/"query.xq").write_text(source)
            result = []
            for doc in data:
                (work/"data.xml").write_text(doc)
                out = call(["basex","-idata.xml","query.xq"],work)[0]
                result.append(["".join(e.itertext()) for e in ET.fromstring("<r>"+out+"</r>")])
            return result
        if lang == "cypher":
            import kuzu
            db = kuzu.Database(":memory:", buffer_pool_size=64<<20, max_num_threads=1, max_db_size=256<<20)
            conn = kuzu.Connection(db)
            conn.execute("CREATE NODE TABLE Order(id STRING, amount INT64, PRIMARY KEY(id))")
            result = []
            for rows in data:
                conn.execute("MATCH (o:Order) DELETE o")
                for row in rows:
                    conn.execute("CREATE (:Order {id:$id, amount:$amount})",row)
                query = conn.execute(source)
                ids = []
                while query.has_next():
                    ids.append(query.get_next()[0]["id"])
                result.append(sorted(ids))
            return result
        if lang == "openqasm":
            from braket.default_simulator import StateVectorSimulator
            from braket.ir.openqasm import Program
            result = []
            original = StateVectorSimulator().run(Program(source=source), shots=1)
            for index in data:
                try:
                    observed = StateVectorSimulator().run(Program(source=source+f" measure q[{index}];"), shots=1)
                    second = int(observed.measurements[0][-1])
                except IndexError as exc:
                    if "out of range for qubit register" not in str(exc):
                        raise
                    second = "out-of-range"
                result.append([int(original.measurements[0][0]), second])
            return result
        raise ValueError("no reference execution profile: "+lang)

