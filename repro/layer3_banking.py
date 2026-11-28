"""Native program shells for the bounded banking examples."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from layer2_extended import run_abap
from layer2_reference import call


def cobol_program(kind, body, inputs):
    steps = []
    if kind == "posting-round":
        declarations = "01 amount-cents PIC S9(8).\n01 posted-cents PIC S9(10)."
        output = "posted-cents"
        setups = [[f"MOVE {value} TO amount-cents"] for value in inputs]
    else:
        declarations = """01 batch-data.
  05 ledger-entry OCCURS 128 TIMES.
    10 entry-currency PIC X(3).
    10 entry-cents PIC S9(8).
01 entry-count PIC 999.
01 idx PIC 999.
01 total-cents PIC S9(10)."""
        output, setups = "total-cents", []
        for rows in inputs:
            setup = [f"MOVE {len(rows)} TO entry-count"]
            for i, (currency, cents) in enumerate(rows, 1):
                setup.extend([f'MOVE "{currency}" TO entry-currency({i})', f"MOVE {cents} TO entry-cents({i})"])
            setups.append(setup)
    for setup in setups:
        steps.extend([*setup, "PERFORM observe-case", f"MOVE {output} TO observed-text", "DISPLAY observed-text"])
    return ("IDENTIFICATION DIVISION.\nPROGRAM-ID. banking.\nDATA DIVISION.\nWORKING-STORAGE SECTION.\n"
            + declarations + "\n01 observed-text PIC +9(10).\nPROCEDURE DIVISION.\n"
            + "\n".join(steps) + "\nSTOP RUN.\nobserve-case.\n" + body + "\n")


def abap_program(kind, body, inputs):
    if kind == "posting-round":
        declarations = "DATA amount_cents TYPE i.\nDATA posted_cents TYPE i."
        output = "posted_cents"
        setups = [[f"amount_cents = {value}."] for value in inputs]
    else:
        declarations = """TYPES: BEGIN OF ty_posting,
  currency TYPE c LENGTH 3,
  cents TYPE i,
END OF ty_posting.
DATA postings TYPE STANDARD TABLE OF ty_posting WITH DEFAULT KEY.
DATA posting TYPE ty_posting.
DATA total TYPE i."""
        output, setups = "total", []
        for rows in inputs:
            setup = ["CLEAR postings."]
            for currency, cents in rows:
                setup.extend([f"posting-currency = '{currency}'.", f"posting-cents = {cents}.", "APPEND posting TO postings."])
            setups.append(setup)
    calls = [line for setup in setups for line in (*setup, "PERFORM observe.", f"WRITE / |{{ {output} }}|.")]
    return ("REPORT zfee.\n" + declarations + "\nFORM observe.\n" + body
            + "\nENDFORM.\nSTART-OF-SELECTION.\n" + "\n".join(calls) + "\n")


def run(language, kind, source, inputs):
    with TemporaryDirectory(dir=os.environ["BLED_ABAP_TOOLS"] if language == "abap" else None) as tmp:
        work = Path(tmp)
        if language == "abap":
            lines = run_abap(abap_program(kind, source, inputs), work, call)
        else:
            (work / "banking.cob").write_bytes(cobol_program(kind, source, inputs).encode())
            exe = work / ("banking.exe" if os.name == "nt" else "banking")
            call(["cobc", "-free", "-x", "-o", exe, "banking.cob"], work)
            lines = call([exe], work)[0].splitlines()
        return [int(line) for line in lines]
