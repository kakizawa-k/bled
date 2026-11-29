"""Run generated predicates using the repository's disposable database services."""

from functools import lru_cache
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from layer2_extended import _neo4j, _oracle
from layer2_reference import MissingReference, ReferenceError, call, version

from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure


TARGETS = ("plsql", "cypher", "plpgsql")
MAX_AMOUNT = 2**31 - 1


def _require_service(target):
    if target == "plpgsql":
        if os.environ.get("BLED_LAYER2_PG") != "1" or os.environ.get("PGHOST") != "127.0.0.1":
            raise MissingReference("disposable loopback PostgreSQL service")
        if os.environ.get("PGHOSTADDR") not in (None, "", "127.0.0.1"):
            raise MissingReference("disposable loopback PostgreSQL address")
        if os.environ.get("PGSERVICE"):
            raise MissingReference("disposable PostgreSQL service uses direct loopback settings")
    elif target in ("plsql", "cypher"):
        if os.environ.get("BLED_LAYER2_DBS") != "1":
            raise MissingReference("disposable Oracle and Neo4j services")
        if target == "plsql" and not os.environ.get("BLED_ORACLE_CONTAINER"):
            raise MissingReference("disposable Oracle container")
    else:
        raise ValueError(f"unknown predicate target: {target}")


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    """Report the native server version from the configured test service."""
    _require_service(target)
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _boolean_lines(target, output, count, false, true):
    rows = output.splitlines()
    if len(rows) != count or any(row not in (false, true) for row in rows):
        raise ReferenceError(f"{target}: expected {count} boolean records, got {rows!r}")
    return [row == true for row in rows]


def _run_oracle(source, inputs):
    statements = ["variable amount number", "variable matched number"]
    for amount in inputs:
        statements.extend((
            f"BEGIN :amount := {amount}; :matched := NULL; END;\n/",
            source,
            "BEGIN DBMS_OUTPUT.PUT_LINE(NVL(TO_CHAR(:matched), 'NULL')); END;\n/",
        ))
    script = "\n".join(statements)
    guard_input(script, 1 << 20, "SQLPlus predicate script")
    with TemporaryDirectory() as temp:
        out = _oracle(script, Path(temp), call)
    return _boolean_lines("PL/SQL", out.strip("\r\n"), len(inputs), "0", "1")


def _run_cypher(source, inputs):
    try:
        from neo4j import READ_ACCESS
    except ImportError as exc:
        raise MissingReference("neo4j Python driver") from exc

    values = []
    with _neo4j() as driver, driver.session(default_access_mode=READ_ACCESS) as session:
        with session.begin_transaction(timeout=10) as tx:
            for amount in inputs:
                result = tx.run(source, amount=amount)
                rows = result.fetch(2)
                if result.keys() != ["matched"] or len(rows) != 1 or type(rows[0]["matched"]) is not bool:
                    raise ReferenceError("Cypher: expected one row with a boolean matched column")
                values.append(rows[0]["matched"])
            tx.rollback()
    return values


def _run_postgres(source, inputs):
    if not inputs:
        return []
    rows = ", ".join(f"({key}, {amount}::integer)" for key, amount in enumerate(inputs))
    script = (
        "SET statement_timeout = '5s';\n" + source
        + f"\nSELECT pg_typeof(matched), matched FROM (VALUES {rows}) AS inputs(ord, amount)"
        + " CROSS JOIN LATERAL pg_temp.bled_predicate(amount) AS result(matched) ORDER BY ord;\n"
    )
    guard_input(script, 16_384, "psql predicate script")
    with TemporaryDirectory() as temp:
        out, _ = call(["psql", "-XqAt", "-v", "ON_ERROR_STOP=1"], Path(temp), script)
    return _boolean_lines("PL/pgSQL", out, len(inputs), "boolean|f", "boolean|t")


def run(target, source, inputs):
    """Evaluate a boolean for each integer using one local test service."""
    _require_service(target)
    guard_input(source, 4096, "predicate source")
    if len(inputs) > 128 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 128 nonnegative int32 amounts")
    if target == "plsql":
        return _run_oracle(source, inputs)
    if target == "cypher":
        return _run_cypher(source, inputs)
    return _run_postgres(source, inputs)


def controls(targets=TARGETS):
    """Check two comparison faults and rejection of non-boolean output."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.predicate_database import emit

    plan = lower(read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    amounts = [0, 8, 9, 10, MAX_AMOUNT]
    expected = [False, False, False, True, True]
    if [plan.execute(amount) for amount in amounts] != expected:
        raise ValueError("Bled lost the strict comparison or the third threshold")

    non_booleans = {
        "plsql": "BEGIN :matched := 2; END;\n/",
        "cypher": "RETURN 1 AS matched",
        "plpgsql": (
            "CREATE FUNCTION pg_temp.bled_predicate(amount integer) RETURNS text\n"
            "LANGUAGE plpgsql AS $bled$ BEGIN RETURN 't'; END; $bled$;"
        ),
    }
    wrong_row_counts = {
        "plsql": "BEGIN :matched := 1; DBMS_OUTPUT.PUT_LINE('1'); END;\n/",
        "cypher": "UNWIND [true, true] AS matched RETURN matched",
        "plpgsql": (
            "CREATE FUNCTION pg_temp.bled_predicate(amount integer) RETURNS SETOF boolean\n"
            "LANGUAGE plpgsql AS $bled$ BEGIN RETURN NEXT true; RETURN NEXT true; END; $bled$;"
        ),
    }
    for target in targets:
        source = emit(plan, target)
        if run(target, source, amounts) != expected:
            raise ValueError(f"{target}: strict comparison or third threshold was lost")
        changed_operator = source.replace(" > ", " >= ")
        if run(target, changed_operator, amounts) != [False, False, True, True, True]:
            raise ValueError(f"{target}: strict-to-inclusive fault escaped detection")
        changed_operand = source.replace(" > 9", " > 8")
        if run(target, changed_operand, amounts) != [False, False, True, True, True]:
            raise ValueError(f"{target}: changed threshold fault escaped detection")
        for invalid in (non_booleans[target], wrong_row_counts[target]):
            try:
                run(target, invalid, amounts)
            except ReferenceError:
                continue
            raise ValueError(f"{target}: invalid result escaped detection")


def measure(targets):
    """Collect standalone receipts with the shared Python predicate fixture."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.predicate_database import emit
    from layer1 import cases
    from layer2 import same
    from layer2_inputs import vectors
    from layer3_evidence import digest, input_digest, variants

    row = next(row for row in cases() if row["id"] == "python")
    plans = [lower(read("python", source)) for source in variants(row)]
    inputs, expected = vectors("predicate")
    bled_values = [[plan.execute(amount) for amount in inputs] for plan in plans]
    if not same(bled_values, expected) or same(*bled_values):
        raise ValueError("the Python fixture differs from the predicate oracle")
    receipts = []
    for target in targets:
        source = [emit(plan, target) for plan in plans]
        actual = [run(target, program, inputs) for program in source]
        if not same(actual, expected):
            raise ValueError(f"{target}: expected {expected!r}, observed {actual!r}")
        family = "predicate-postgres" if target == "plpgsql" else "predicate-database"
        receipts.append(dict(family=family, kind="predicate", target=target,
                             inputs_sha256=input_digest(inputs), outputs=list(map(digest, source)),
                             runtime=runtime(target), values=actual))
    controls(targets)
    return receipts


def main():
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", required=True, choices=TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} database target program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 240, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
