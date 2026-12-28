"""Tutorial only. Add GET /items/recent to the unmodified starter and extend its fixtures."""
import argparse
import json
import tempfile
from pathlib import Path


def load(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular file: {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=1) + "\n"


def add_operation(directory):
    old, new = "op_0000000001", "op_0000000002"
    c = load(directory / (old + ".contract.json"))
    f = load(directory / (old + ".flow.json"))
    data = directory / "dev.db.json"
    db = load(data)
    if (c["id"] != old or c["trigger"]["path"] != "/items" or f["contract"] != old
            or c["exprs"][0]["key"] != "list_items" or f["main"]["steps"][1]["v"][1] != "list_items"):
        raise ValueError("use the starter from bled new for this tutorial")

    # The new contract keeps the tenant boundary and declares the smaller result.
    path = "/items/recent"
    c["id"], c["title"] = new, "GET " + path
    c["trigger"]["path"] = path
    c["origin"]["ledger_id"] = "op:GET " + path
    query = c["exprs"][0]
    query["key"], query["max_rows"] = "recent_items", 5
    query["sql"] = ["select n.id::text as id, n.title from app.items n "
                    "where n.tenant_id = bled.tenant() order by n.id desc limit 5"]
    for branch in c["branches"]:
        branch["must"] = ["recent_items" if x == "list_items" else x for x in branch["must"]]

    # The flow names the new contract and expression. Each operation can use slot 1.
    f["contract"] = new
    f["main"]["steps"][1]["v"][1] = "recent_items"
    outputs = {new + ".contract.json": c, new + ".flow.json": f,
               "recent.request.json": {"method": "GET", "path": path}}
    if "recent_items" in db or any((directory / p).exists() or (directory / p).is_symlink() for p in outputs):
        raise ValueError("the second operation or its fixture already exists")
    db["recent_items"] = {"status": 0, "cols": ["", json.dumps([{"id": "2", "title": "second"}])]}

    for filename, value in outputs.items():
        with (directory / filename).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(encode(value))
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=directory, delete_on_close=False) as stream:
        stream.write(encode(db))
        stream.close()
        Path(stream.name).replace(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    try:
        add_operation(args.project)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        parser.error(str(exc))
    print("Added GET /items/recent. Review the contract and flow before updating the figures.")
