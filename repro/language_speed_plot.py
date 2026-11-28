"""Render the threshold figure. Matplotlib is only needed to rebuild this optional image."""
import json
from pathlib import Path
from statistics import median


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    root = Path(__file__).resolve().parents[1]
    record = json.loads((root / "repro/language-speed-results.json").read_text(encoding="utf-8"))
    names = {v["id"]: v["language"] for v in json.loads((root / "repro/layer1_cases.json").read_text(encoding="utf-8"))}
    rows = sorted((v for v in record["cases"] if v.get("workload") == "threshold4096"),
                  key=lambda v: median(v["native_ns"]))
    fig, ax = plt.subplots(figsize=(8.4, 9.7))
    fig.subplots_adjust(left=.21, right=.97, top=.91, bottom=.09)
    native_color, bled_color = "#12566e", "#b23d16"
    for i, row in enumerate(rows):
        native = [x / 1e6 for x in row["native_ns"]]
        bled = [x / 1e6 for x in row["bled_ns"]]
        ax.plot([median(native), median(bled)], [i, i], color="#cbd3d6", lw=.8, zorder=1)
        for values, marker, color, offset in [(native, "o", native_color, -.10), (bled, "D", bled_color, .10)]:
            ax.hlines(i + offset, min(values), max(values), color=color, linewidth=1.3)
            ax.scatter(median(values), i + offset, s=18, marker=marker, color=color, zorder=3)
    ax.set_xscale("log")
    ax.set_yticks(range(len(rows)), [names[r["id"]] for r in rows], fontsize=9)
    ax.set_ylim(len(rows) - .4, -.6)
    low, high = ax.get_xlim()
    ticks = [10.0 ** p for p in range(-5, 5) if low <= 10.0 ** p <= high]
    ax.set_xticks(ticks, [f"{x:g}" for x in ticks])
    ax.set_xlabel("Milliseconds for 4,096 decisions (log scale)")
    ax.grid(axis="x", color="#d5dce0", linewidth=.75)
    ax.tick_params(axis="y", length=0)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    fig.text(.035, .985, "One threshold task across " + str(len(rows)) + " source languages",
             va="top", fontsize=17, weight="bold")
    items = [Line2D([], [], marker=m, color=c, linestyle="", label=t)
             for m, c, t in [("o",native_color,"Original implementation"),("D",bled_color,"Converted Bled plan")]]
    fig.legend(handles=items, loc="upper left", bbox_to_anchor=(.024,.958), frameon=False, ncol=2)
    fig.text(.035, .015, "Points show medians. Bars span five measured samples. Each row compares one host.",
             fontsize=9, color="#344652")
    fig.savefig(root / "docs/language-speed-threshold.png", dpi=150, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
