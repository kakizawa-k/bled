"""Exercise stored executables on different inputs and demonstrate two rejection paths."""
import argparse
import json
import os
import shutil
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from layer1 import cases, ROOT
from layer2 import same
from layer2_inputs import vectors
from bled import ingest
from bled.blex.blex import Blex, CODE, rebuild
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from bled.refvm import refvm
from native82 import pe

ALTERNATES = {
    "add32":[{"eax":0,"w1":4294967295,"a1":53}],
    "predicate":[1,5,6,7,8,15,1000000],
    "bounded-predicate":[-16,-1,5,7,14],
    "decimal-fit":["-00000.01000","0000012.340010","000000000000000001.230000","-999999.00"],
    "rounded":["0.009999","000000.004999","012.995000","99999999.994999","123456789123.999999"],
    "bindings":[[["urn:z","urn:amount",7],["urn:a","urn:amount",8],["urn:a","urn:other",9],
                 ["urn:a","urn:amount",9],["urn:z","urn:amount",7]]],
    "awk":[[" z\t7","A\t-8","b 000012","z 7"]],
    "edge":[[{"clk":c,"d":d,"alt":a} for c,d,a in [(1,1,0),(1,0,1),(0,0,1),(1,0,1),(1,1,0)]]],
    "rung":[[{"Start":False,"Enable":True},{"Start":True,"Enable":True},{"Start":False,"Enable":False}]],
    "move":[{"mode":"G91","x":-4,"y":-6},{"mode":"G90","x":15,"y":2}],
    "variable":["Workers","missing","WORKERS"],
    "attribute":["Workers","missing","workers"],
    "store":[{"offset":2,"count":2,"buffer":[1,2,3,4,-2]}],
    "block-store":[{"lanes":3,"groups":1,"buffer":[1,2,3,4,5]}],
    "grid-store":[{"lanes":2,"groups":2,"buffer":[1,2,3,4,5]}],
    "margin":[{"base":-3,"classes":["fee","other"],"inline":11},{"base":-3,"classes":["big","fee"]},{"base":-3,"classes":["other"]}],
}
ORDERS=[{"id":c,"amount":a} for c,a in [("z",8),("B",None),("a",7),("z",8),("A",-1),("B",9)]]
ALTERNATES.update(select=[{"orders":ORDERS}], **{"filter-rows":[ORDERS],"graph-nodes":[ORDERS]})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    args=p.parse_args()
    folder=args.directory.resolve()
    record=json.loads((folder/"results.json").read_text(encoding="utf-8"))
    objects=folder/"objects"
    count=0
    for f,r in zip(cases(),record["cases"],strict=True):
        if f["id"]!=r["id"]:
            raise ValueError("inventory changed")
        k=r["kind"]
        if r["status"]!="EXECUTED" or k not in ALTERNATES:
            continue
        for variant,part in zip(("old","changed"),r["variants"],strict=True):
            plan=lower(ingest.read(f["id"],f["source"].replace("~",f[variant])))
            xs=ALTERNATES[k]
            req=pe.payload(k,xs,r["input_words"])
            [out]=pe.launch(objects/part["exe"],req)
            got=pe.unpack_values(k,out,len(xs),r["output_words"])
            if not same(got,[plan.execute(x) for x in xs]):
                raise ValueError(f"{f['id']} {variant} failed additional inputs: {got}")
            count+=1
    print("Additional input batches matched the plan in",count,"source variants.")
    row=next(r for r in record["cases"] if r["id"]=="c")
    blob=(objects/row["variants"][0]["blex"]).read_bytes()
    damaged=bytearray(blob)
    damaged[-1]^=1
    if refvm.verify(bytes(damaged))[0]==0:
        raise ValueError("corrupt file accepted")
    bx=Blex(blob)
    code=bytearray(bx.code)
    pc=next(pc for pc,op,args in bx.ins if op=="LTU")
    code[pc]=CODE["EQ"]
    mutant=rebuild(bx,code=bytes(code))
    if refvm.verify(mutant)!=(0,0):
        raise ValueError("semantic mutation must still pass binary verification")
    xs,expected=vectors("predicate")
    with TemporaryDirectory() as tmp:
        standalone=Path(tmp)/"standalone.exe"
        shutil.copyfile(objects/row["variants"][0]["exe"],standalone)
        windir=os.environ["SystemRoot"]
        minimal={"SystemRoot":windir,"WINDIR":windir,"PATH":str(Path(windir)/"System32")}
        direct=run_capped([str(standalone)],1,30,cwd=tmp,env=minimal,stdin_bytes=pe.payload("predicate",xs,1))
        if direct.returncode or direct.stdout.strip()!="".join(f"{int(v):08x}" for v in expected[0]):
            raise ValueError("isolated executable produced a different response")
        print("Ran the C executable alone with only System32 on PATH.")
        exe=Path(tmp)/"changed.exe"
        pe.build(mutant,1,1,exe)
        [out]=pe.launch(exe,pe.payload("predicate",xs,1))
        if same(pe.unpack_values("predicate",out,len(xs),1),expected[0]):
            raise ValueError("wrong native comparison escaped detection")
    print("Rejected corrupted bytes and detected a valid PE with a changed comparison.")


if __name__=="__main__":
    if sys.argv[1:2]==["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag")
        r=run_capped([sys.executable,"-X","utf8","-B",str(Path(__file__).resolve()),"--worker",*sys.argv[1:]],
                     4,180,cwd=str(ROOT))
        print(r.stdout,end="")
        print(r.stderr,end="",file=sys.stderr)
        sys.exit(r.returncode)
