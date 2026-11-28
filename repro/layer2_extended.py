"""Independent runners for the second tranche of layer-two fixtures."""

import json
from importlib import metadata
from speed_scopes import ACTIVE, native_samples, observe as sample
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET


IDS = set(
    """ada kotlin objc pascal rpg pli abap apex vba elixir scala haskell fsharp matlab sas wolfram
plsql tsql dax powerquery cypher cuda glsl hlsl wgsl metal gdscript verilogams ladder st modelica
cmake hcl nix xquery tla alloy lean openqasm""".split()
)

PROBES = {
    "ada": ["gnatmake", "--version"],
    "kotlin": ["kotlinc", "-version"],
    "objc": ["gcc", "--version"],
    "pascal": ["fpc", "-iV"],
    "elixir": ["elixir", "--version"],
    "scala": ["scala", "-version"],
    "haskell": ["runghc", "--version"],
    "fsharp": ["dotnet", "--version"],
    "matlab": ["octave-cli", "--version"],
    "gdscript": ["godot4", "--version"],
    "lean": ["lean", "--version"],
    "cmake": ["cmake", "--version"],
    "nix": ["nix-instantiate", "--version"],
    "xquery": ["basex", "-V", "-q", "()"],
    "wolfram": ["mathics", "--version"],
    "modelica": ["omc", "--version"],
}


# A missing service cannot be inferred from a license or from the source language.
# Describe the exact integration the canonical runner does not provision.
class NoReference(Exception):
    """No independent reference integration has been established for this row."""


GAPS = {
    "rpg": "IBM i ILE RPG packed-decimal assignment and overflow observer",
    "pli": "Enterprise PL/I FIXED DEC assignment and overflow observer",
}

PACKAGES = {
    "openqasm": "amazon-braket-default-simulator",
    "wgsl": "wgpu",
    "glsl": "moderngl",
    "hlsl": "moderngl",
}


def sf_command():
    path = Path(shutil.which("sf"))
    entry = path.parent.parent / "@salesforce" / "cli" / "bin" / "run.js"
    if os.name == "nt" and entry.is_file():
        return ["node", entry]
    return [str(path)]


def version(lang, work, call, missing):
    if lang == "wolfram":
        if not shutil.which("mathics"):
            raise missing("Mathics3")
        return "Mathics3 " + metadata.version("Mathics3")
    if lang == "xquery" and shutil.which("dpkg-query"):
        if not shutil.which("basex"):
            raise missing("BaseX")
        return "BaseX " + call(["dpkg-query", "-W", "-f=${Version}", "basex"], work)[0].strip()
    if lang == "cuda":
        if shutil.which("nvidia-smi") and not shutil.which("nvcc"):
            try:
                from layer2_nvrtc import engine_version
                return engine_version()
            except (ImportError, metadata.PackageNotFoundError) as exc:
                raise missing("install the NVRTC reference extras or nvcc") from exc
        if not shutil.which("nvcc") or not shutil.which("nvidia-smi"):
            raise missing("nvcc and an NVIDIA CUDA device are required")
        gpu = call(["nvidia-smi", "-L"], work)[0].strip()
        if not gpu.startswith("GPU "):
            raise missing("no CUDA device reported by nvidia-smi")
        return call(["nvcc", "--version"], work)[0].splitlines()[-1]
    if lang == "apex":
        if not shutil.which("sf"):
            raise missing("Salesforce CLI and an authenticated sandbox (BLED_APEX_ORG)")
        if not os.environ.get("BLED_APEX_ORG"):
            out = call([*sf_command(), "org", "list", "auth", "--json"], work)[0]
            # Disclose only the count. Never publish aliases, identities or credentials.
            count = len(json.loads(out)["result"])
            raise missing(f"Salesforce CLI present; {count} authorized org(s); no sandbox selected (BLED_APEX_ORG)")
        return call([*sf_command(), "version"], work)[0].strip()
    if lang == "sas":
        if not shutil.which("sas"):
            raise missing("SAS batch executable and session")
        return call(["sas", "-version"], work)[0].strip()
    if lang == "abap":
        path = os.environ.get("BLED_ABAP_TOOLS")
        if not path:
            raise missing("abaplint transpiler and runtime")
        package = Path(path) / "node_modules/@abaplint/transpiler-cli/package.json"
        return "abaplint transpiler/runtime " + json.loads(package.read_text())["version"]
    if lang in ("vba", "tsql", "powerquery", "dax"):
        import layer2_windows

        return layer2_windows.version(lang, work, call, missing)
    if lang in ("plsql", "cypher"):
        if not os.environ.get("BLED_LAYER2_DBS"):
            raise missing("disposable Oracle Free and Neo4j CI services (BLED_LAYER2_DBS)")
        if lang == "plsql":
            out = _oracle("select banner from v$version where rownum = 1;", work, call)
            return out.strip()
        with _neo4j() as driver:
            return driver.get_server_info().agent
    if lang == "metal":
        if sys.platform != "darwin":
            raise missing("Metal requires the macOS reference job")
        driver = Path(__file__).with_name("layer2-metal.swift")
        out = call(["swift", driver], work, allowed=(0, 2))[0].strip()
        if out == "NO_DEVICE":
            raise missing("MTLCreateSystemDefaultDevice returned nil on the macOS runner")
        return "Metal / " + out + " / " + call(["sw_vers", "-productVersion"], work)[0].strip()
    if lang == "ladder":
        if not os.environ.get("BLED_BEREMIZ"):
            raise missing("Beremiz PLCopen import and MatIEC code generator")
        return "Beremiz 1.5.1 + MatIEC " + os.environ["BLED_MATIEC_REV"][:12]
    if lang == "st":
        if not shutil.which("iec2c") or not os.environ.get("BLED_MATIEC_LIB"):
            raise missing("MatIEC iec2c and C runtime library")
        return (
            call(["iec2c", "-v"], work)[0].strip().splitlines()[0]
            + " / "
            + os.environ.get("BLED_MATIEC_REV", "local")
        )
    if lang == "verilogams":
        compiler = call(["openvaf-r", "--version"], work)[0].strip()
        simulator = call(["ngspice", "--version"], work)[0].splitlines()
        return compiler + " / " + next(line.strip("* ") for line in simulator if "ngspice-" in line)
    if lang in GAPS:
        raise NoReference(GAPS[lang])
    if lang in PACKAGES:
        pkg = PACKAGES[lang]
        try:
            name = pkg + " " + metadata.version(pkg)
        except metadata.PackageNotFoundError as exc:
            raise missing(pkg) from exc
        if lang == "wgsl":
            import wgpu

            adapter = wgpu.gpu.request_adapter_sync(power_preference="low-power")
            name += " / " + adapter.info["device"]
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
        lines = call(["go", "version", "-m", path], work)[0].splitlines()
        return next(s.strip() for s in lines if "github.com/hashicorp/hcl/v2" in s)
    out, err = call(PROBES[lang], work)
    lines = (out + "\n" + err).strip().splitlines()
    if lang in ("kotlin", "scala", "elixir"):
        return next((x for x in lines if lang in x.lower() or "kotlinc" in x), lines[-1])
    return lines[0]


def _pred(lang, source, data, work, call):
    csv = ",".join(map(str, data))
    program = source + "\n"
    build = None
    if lang == "ada":
        (work / "free.adb").write_text(source)
        file = "main.adb"
        program = (
            "with Ada.Text_IO; use Ada.Text_IO; with Free; procedure Main is begin\n"
            + "\n".join(f'if Free({n}) then Put_Line("1"); else Put_Line("0"); end if;' for n in data)
            + "\nend Main;"
        )
        build, cmd = ["gnatmake", "-q", file], [work / "main"]
    elif lang == "kotlin":
        file, cmd = "fee.kts", ["kotlinc", "-script", "fee.kts"]
        program += "for (x in listOf(" + csv + ")) println(if (free(x)) 1 else 0)"
    elif lang == "objc":
        file = "fee.m"
        program = (
            "#include <objc/runtime.h>\n#include <stdio.h>\n"
            "__attribute__((objc_root_class)) @interface Fee\n- (int)freeFee:(int)amount;\n@end\n"
            + source
            + '\nint main(void){Fee *f=class_createInstance(objc_getClass("Fee"),0);\n'
            + "\n".join(f'printf("%d\\n",[f freeFee:{n}]);' for n in data)
            + "\nreturn 0;}"
        )
        build, cmd = ["gcc", file, "-lobjc", "-o", "fee"], [work / "fee"]
    elif lang == "pascal":
        # The routine lives in the unit implementation. Add the observation
        # in the unit initialization section so its private visibility survives.
        body, end = source.rsplit("end.", 1)
        if end.strip():
            raise ValueError("unexpected Pascal unit trailer")
        init = "\n".join(f"writeln(ord(FreeFee({n})));" for n in data)
        (work / "fees.pas").write_text(body + "initialization\n" + init + "\nend.")
        file, program = "probe.pas", "program Probe; uses Fees; begin end."
        build, cmd = ["fpc", "-Mdelphi", file], [work / "probe"]
    elif lang == "elixir":
        file, cmd = "fee.exs", ["elixir", "--erl", "+S 2", "fee.exs"]
        program += "Enum.each([" + csv + "], fn x -> IO.puts(if Fee.free(x), do: 1, else: 0) end)"
    elif lang == "scala":
        file, cmd = "fee.scala", ["scala", "-nc", "fee.scala"]
        program += "List(" + csv + ").foreach(x => println(if (Fee.free(x)) 1 else 0))"
    elif lang == "haskell":
        file, cmd = "Fee.hs", ["runghc", "Fee.hs"]
        program += 'main = mapM_ (\\x -> putStrLn (if free x then "1" else "0")) [' + csv + "]"
    elif lang == "fsharp":
        file, cmd = "fee.fsx", ["dotnet", "fsi", "--exec", "fee.fsx"]
        program += "for x in [" + csv.replace(",", ";") + '] do printfn "%d" (if free x then 1 else 0)'
    elif lang == "matlab":
        (work / "freeFee.m").write_text(source)
        file, cmd = "probe.m", ["octave-cli", "--quiet", "--no-init-file", "probe.m"]
        program = "for x = [" + csv + ']; fprintf("%d\\n", freeFee(x)); end'
    elif lang == "wolfram":
        file, cmd = "fee.m", ["mathics", "-q", "-f", "fee.m"]
        if ACTIVE.get() is not None:
            import re
            program += ("Do[t = AbsoluteTiming[Map[Function[x,Boole[free[x]]], {" + csv
                        + '}]]; Print["BLED ",Round[1000000000*t[[1]]]," ",'
                        + 'StringJoin[Map[ToString,t[[2]]]]],{6}]')
            (work / file).write_text(program, encoding="utf-8")
            out = call(cmd, work)[0]
            readings = re.findall(r"^BLED\s+(\d+)\s+([01]+)\s*$", out, re.MULTILINE)
            return native_samples([(int(ns), [v == "1" for v in bits]) for ns, bits in readings])
        program += "Scan[(Print[Boole[free[#]]]) &, {" + csv + "}]"
    elif lang == "gdscript":
        file, cmd = "fee.gd", ["godot4", "--headless", "--path", str(work), "--script", "fee.gd"]
        (work / "project.godot").write_text('config_version=5\n[application]\nconfig/name="probe"')
        program = (
            "extends SceneTree\n"
            + source
            + "\nfunc _init():\n\tfor x in ["
            + csv
            + "]:\n\t\tprint(int(free_fee(x)))\n\tquit()"
        )
    elif lang == "lean":
        file, cmd = "Fee.lean", ["lean", "--run", "Fee.lean"]
        program += "instance (x : Nat) : Decidable (free x) := by unfold free; infer_instance\n"
        program += (
            "def main : IO Unit := do\n  for x in (["
            + csv
            + "] : List Nat) do\n    IO.println (if free x then 1 else 0)"
        )
    else:
        raise ValueError("no predicate reference for " + lang)
    (work / file).write_text(program, encoding="utf-8")
    if build:
        call(build, work)
    out = call(cmd, work)[0]
    return [line.strip() == "1" for line in out.splitlines() if line.strip() in ("0", "1")]


def _oracle(query, work, call):
    # The CI service is disposable and local; the public CLI cannot enter this driver.
    script = (
        "whenever sqlerror exit failure\nset heading off feedback off pages 0 serveroutput on\n"
        + query
        + "\nexit\n"
    )
    return call(
        [
            "docker",
            "exec",
            "-i",
            os.environ["BLED_ORACLE_CONTAINER"],
            "sqlplus",
            "-L",
            "-S",
            "bled/bled-ci-only@//localhost/FREEPDB1",
        ],
        work,
        script,
    )[0]


def _neo4j():
    from neo4j import GraphDatabase

    return GraphDatabase.driver("bolt://127.0.0.1:7687", auth=None, connection_timeout=10)


def execute(lang, source, kind, data, call):
    with TemporaryDirectory(dir=os.environ.get("BLED_ABAP_TOOLS") if lang == "abap" else None) as tmp:
        work = Path(tmp)
        if lang == "abap":
            (work / "src").mkdir()
            program = (
                "REPORT zfee.\nFORM test USING amount TYPE i.\n"
                + source
                + "\nWRITE / 'hit'.\nENDFORM.\nSTART-OF-SELECTION.\n"
            )
            program += "\n".join(f"PERFORM test USING {n}.\nWRITE / 'end'." for n in data)
            (work / "src/zfee.prog.abap").write_text(program)
            (work / "abap_transpile.json").write_text(
                json.dumps(
                    {
                        "input_folder": "src",
                        "output_folder": "output",
                        "libs": [],
                        "write_unit_tests": False,
                        "options": {"ignoreSyntaxCheck": False},
                    }
                )
            )
            tool = (
                Path(os.environ["BLED_ABAP_TOOLS"]) / "node_modules/@abaplint/transpiler-cli/abap_transpile"
            )
            call(["node", tool], work)
            lines = sample(lambda: call(["node", "output/project/zfee.prog.mjs"], work)[0].splitlines())
            values, hit = [], False
            for line in lines:
                if line == "hit":
                    hit = True
                elif line == "end":
                    values.append(hit)
                    hit = False
                else:
                    raise ValueError("unexpected ABAP output")
            return values
        if lang == "apex":
            import re
            from layer2_vendor import program
            (work / "probe.apex").write_text(program(lang, source, data), encoding="utf-8")
            raw = call([*sf_command(), "apex", "run", "--target-org", os.environ["BLED_APEX_ORG"],
                        "--file", "probe.apex", "--json"], work, allowed=(0, 1))[0]
            reply = json.loads(raw)
            result = reply.get("result", {})
            if reply["status"] != 0 or not (result.get("compiled") and result.get("success")):
                raise ValueError("Salesforce anonymous Apex did not compile and execute")
            hits = re.findall(r"\|USER_DEBUG\|\[\d+\]\|ERROR\|BLED=(\[[^\n]*?\])", result["logs"])
            if len(hits) != 1:
                raise ValueError("expected one Apex result in the execution log")
            return json.loads(hits[0])
        if lang == "cuda":
            if not shutil.which("nvcc"):
                from layer2_nvrtc import execute as launch
                return launch(source, data)
            from layer2_gpu import cuda

            return cuda(source, data, work, call)
        if lang == "sas":
            result = []
            for rows in data:
                setup = "data orders; length id $10 amount 8;\n"
                for row in rows:
                    amount = "." if row["amount"] is None else str(row["amount"])
                    setup += f"id='{row['id']}'; amount={amount}; output;\n"
                setup += "stop;run;\n"
                output = "data _null_; set big; file 'rows.txt' dlm='|'; put id amount; run;"
                (work / "fee.sas").write_text(setup + source + "\n" + output)
                (work / "rows.txt").write_text("")
                call(["sas", "-sysin", "fee.sas", "-log", "run.log", "-print", "out.lst"], work)
                observed = []
                for line in (work / "rows.txt").read_text().splitlines():
                    name, amount = (cell.strip() for cell in line.split("|"))
                    observed.append({"id": name, "amount": None if amount == "." else int(amount)})
                result.append(observed)
            return result
        if lang in ("vba", "tsql", "powerquery", "dax"):
            import layer2_windows

            return layer2_windows.execute(lang, source, data, work, call)
        if lang == "metal":
            (work / "scale.metal").write_text(source)
            driver = Path(__file__).with_name("layer2-metal.swift")
            if ACTIVE.get() is not None:
                raw = call(["swift", driver, work / "scale.metal", "--timed"], work, json.dumps(data))[0]
                return native_samples([(r["ns"], r["values"]) for r in json.loads(raw)])
            return json.loads(call(["swift", driver, work / "scale.metal"], work, json.dumps(data))[0])
        if lang in ("modelica", "verilogams", "st", "ladder"):
            from layer2_industrial import run_analog, run_modelica, run_st, run_ladder

            return {"modelica": run_modelica, "verilogams": run_analog, "st": run_st, "ladder": run_ladder}[
                lang
            ](source, data, work, call)
        if lang in ("glsl", "hlsl", "wgsl"):
            from layer2_gpu import observe

            return observe(lang, source, data, work, call)
        if lang in ("tla", "alloy"):
            from layer2_logic import observe

            return observe(lang, source, data, work, call)
        if kind == "predicate":
            return _pred(lang, source, data, work, call)
        if lang == "cmake":
            program = source + "\n"
            for key in data:
                program += (
                    "if(DEFINED "
                    + key
                    + ')\nmessage("VALUE=${'
                    + key
                    + '}")\nelse()\nmessage("ABSENT")\nendif()\n'
                )
            (work / "probe.cmake").write_text(program)
            out, err = sample(lambda: call(["cmake", "-P", "probe.cmake"], work))
            return [
                None if x == "ABSENT" else x[6:]
                for x in (out + err).splitlines()
                if x == "ABSENT" or x.startswith("VALUE=")
            ]
        if lang == "nix":
            (work / "source.nix").write_text(source)
            keys = " ".join(json.dumps(k) for k in data)
            expr = (
                "let v = import ./source.nix; in map (k: if builtins.hasAttr k v then builtins.getAttr k v else null) ["
                + keys
                + "]"
            )
            (work / "probe.nix").write_text(expr)
            return sample(lambda: json.loads(call(["nix-instantiate", "--eval", "--strict", "--json", "probe.nix"], work)[0]))
        if lang == "hcl":
            if ACTIVE.get() is not None:
                return native_samples(json.loads(call(["bled-hcl-observe", "--timed", *data], work, source)[0]))
            return json.loads(call(["bled-hcl-observe", *data], work, source)[0])
        if lang == "xquery":
            (work / "query.xq").write_text(source)
            result = []
            for doc in data:
                (work / "data.xml").write_text(doc)
                out = sample(lambda: call(["basex", "-idata.xml", "query.xq"], work)[0])
                result.append(["".join(e.itertext()) for e in ET.fromstring("<r>" + out + "</r>")])
            return result
        if lang == "plsql":
            if ACTIVE.get() is not None:
                import oracledb
                with oracledb.connect(user="bled", password="bled-ci-only", dsn="localhost:1521/FREEPDB1") as conn:
                    with conn.cursor() as cursor:
                        net = cursor.var(int)
                        cursor.prepare("declare amount number := :x; net number; begin " + source + " :result := net; end;")
                        def execute_batch():
                            result = []
                            for x in data:
                                cursor.execute(None, x=x, result=net)
                                result.append(int(net.getvalue()))
                            return result
                        return sample(execute_batch)
            blocks = [
                f"declare amount number := {x}; net number; begin\n"
                + source
                + "\ndbms_output.put_line(net); end;\n/"
                for x in data
            ]
            return sample(lambda: [int(v) for v in _oracle("\n".join(blocks), work, call).splitlines() if v.strip()])
        if lang == "cypher":
            result = []
            with _neo4j() as driver, driver.session() as session:
                for rows in data:
                    with session.begin_transaction() as tx:
                        tx.run("UNWIND $rows AS r CREATE (o:Order) SET o = r", rows=rows).consume()
                        result.append(sample(lambda: sorted(record["o"]["id"] for record in tx.run(source))))
                        tx.rollback()
            return result
        if lang == "openqasm":
            from braket.default_simulator import StateVectorSimulator
            from braket.ir.openqasm import Program

            def simulate():
                result = []
                original = StateVectorSimulator().run(Program(source=source), shots=1)
                for index in data:
                    try:
                        observed = StateVectorSimulator().run(
                            Program(source=source + f" measure q[{index}];"), shots=1
                        )
                        second = int(observed.measurements[0][-1])
                    except IndexError as exc:
                        if "out of range for qubit register" not in str(exc):
                            raise
                        second = "out-of-range"
                    result.append([int(original.measurements[0][0]), second])
                return result
            return sample(simulate)
        raise ValueError("no reference execution profile: " + lang)
