# -*- coding: utf-8 -*-
"""python -m bled.devdb --port N [--db FILE] [--exprno FILE]: 偽の DB を前面で動かす (止める = 殺す。bled dev down が pid の file で止める)。"""
import argparse
import json
import time
from pathlib import Path

from bled import project, runref
from bled.devdb import DevDB


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--db")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--exprno")
    mode.add_argument("--operations")
    a = ap.parse_args()
    exprno = json.loads(Path(a.exprno).read_text(encoding="utf-8")) if a.exprno else {}
    db = project.load_db(a.db) if a.db else {}
    if a.operations:
        tables = project.load(a.operations)
        fixtures = project.operation_db(db, tables)
        d = DevDB(a.port, operations={int(mid): runref.db_env(fixtures[mid], numbers)
                                     for mid, numbers in tables.items()})
    else:
        d = DevDB(a.port, runref.db_env(db, exprno))
    print("devdb listening on 127.0.0.1:%d" % a.port, flush=True)
    while True:
        time.sleep(3600)


main()
