"""Run generated SQLite record queries with externally bound JSON data."""

from contextlib import closing
import json
import sqlite3

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError


KINDS = ("graph-nodes", "bindings", "filter-rows")
MAX_AMOUNT = 2**53 - 1


def runtime(dest):
    if dest != "sql":
        raise ValueError(f"unknown record query target: {dest}")
    return "SQLite " + sqlite3.sqlite_version


def _amount(value):
    return type(value) is int and -MAX_AMOUNT <= value <= MAX_AMOUNT


def _record(value):
    return (type(value) is dict and type(value.get("id")) is str and "amount" in value
            and (value["amount"] is None or _amount(value["amount"])))


def _triple(value):
    return (type(value) in (list, tuple) and len(value) == 3
            and type(value[0]) is str and type(value[1]) is str and _amount(value[2]))


def _decode(rows, kind, max_count):
    if len(rows) > max_count or any(len(row) != 1 or type(row[0]) is not str for row in rows):
        raise ReferenceError("expected one SQLite text column and at most one result per input record")
    if kind != "filter-rows":
        return [row[0] for row in rows]
    try:
        output = [json.loads(row[0]) for row in rows]
    except ValueError as exc:
        raise ReferenceError("expected serialized dataset rows") from exc
    if any(not _record(row) for row in output):
        raise ReferenceError("expected a dataset row with id and amount")
    return output


def execute(dest, source, kind, inputs):
    """Run one JSON-bound native statement per dataset, preserving query order."""
    if dest != "sql" or kind not in KINDS:
        raise ValueError(f"{dest}: unsupported SQLite record query {kind}")
    guard_input(source, 4096, "record query")
    if len(inputs) > 128:
        raise ValueError("expected at most 128 datasets")
    validate = _triple if kind == "bindings" else _record
    with closing(sqlite3.connect(":memory:")) as connection:
        results = []
        for data in inputs:
            if type(data) is not list or len(data) > 256 or any(not validate(row) for row in data):
                raise ValueError(f"expected at most 256 valid {kind} records per dataset")
            encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            guard_input(encoded, 131072, "record query dataset")
            cursor = connection.execute(source, {"records": encoded})
            results.append(_decode(cursor.fetchmany(len(data) + 1), kind, len(data)))
        return results


def controls():
    """Check the threshold, set versus bag, sort order, and row identity."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.record_sql import emit
    from layer1 import cases
    from layer3_query_scripts import _observations

    fixtures = {row["id"]: row["source"] for row in cases()}
    faults = {
        "cypher": ("SELECT id FROM", "SELECT DISTINCT id FROM"),
        "sparql": ("SELECT DISTINCT", "SELECT"),
        "sas": ("ORDER BY ordinal", "ORDER BY ordinal DESC"),
    }
    for language in ("cypher", "sparql", "sas"):
        data, expected = _observations(language)
        for change, wanted in zip((">= 7", ">= 8", ">= 9"), expected, strict=True):
            plan = lower(read(language, fixtures[language].replace(">= ~", change)))
            if [plan.execute(item) for item in data] != wanted:
                raise ValueError(f"{language}: Bled disagreed with the SQLite query control")
            source = emit(plan, "sql")
            if execute("sql", source, plan.kind, data) != wanted:
                raise ValueError(f"{language}: incorrect SQLite query result for {change}")
            if change != ">= 7":
                continue
            before, after = faults[language]
            for altered in (source.replace(before, after), source.replace(">= 7", "> 7")):
                if altered == source or execute("sql", altered, plan.kind, data) == wanted:
                    raise ValueError(f"{language}: planted query fault escaped detection")

    detail = {"id": "Z", "amount": MAX_AMOUNT, "details": {"label": "\ufffd\U0001f3c1", "paid": False}}
    data = [[detail, {"id": "M", "amount": -MAX_AMOUNT}, detail]]
    plan = lower(read("sas", fixtures["sas"].replace("~", "7")))
    source = emit(plan, "sql")
    if execute("sql", source, "filter-rows", data) != [[detail, detail]]:
        raise ValueError("SQLite lost row fields or repeated dataset rows")
    try:
        execute("sql", "SELECT 'Z', 1;", "graph-nodes", [[detail]])
    except ReferenceError:
        return
    raise ValueError("SQLite observer accepted more than one output column")
