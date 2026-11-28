"""One input observation in WORK.ORDERS and one numeric NET in WORK.NET_ORDERS.

For each invocation WORK.ORDERS has one numeric, nonmissing integer AMOUNT
and no other columns. The DATA step writes one observation containing only
NET. The shared scalar ABI admits |AMOUNT| <= 2**30. Both operands and the
result are exact integers for the default 8-byte SAS numeric variables.
These controls exercise the importer and Bled. No SAS runtime is invoked.
"""

from bled.ingest import read, sas_net_input
from bled.ingest.observe import Plan, lower
from layer2_inputs import vectors


def examples():
    inputs, expected = vectors("subtract")
    return [dict(language="sas", kind="subtract", sources=[sas_net_input.source(n) for n in (7, 8)],
                 inputs=inputs, expected=expected)]


def controls():
    limit = 2**30
    inputs = [-limit, -1, 0, 8, 9, 10, limit]
    for n, expected in ((0, inputs), (9, [-limit - 9, -10, -9, -1, 0, 1, limit - 9]),
                        (limit, [-2**31, -limit - 1, -limit, 8 - limit, 9 - limit, 10 - limit, 0])):
        plan = lower(read("sas", sas_net_input.source(n).upper()))
        if plan != Plan("subtract", {"n": n}) or [plan.execute(x) for x in inputs] != expected:
            raise ValueError("SAS deduction, signed boundary or zero crossing changed")

    for bad in (None, True, 0.5, limit + 1, -limit - 1):
        try:
            plan.execute(bad)
        except ValueError:
            continue
        raise ValueError("SAS scalar observation accepted an out-of-profile input")

    baseline = sas_net_input.source(9)
    for old, new in (("keep=net", "keep=amount"), ("set work.orders", "set work.other"),
                     ("net = amount", "tax = amount"), ("amount - 9", "9 - amount"),
                     ("amount - 9", "amount + 9"), ("amount - 9", f"amount - {limit + 1}"),
                     ("run;", "output; output; run;")):
        try:
            lower(read("sas", baseline.replace(old, new)))
        except ValueError:
            continue
        raise ValueError(f"SAS net amount accepted unsupported edit {new!r}")
