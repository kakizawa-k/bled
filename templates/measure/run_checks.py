"""{{NAME}}: run the lines in LINES.md.

    python run_checks.py [--seed N|fresh] [--quick] [--only L1,L2] [--json out.json]

Use the Python environment that has Bled installed, or put the checkout on PYTHONPATH.
Output: one PASS / FAIL / FINDING / INFO line per check, then a summary. Exit code 1 when anything FAILs.

Who runs it with which seed:
  the builder   -> any seed (the default is fine); what comes out is a DECLARATION
  the coordinator -> --seed fresh (a seed the builder never saw); what comes out is the VERIFICATION
--quick must finish in 15 minutes at most; lines marked slow=True are skipped and said so (a skip is never a pass).
"""
import os

from bled.measure import freeze
from bled.measure.lines import Lines, NotImplementedLine

HERE = os.path.dirname(os.path.abspath(__file__))
L = Lines("{{NAME}}")

# --- precondition: the thing under test must really be running (a pass printed while it was down is worthless) ----------
# Replace `True` by a real probe (a port answers, a process of yours is alive, a file the system writes is fresh).
# L.require("P0.system_running", my_probe(), "the system under test answers")
L.info("P0.system_running", "TODO: no probe written yet (see the comment above); until then this script cannot tell whether the system is up")

# --- the lines. Copy each line's text from LINES.md into its docstring, verbatim. ----------------------------------------
# place = the part to blame when it fails (so the next round gets "which part is wrong", not just "failed").


@L.line("L1", place="TODO-part")
def l1(ctx):
    """TODO: copy line L1 from LINES.md"""
    # sample with ctx.rng (seeded by --seed) so that a re-run with another seed measures other cases
    raise NotImplementedLine("write the check for L1")


@L.line("L2", place="checks")
def l2(ctx):
    """TODO: planted faults are caught (see bled.measure.mutants); declared-equivalent ones need a reason"""
    # from bled.measure import mutants
    # rep = mutants.run(SUBJECT_FILE, RULES, detect, workdir, equivalents={...}, probe=...)
    # return not rep.survivors, f"caught={rep.count('caught')} survived={rep.count('survived')}"
    raise NotImplementedLine("write the planted-fault run for L2")


@L.line("L3", place="holdout", slow=True)
def l3(ctx):
    """TODO: the sealed group, once, after the freeze (a long line: skipped by --quick)"""
    raise NotImplementedLine("write L3")


@L.line("F1", place="tools")
def f1(ctx):
    """the tools are unchanged since the freeze"""
    if not os.path.exists(os.path.join(HERE, freeze.FROZEN_NAME)):
        raise NotImplementedLine("not frozen yet: run  python -m bled.measure freeze <this folder>  before the run that counts")
    r = freeze.check(HERE)
    return r["ok"], f"changed={r['changed']} missing={r['missing']} added={r['added']}"


raise SystemExit(L.finish())
