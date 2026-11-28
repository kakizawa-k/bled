"""Single-request executable for a pre-lowered Bled observation plan."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bled.ingest.observe import Plan

kind, args, values = json.loads(sys.stdin.read())
plan = Plan(kind, args)
print(json.dumps([plan.execute(x) for x in values]))
