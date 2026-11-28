"""Render only the measurements taken on the same workstation. Matplotlib is optional."""
import json
from pathlib import Path
from statistics import median


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    root = Path(__file__).resolve().parents[1]
    record = json.loads((root/"repro/blex-native-results.json").read_text(encoding="utf-8"))["runs"]["workstation"]
    names = {r["id"]:r["language"] for r in json.loads((root/"repro/layer1_cases.json").read_text(encoding="utf-8"))}
    controls = record["original_controls"]
    rows = [r for r in record["cases"] if "native_ns" in controls.get(r["id"],{})]
    rows.sort(key=lambda r:median(controls[r["id"]]["native_ns"]))
    figure, ax = plt.subplots(figsize=(9,4.8))
    figure.subplots_adjust(left=.16,right=.98,top=.78,bottom=.2)
    colors, markers = ["#12566e","#726992","#bb461c"],["o","s","D"]
    for i,row in enumerate(rows):
        batches = [controls[row["id"]]["native_ns"],row["plan_here_ns"],row["native_ns"]]
        for d,(batch,c,m) in enumerate(zip(batches,colors,markers)):
            values = [x/1000 for x in batch]
            y=i+.16*(d-1)
            ax.hlines(y,min(values),max(values),color=c,lw=1.5)
            ax.scatter(median(values),y,color=c,marker=m,s=26,zorder=3)
    ax.set_xscale("log")
    ax.set_xticks([1,10,100,1000],["1","10","100","1,000"])
    ax.set_yticks(range(len(rows)),[names[r["id"]] for r in rows])
    ax.set_ylim(len(rows)-.4,-.6)
    ax.grid(axis="x",color="#d7dce0")
    ax.tick_params(axis="y",length=0)
    for side in ("left","top","right"):
        ax.spines[side].set_visible(False)
    ax.set_xlabel("Microseconds for 4,096 decisions (log scale)")
    figure.text(.025,.98,"Original, Bled plan and standalone native EXE",va="top",weight="bold",fontsize=16)
    handles=[Line2D([],[],linestyle="",marker=m,color=c,label=name)
             for c,m,name in zip(colors,markers,["Original implementation","Bled plan (CPython)","BLEX native EXE"])]
    figure.legend(handles=handles,loc="upper left",bbox_to_anchor=(.015,.925),frameon=False,ncol=3)
    figure.text(.025,.025,"Windows x64, "+record["cpu"]+"  ·  Points show medians and lines span five samples.",fontsize=8.7)
    figure.savefig(root/"docs/blex-native-speed.png",dpi=150,facecolor="white")
    plt.close(figure)


if __name__=="__main__":
    main()
