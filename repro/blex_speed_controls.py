"""Additional same-host originals for the common 4,096-item task on Windows."""
import argparse
import json
import os
from pathlib import Path
import random
import re
import sys
from tempfile import TemporaryDirectory

from layer1 import ROOT, cases
from layer2_reference import call
from speed_predicates import PROGRAMS, write_program
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


def msvc(work, key):
    vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    query = [vswhere,"-latest","-products","*","-requires","Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
             "-find",r"VC\Auxiliary\Build\vcvars64.bat"]
    setup = call(query,work)[0].strip()
    if not Path(setup).is_file():
        raise ValueError("MSVC x64 build environment unavailable")
    src = work / PROGRAMS[key][0]
    code = src.read_text(encoding="utf-8")
    start,end = code.index("static long long now"),code.index("int main(void)")
    code = (code[:start].replace("#include <time.h>","#include <windows.h>")
            + "static long long now(void) { LARGE_INTEGER v; QueryPerformanceCounter(&v); return v.QuadPart; }\n"
            + code[end:])
    code = code.replace("int xs[4096];","LARGE_INTEGER hz; QueryPerformanceFrequency(&hz);\n    int xs[4096];")
    code = code.replace("now() - start;", "(long long)((double)(now()-start)*1e9/hz.QuadPart);")
    src.write_text(code,encoding="utf-8")
    (work/"build.cmd").write_text(f'@call "{setup}" >nul\n@if errorlevel 1 exit /b 1\n'
                                 + f'@cl /O2 {src.name} /Fe:probe.exe\n',encoding="ascii")
    out, err = call(["cmd.exe","/d","/c","build.cmd"],work)
    version = next(line.strip() for line in (err+"\n"+out).splitlines() if "19." in line)
    return version,[work/"probe.exe"]


def observe(key,source,work):
    xs = []
    rng = random.Random(8217)
    for _ in range(4096):
        xs.append(rng.randrange(16))
    checksum = sum(1+i%127 for i,x in enumerate(xs) if x>=7)
    (work/"inputs.txt").write_bytes("".join(f"{x}\n" for x in xs).encode())
    write_program(work,key,source)
    if key in {"c","cpp"}:
        version,command = msvc(work,key)
    else:
        versions = {"rust":["rustc","--version"],"python":[sys.executable,"--version"],
                    "javascript":["node","--version"],"typescript":["node","--version"],
                    "powershell":["pwsh","--version"],"java":["java","--version"],"fsharp":["dotnet","--version"]}
        vout, verr = call(versions[key],work)
        version = (vout.strip() or verr.strip()).splitlines()[0]
        _,build,run = PROGRAMS[key]
        if key == "rust":
            call(["rustc","-O","fee.rs","-o","probe.exe"],work)
            command=[work/"probe.exe"]
        else:
            if build:
                call(build.split(),work)
            command=run.split()
            if command[0]=="PYTHON":
                command[0]=sys.executable
    text,_=call(command,work)
    samples=re.findall(r"^B\s+(\d+)\s+(\d+)\s*$",text,re.MULTILINE)
    if len(samples)!=10 or not all(int(s)>0 and int(check)==checksum for s,check in samples):
        raise ValueError(f"{key}: invalid timing or checksum")
    return {"engine":version,"checksum":checksum,"native_ns":[int(s) for s,_ in samples[5:]]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    selected={"c","cpp","rust","python","javascript","typescript","powershell","java","fsharp"}
    controls={}
    for row in cases():
        key=row["id"]
        if key not in selected:
            continue
        try:
            with TemporaryDirectory() as tmp:
                controls[key]=observe(key,row["source"].replace("~",row["old"]),Path(tmp))
        except Exception as e:
            controls[key]={"unavailable":str(e)[:240]}
        print(key,controls[key].get("engine", controls[key].get("unavailable")),flush=True)
    args.out.write_text(json.dumps(controls,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    if sys.argv[1:2]==["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag")
        r=run_capped([sys.executable,"-X","utf8","-B",str(Path(__file__).resolve()),"--worker",*sys.argv[1:]],
                     4,300,cwd=str(ROOT))
        print(r.stdout,end="")
        print(r.stderr,end="",file=sys.stderr)
        sys.exit(r.returncode)
