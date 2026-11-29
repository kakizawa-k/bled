"""Prepare standalone probes for vendor systems that are not on hosted CI."""
from pathlib import Path

from layer1 import cases
from layer2_inputs import vectors


def program(key, source, data):
    if key == "apex":
        values = ",".join(str(x) for x in data)
        return (source + "\nList<Boolean> observed = new List<Boolean>();\n"
                f"for (Integer x : new List<Integer>{{{values}}}) observed.add(Fee.free(x));\n"
                "System.debug(LoggingLevel.ERROR, 'BLED=' + JSON.serialize(observed));\n")
    if key == "rpg":
        # Assign from a wide field, then compare the stored value with the input.
        return ("**free\nctl-opt dftactgrp(*no);\n" + source + "\ndcl-s probe packed(18:6);\n"
                + "\n".join(f"probe = {v};\nexsr observe;" for v in data)
                + "\n*inlr = *on;\nreturn;\nbegsr observe;\n  monitor;\n"
                  "    amount = probe;\n    if amount = probe;\n      dsply 'BLED=1';\n"
                  "    else;\n      dsply 'BLED=0';\n    endif;\n"
                  "  on-error 103;\n    dsply 'BLED=0';\n  endmon;\nendsr;\n")
    if key == "pli":
        return ("bledfee: proc options(main);\n" + source + "\n"
                + "\n".join(f"  call observe(decimal({v},18,6));" for v in data)
                + "\n  return;\nobserve: proc(probe);\n  dcl probe fixed decimal(18,6);\n"
                  "  on size goto nofit;\n  (size): amount = probe;\n"
                  "  if amount = probe then put skip list('BLED=1');\n"
                  "  else goto nofit;\n  return;\nnofit: put skip list('BLED=0');\n"
                  "end observe;\nend bledfee;\n")
    raise ValueError(key)


def prepare(key, directory):
    row = next(r for r in cases() if r["id"] == key)
    kind = "predicate" if key == "apex" else "decimal-fit"
    data, _ = vectors(kind)
    extension = {"rpg": "rpgle", "pli": "pli", "apex": "apex"}[key]
    directory.mkdir(parents=True, exist_ok=True)
    for label, operand in (("original", row["old"]), ("changed", row["changed"])):
        source = row["source"].replace("~", operand)
        (directory / f"{label}.{extension}").write_text(program(key, source, data), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("rpg", "pli", "apex"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    prepare(args.case, args.out)
