"""Measure additional source examples and apply them to previously uncovered pairs."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

import layer3_banking
import layer3_embedded
import layer3_science
from layer2 import same
from layer2_reference import call
from layer3_evidence import digest, input_digest
from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import lower, Unsupported
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


HERE = Path(__file__).resolve().parent
EXAMPLES = HERE / "layer3-input-examples.json"
EVIDENCE = HERE / "layer3-input-evidence.json"


SCIENCE_EXAMPLES = HERE / "layer3-science-examples.json"
SCIENCE_EVIDENCE = HERE / "layer3-science-evidence.json"


EMBEDDED_EVIDENCE = HERE / "layer3-embedded-evidence.json"
BANKING_EVIDENCE = HERE / "layer3-banking-evidence.json"
DOCUMENT_EVIDENCE = HERE / "layer3-document-evidence.json"
CONTACT_EVIDENCE = HERE / "layer3-contact-evidence.json"
SUITES = {
    "contacts": (HERE / "layer3-contact-examples.json", None),
    "documents": (HERE / "layer3-document-examples.json", None),
    "banking": (HERE / "layer3-banking-examples.json", "a8891b3998ad213af72f4e4f6bfbc1715fea4f07defcc17e77efe1b140667960"),
    "inputs": (EXAMPLES, "9c1282c9108658156121a9246558476bfa1a17d00d2c9050b1ed5045a2e10687"),
    "science": (SCIENCE_EXAMPLES, "53dd4d448fa7425e0a60149d89d623eb997fb0d2f632892fda19bfce29710e53"),
    "embedded": (HERE / "layer3-embedded-examples.json", "c807f70954b6aa32e297c8f744d6bbf3ae5742b096ba964a7ee715a5464f390c"),
}


def examples(suite="inputs"):
    return json.loads(SUITES[suite][0].read_text(encoding="utf8"))


def sources(case):
    return [case["source"].replace("~", operand) for operand in case["operands"]]


def native(lang, source, data, kind=None):
    if lang == "c" and kind == "rung":
        from layer3_contact import native as motor
        return motor(source, data)
    if lang == "xslt":
        from layer3_literal_table import native as table
        return table(source, data)
    if lang in ("cobol", "abap"):
        kind = "posting-round" if lang == "cobol" else "currency-total"
        return layer3_banking.run(lang, kind, source, data)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        if lang in ("c", "cpp", "rust"):
            return layer3_embedded.native(lang, source, data, work)
        if lang in ("r", "julia"):
            return layer3_science.native(lang, source, data, work)
        if lang == "javascript":
            harness = ("\nimport {readFileSync} from 'node:fs';\n"
                       "console.log(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).map(queryValues)));")
            (work / "run.mjs").write_bytes((source + harness).encode())
            command, stdin = ["node", "--disable-wasm-trap-handler", "run.mjs"], json.dumps(data)
            return json.loads(call(command, work, stdin)[0])
        if lang == "swift":
            harness = "\nwhile let line = readLine() { print(firstRow(Int(line)!)) }\n"
            (work / "run.swift").write_bytes((source + harness).encode())
            command, lines = ["swift", "run.swift"], [str(x) for x in data]
        elif lang == "ocaml":
            harness = ("\nlet () = try while true do\n  let line = read_line () in\n"
                       "  let digits = if line = \"\" then [] else List.map int_of_string "
                       "(String.split_on_char ',' line) in\n  Printf.printf \"%d\\n\" (checksum digits)\n"
                       "done with End_of_file -> ()\n")
            (work / "run.ml").write_bytes((source + harness).encode())
            command, lines = ["ocaml", "run.ml"], [",".join(map(str, x)) for x in data]
        else:
            raise ValueError(lang)
        return [int(line) for line in call(command, work, "\n".join(lines) + "\n")[0].splitlines()]


def target_run(target, kind, source, inputs):
    if kind == "rung":
        if target == "ladder":
            from layer2_reference import reference
            return reference(target, source, kind, inputs)
        from layer3_domains import execute
        return execute(target, source, kind, inputs)
    if kind == "cell":
        if target in ("python", "javascript"):
            from layer3_domains import execute
            return execute(target, source, kind, inputs)
        if target == "html":
            from layer2_reference import reference
            return reference(target, source, kind, inputs)
    if target in ("cobol", "abap"):
        return layer3_banking.run(target, kind, source, inputs)
    if target in ("x86", "arm", "riscv"):
        return layer3_embedded.target_run(target, kind, source, inputs)
    if target == "awk":
        with TemporaryDirectory() as tmp:
            return layer3_science.awk(kind, source, inputs, Path(tmp))
    if target == "sql":
        db = sqlite3.connect(":memory:")
        try:
            out = []
            for data in inputs:
                params = ({"samples": json.dumps(data)} if kind in ("sample-quantile", "grid-curvature") else
                          {"amount": data} if kind == "posting-round" else
                          {"postings": json.dumps(data)} if kind == "currency-total" else
                          {"entries": json.dumps(data)} if kind == "query-values" else
                          {"digits": json.dumps(data)} if kind == "checksum-fold" else {"offset": data})
                rows = db.execute(source, params).fetchall()
                if any(len(row) != 1 for row in rows):
                    raise ValueError("expected one SQL column")
                if kind in ("query-values", "grid-curvature"):
                    out.append([value for value, in rows])
                else:
                    ((value,),) = rows
                    out.append(value)
            return out
        finally:
            db.close()
    from lxml import etree
    program = (etree.XPath(source) if target == "xpath" else
               etree.XSLT(etree.fromstring(source.encode()), access_control=etree.XSLTAccessControl.DENY_ALL))
    out = []
    for data in inputs:
        if kind == "visible-row":
            value = program(etree.Element("scroll", offset=str(data)))
            if type(value) is not float or not value.is_integer():
                raise ValueError("expected integral XPath number")
            out.append(int(value))
        elif kind == "query-values":
            doc = etree.Element("entries")
            for key, value in data:
                pair = etree.SubElement(doc, "pair")
                etree.SubElement(pair, "key").text = key
                etree.SubElement(pair, "value").text = value
            root = program(doc).getroot()
            if root.tag != "items" or any(item.tag != "item" for item in root):
                raise ValueError("unexpected XSLT sequence")
            out.append([item.text or "" for item in root])
        else:
            doc = etree.Element("digits")
            for digit in data:
                etree.SubElement(doc, "digit").text = str(digit)
            root = program(doc).getroot()
            if root.tag != "result" or len(root):
                raise ValueError("expected one XSLT scalar")
            out.append(int(root.text))
    return out


def measure(suite="inputs"):
    from layer3_domains import runtime
    records = []
    for case in examples(suite):
        lang, kind, data = case["language"], case["kind"], case["inputs"]
        original = sources(case)
        units = [ingest.read(lang, src) for src in original]
        if lang in ("cobol", "abap", "xslt"):
            source_version = runtime(lang)
        else:
            with TemporaryDirectory() as tmp:
                cmd = {"c": ["cc", "--version"], "cpp": ["c++", "--version"], "rust": ["rustc", "--version"],
                       "r": ["Rscript", "--version"], "julia": ["julia", "--version"],
                       "javascript": ["node", "--version"], "swift": ["swift", "--version"],
                       "ocaml": ["ocaml", "-version"]}[lang]
                out, err = call(cmd, Path(tmp))
                source_version = (out.strip() or err.strip()).splitlines()[0]
        plans = [lower(unit) for unit in units]
        bled_values = [[plan.execute(value) for value in data] for plan in plans]
        if any(plan.kind != kind for plan in plans) or not same(bled_values, case["expected"]):
            raise ValueError(f"{lang}: Bled disagrees with the boundary oracle")
        src_values = [native(lang, src, data, kind) for src in original]
        if not same(src_values, bled_values):
            raise ValueError(f"{lang}: unexpected source values {src_values!r}")
        targets = {}
        for target in case["targets"]:
            emitted = [export_unit(u, target) for u in units]
            values = [target_run(target, kind, text, data) for text in emitted]
            if not same(values, src_values):
                raise ValueError(f"{lang} -> {target}: {values!r}")
            targets[target] = dict(output=list(map(digest, emitted)), runtime=runtime(target), values=values)
        records.append(dict(language=lang, kind=kind, source_runtime=source_version,
                            source_sha256=list(map(digest, original)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(data), source_values=src_values, targets=targets))
    return records


def apply_examples(cells, records, suite="inputs"):
    """Check both source variants against every destination. Historical suites pin the
    original matrix. New suites can add evidence for previously matched pairs.
    """
    baseline = SUITES[suite][1]
    if baseline is not None and input_digest(cells) != baseline:
        raise ValueError("earlier observations differ from the published baseline")
    fixtures = examples(suite)
    if [r["language"] for r in records] != [case["language"] for case in fixtures]:
        raise ValueError("additional source receipts must cover the fixtures in inventory order")
    result = {key: dict(values) for key, values in cells.items()}
    for case, rec in zip(fixtures, records, strict=True):
        lang, kind, data = case["language"], case["kind"], case["inputs"]
        src = sources(case)
        units = [ingest.read(lang, s) for s in src]
        plans = [lower(u) for u in units]
        actual = [[plan.execute(x) for x in data] for plan in plans]
        if (rec["kind"] != kind or any(p.kind != kind for p in plans) or not rec["source_runtime"]
                or rec["source_sha256"] != list(map(digest, src)) or rec["unit_sha256"] != list(map(input_digest, units))
                or rec["inputs_sha256"] != input_digest(data) or not same(rec["source_values"], actual)
                or not same(actual, case["expected"]) or same(actual[0], actual[1])
                or set(rec["targets"]) != set(case["targets"])):
            raise ValueError(f"{lang}: additional source observation mismatch")
        for dest in result[lang]:
            output = []
            for unit in units:
                try:
                    output.append(export_unit(unit, dest))
                except Unsupported:
                    output.append(None)
            if dest not in case["targets"]:
                if output != [None, None]:
                    raise ValueError(f"{lang} -> {dest}: additional output lacks observations")
                continue
            target = rec["targets"][dest]
            if ((baseline is not None and cells[lang][dest] != "–") or None in output or output[0] == output[1]
                    or not target["runtime"] or target["output"] != list(map(digest, output))
                    or not same(target["values"], actual)):
                raise ValueError(f"{lang} -> {dest}: extra route duplicated or inconsistent")
            result[lang][dest] = "✓"
    return result


def controls(suite="inputs"):
    for case in examples(suite):
        lang = case["language"]
        # Operand/input sensitivity and a source change outside the supported structure.
        operand, data, want, before, after = {
            "xslt": ("9", [[0, 0], [1, 1], [0, 1]], [[9, "Total"], None, None], "colspan=", "rowspan="),
            "cobol": ("25", [-2, 0, 2], [-1, 0, 1], " ROUNDED", ""),
            "abap": ("GBP", [[["USD", 10]], [["GBP", -4], ["GBP", -4]], [["GBP", 10_000_000]] * 128],
                     [0, -8, 1_280_000_000], "total +", "other +"),
            "c": ("27", [0, 2**31, 31 << 27], [0, 16, 31], "& 31u", "& 15u"),
            "cpp": ("3", [2, 3, 2**32 - 1, 0], [3, 0, 0, 1], "head +", "head -"),
            "rust": ("from_be_bytes", [[171, 205], [0, 255]], [43981, 255], "(bytes)", "([bytes[1], bytes[0]])"),
            "r": ("50", [[None, 1, 8, -4], [1, 2]], [1.0, 1.5], "type = 7", "type = 1"),
            "julia": ("1", [[0, 1, 4], [3, -1, 2]], [[2.0], [7.0]], "diff(diff(x))", "diff(x)"),
            "javascript": ("q", [[["tag","other"],["q","first"],["q","last"]]], [["first","last"]],
                           ".getAll(", ".get("),
            "swift": ("3", [-1,2,3,4], [0,0,1,1], "max(0,", "min(0,"),
            "ocaml": ("3", [[1,2,3],[3,2,1]], [18,34], "acc *", "acc +"),
        }[lang]
        if case["kind"] == "rung":
            data = [[{"Start": False, "Enable": True}, {"Start": True, "Enable": False}]]
            operand, want = "Enable", [[{"Motor": True}, {"Motor": False}]]
            before, after = "return Enable", "return !Enable"
        src = case["source"].replace("~", operand)
        unit = ingest.read(lang, src)
        if not same(native(lang, src, data, case["kind"]), want) or not same([lower(unit).execute(x) for x in data], want):
            raise ValueError(f"{lang}: additional native probe disagrees")
        for dest in case["targets"]:
            if not same(target_run(dest, case["kind"], export_unit(unit, dest), data), want):
                raise ValueError(f"{lang} -> {dest}: additional target probe disagrees")
        if suite == "science":
            extrema = [(-1)**i * 1_000_000 for i in range(128)]
            edges = ([("0", [[None], extrema], [None, -1_000_000.0]),
                      ("100", [[None], extrema], [None, 1_000_000.0])] if lang == "r" else
                     [("8", [list(range(128)), [1, 0, -2]], [[0.0] * 126, [-0.015625]])])
            for setting, samples, expected in edges:
                edge_src = case["source"].replace("~", setting)
                edge_unit = ingest.read(lang, edge_src)
                plan = lower(edge_unit)
                if not same(native(lang, edge_src, samples), expected) or not same([plan.execute(s) for s in samples], expected):
                    raise ValueError(f"{lang}: incorrect endpoint or maximum-length result")
                for dest in case["targets"]:
                    if not same(target_run(dest, case["kind"], export_unit(edge_unit, dest), samples), expected):
                        raise ValueError(f"{lang} -> {dest}: incorrect endpoint or maximum-length result")
            invalid = [[0] * 129, [1_000_001], [0.1], [float("inf")], [float("nan")]]
            if lang == "julia":
                invalid.append([0, None, 1])
            for bad in invalid:
                try:
                    lower(unit).execute(bad)
                except ValueError:
                    continue
                raise ValueError(f"{lang}: accepted an input outside the science profile")
        faults = [src.replace(before, after)]
        if suite == "banking":
            if lang == "cobol":
                faults.extend([src.replace("/ 100", "/ 10"), case["source"].replace("~", "101")])
            sql = export_unit(unit, "sql")
            changed_sql = (sql.replace("+ 50", "+ 49") if lang == "cobol"
                           else sql.replace("sum(", "sum(DISTINCT "))
            if same(target_run("sql", case["kind"], changed_sql, data), want):
                raise ValueError(f"{lang}: faulty SQL still matches the expected boundary results")
            invalid = ([True, 1.5, 10_000_001, -10_000_001] if lang == "cobol" else
                       [[["USD", 1]] * 129, [["usd", 1]], [["GBP", True]], [["USD", -10_000_001]]])
            for value in invalid:
                try:
                    lower(unit).execute(value)
                except ValueError:
                    continue
                raise ValueError(f"{lang}: accepted an invalid monetary input")
        if suite == "embedded":
            invalid = ([[], [0], [0, 0, 0], [0, 256], [-1, 0], [True, 0]]
                       if lang == "rust" else [-1, 2**32, 1.5, True])
            for value in invalid:
                try:
                    lower(unit).execute(value)
                except ValueError:
                    continue
                raise ValueError(f"{lang}: accepted an invalid register or byte input")
            rejected = {"c": ("28", "012"), "cpp": ("10", "017"), "rust": ("from_ne_bytes",)}
            faults.extend(case["source"].replace("~", token) for token in rejected[lang])
        if lang == "javascript":
            faults.append(src.replace("return new", "return\nnew"))
        for changed in faults:
            try:
                lower(ingest.read(lang, changed))
            except Unsupported:
                continue
            raise ValueError(f"{lang}: unsupported change was silently lowered")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    for name in ("science", "embedded", "banking", "documents", "contacts"):
        group.add_argument("--" + name, dest="suite", action="store_const", const=name,
                           help=f"measure the {name} fixtures")
    p.set_defaults(suite="inputs")
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    records = measure(args.suite)
    controls(args.suite)
    args.out.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(f"{len(records)} source examples, {sum(len(r['targets']) for r in records)} directions and sensitivity controls matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        r = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                       4, 240, cwd=str(Path.cwd()))
        print(r.stdout, end="")
        print(r.stderr, end="", file=sys.stderr)
        sys.exit(r.returncode)
