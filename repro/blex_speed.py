"""Build real BLEX mouths and standalone x86-64 PE programs for the 82 published fixtures."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import random
import struct
import sys
from time import perf_counter_ns, process_time_ns
from tempfile import TemporaryDirectory

from layer1 import ROOT, cases
from layer2 import same
from layer2_inputs import vectors
from bled import ingest
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from bled.refvm import refvm
from native82 import bridge, pe

PREVIOUS = ROOT / "repro/language-speed-results.json"
PER_INPUT = {"make", "bash", "awk", "xquery", "modelica"}


def publish(folder, data, extension):
    key = sha256(data).hexdigest()
    file = folder / (key + extension)
    if not file.exists():
        file.write_bytes(data)
    return file


def build(row, variant, exe):
    src = row["source"].replace("~", row[variant])
    plan = lower(ingest.read(row["id"], src))
    binary, w, n = bridge.emit(plan)
    unit = pe.build(binary, w, n, exe)
    return plan, binary, w, n, unit


def run_values(exe, k, data, w, n):
    result, = pe.launch(exe, pe.payload(k, data, w))
    return pe.unpack_values(k,result,len(data),n)


def require(got, want):
    if not same(got, want):
        raise ValueError(f"result mismatch: {str(got)[:140]} vs {str(want)[:140]}")


def samples(action, expected, prime=1, clock=perf_counter_ns):
    times = []
    for i in range(prime+5):
        start = clock()
        got = action()
        dt = clock() - start
        require(got,expected)
        if i >= prime:
            times.append(dt)
    return times


def native_samples(exe, plan, inputs, expected, width, outputs, mode):
    # Batch until the wall-clock interval comfortably exceeds the PE clock's resolution.
    reps = max(1, 262144 // len(inputs))
    while reps <= 16777216:
        reply = pe.launch(exe,pe.payload(plan.kind,inputs,width,mode,reps))
        if len(reply) != 10:
            raise ValueError("missing PE timing samples")
        spans = []
        for high,low,*words in reply:
            ns = (high << 32) | low
            if ns > 30_000_000_000:
                raise ValueError("PE clock jumped")
            got = words if mode == 1 else pe.unpack_values(plan.kind,words,len(inputs),outputs)
            require(got,expected)
            spans.append(ns)
        if min(spans[5:]) >= 12_000_000:
            return [round(t/reps) for t in spans[5:]], reps, spans[5:]
        reps *= 4
    raise ValueError("PE clock resolution insufficient")


def measure(row, old, folder, exe):
    k, key = old["kind"], row["id"]
    data, expected = vectors(k)
    variants = []
    for i, version in enumerate(("old","changed")):
        source = row["source"].replace("~",row[version])
        plan = lower(ingest.read(key,source))
        if plan.kind != k:
            raise ValueError("previous operation differs")
        try:
            binary,w,n = bridge.emit(plan)
        except bridge.OutsideABI as exc:
            if i:
                raise ValueError("only one variant emitted") from exc
            # Exercise the changed source independently too.
            other = lower(ingest.read(key,row["source"].replace("~",row["changed"])))
            try:
                bridge.emit(other)
            except bridge.OutsideABI as second:
                if str(second) != str(exc):
                    raise ValueError("inconsistent exclusion") from second
                return {"id":key,"kind":k,"status":"NO_LOWERING","detail":str(exc),
                        "source_sha256":[sha256(row["source"].replace("~",row[v]).encode()).hexdigest()
                                         for v in ("old","changed")]}
            raise ValueError("only one variant rejected")
        got = []
        for x in data:
            request = pe.payload(k,[x],w)[12:]
            vm = refvm.run(binary,req={2:request})
            if vm["stop"] or vm["status"] != 200:
                raise ValueError("BLEX VM rejected or trapped")
            got.append(bridge.decode_output(k, struct.unpack(f"<{n}I", vm["body"])))
        require(got,expected[i])
        serialized = pe.build(binary,w,n,exe)
        actual = run_values(exe,k,data,w,n)
        require(actual,expected[i])
        if same(actual,expected[1-i]):
            raise ValueError("source mutation indistinguishable")
        blob = publish(folder,binary,".blex")
        packed = publish(folder,serialized,".blx4")
        program = publish(folder,exe.read_bytes(),".exe")
        inp = publish(folder,pe.payload(k,data,w),".stdin")
        variants.append({"source_sha256":sha256(source.encode()).hexdigest(),"blex":blob.name,"unit":packed.name,
                         "exe":program.name,"stdin":inp.name,"output":actual})
    if any(variants[0][s]==variants[1][s] for s in ("blex","unit","exe")):
        raise ValueError("identical compiled variants")
    plan = lower(ingest.read(key,row["source"].replace("~",row["old"])))
    original_exe = folder / variants[0]["exe"]
    method = old.get("workload","resident")
    result = {"id":key,"kind":k,"status":"EXECUTED","previous_status":old["status"],"workload":method,
              "variants":variants,"input_words":w,"output_words":n}
    if method == "threshold4096":
        rng = random.Random(8217)
        xs = [rng.randrange(16) for _ in range(4096)]
        require(run_values(original_exe,k,xs,w,n),[x >= 7 for x in xs])
        chk = sum(1+i%127 for i,x in enumerate(xs) if x>=7)
        require([chk],[old["checksum"]])
        def interpreted():
            total = 0
            for i,x in enumerate(xs):
                if plan.execute(x):
                    total += 1+i%127
            return total
        if key == "lua":
            # Windows process CPU time advances in ~15.6 ms ticks. Retain the
            # prior Lua clock, but aggregate enough batches for a nonzero span.
            repetitions = 128
            spans = samples(lambda: [interpreted() for _ in range(repetitions)],
                            [chk]*repetitions,5,process_time_ns)
            if min(spans) < 32_000_000:
                raise ValueError("insufficient CPU timer resolution")
            result["plan_here_ns"] = [round(ns/repetitions) for ns in spans]
            result["plan_cpu_repeats"] = repetitions
            result["plan_cpu_spans_ns"] = spans
        else:
            result["plan_here_ns"] = samples(interpreted,chk,5)
        times, repeat, spans = native_samples(original_exe,plan,xs,[chk],w,n,1)
        result.update(native_ns=times,repeat=repeat,spans_ns=spans,checksum=chk)
    elif method == "launch":
        groups = [[v] for v in data] if key in PER_INPUT else [data]
        def cold():
            return [v for group in groups for v in run_values(original_exe,k,group,w,n)]
        result["native_ns"] = samples(cold,expected[0])
        # Match the previous serialized-plan worker process boundary on this host.
        from layer2_reference import call
        requests = [json.dumps([plan.kind,plan.args,group]) for group in groups]
        def child_plan():
            out = []
            for req in requests:
                text,_ = call([sys.executable,"-I","-B",ROOT/"repro/speed/plan_worker.py"], ROOT, req)
                out.extend(json.loads(text))
            return out
        result["plan_here_ns"] = samples(child_plan,expected[0])
    else:
        result["plan_here_ns"] = samples(lambda: [plan.execute(x) for x in data],expected[0])
        times, repeat, spans = native_samples(original_exe,plan,data,expected[0],w,n,2)
        result.update(native_ns=times,repeat=repeat,spans_ns=spans)
    def from_source():
        _,_,width,outputs,_ = build(row,"old",exe)
        return run_values(exe,k,data,width,outputs)
    result["native_source_ns"] = samples(from_source,expected[0])
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--case")
    args=p.parse_args()
    if os.name != "nt" or platform.machine().lower() not in {"amd64","x86_64"}:
        p.error("the standalone image backend requires Windows x64")
    args.output.mkdir(exist_ok=True,parents=True)
    folder=args.output/"objects"
    folder.mkdir(exist_ok=True)
    old=json.loads(PREVIOUS.read_text(encoding="utf-8"))
    rows=[]
    with TemporaryDirectory() as temp:
        for row,prior in zip(cases(),old["cases"],strict=True):
            if row["id"] != prior["id"]:
                raise ValueError("previous inventory differs")
            if args.case and row["id"] != args.case:
                continue
            if under_pressure():
                raise RuntimeError("memory pressure flag")
            try:
                rec=measure(row,prior,folder,Path(temp)/"test.exe")
            except Exception as exc:
                rec={"id":row["id"],"kind":prior["kind"],"status":"ERROR","detail":f"{type(exc).__name__}: {exc}"}
            print(rec["id"],rec["status"],rec.get("detail",""),flush=True)
            rows.append(rec)
    import importlib.metadata
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as proc:
        cpu = winreg.QueryValueEx(proc,"ProcessorNameString")[0].strip()
    sources = [Path(__file__), *sorted(Path(__file__).with_name("native82").glob("*.py")),
               Path(__file__).with_name("native82") / "driver.wat"]
    hashes = {f.relative_to(ROOT).as_posix():sha256(f.read_bytes().replace(b"\r\n",b"\n")).hexdigest() for f in sources}
    record={"sources":hashes,"host":platform.platform(),"arch":platform.machine(),"cpu":cpu,
            "python":platform.python_version(),"assembler":"wasmtime "+importlib.metadata.version("wasmtime"),
            "previous_sha256":sha256(PREVIOUS.read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
            "cases":rows}
    (args.output/"results.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(dict(Counter(r["status"] for r in rows)),flush=True)
    return int(any(r["status"]=="ERROR" for r in rows))


if __name__ == "__main__":
    if sys.argv[1:2]==["--worker"]:
        del sys.argv[1]
        sys.exit(main())
    if under_pressure():
        sys.exit("memory pressure flag")
    run=run_capped([sys.executable,"-X","utf8","-B",str(Path(__file__).resolve()),"--worker",*sys.argv[1:]],
                   4,1350,cwd=str(ROOT))
    print(run.stdout,end="")
    print(run.stderr,end="",file=sys.stderr)
    sys.exit(run.returncode)
