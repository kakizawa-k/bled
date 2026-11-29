"""ILE RPG and Enterprise PL/I fee deductions awaiting a native source run."""

from bled.ingest import read, vendor_net_inputs
from bled.ingest.observe import lower
from layer2 import same
from layer2_inputs import vectors


def examples():
    inputs, expected = vectors("subtract")
    return [dict(language=language, kind="subtract", inputs=inputs, expected=expected,
                 sources=[vendor_net_inputs.source(language, fee) for fee in (7, 8)])
            for language in vendor_net_inputs.TARGETS]


def controls():
    # The shared subtract input range leaves room for every fee in a signed
    # four-byte result, even when the starting amount is negative.
    inputs = [-2**30, -1, 0, 8, 9, 10, 2**30]
    expected = [-1073741833, -10, -9, -1, 0, 1, 1073741815]
    for language in vendor_net_inputs.TARGETS:
        source = vendor_net_inputs.source(language, 9)
        plan = lower(read(language, source))
        if plan.kind != "subtract" or not same([plan.execute(x) for x in inputs], expected):
            raise ValueError(f"{language}: fee of 9 disagrees at a signed boundary")
        width, narrow = ("int(10)", "int(5)") if language == "rpg" else ("binary(31)", "binary(15)")
        failures = [source.replace("- 9", "+ 9"), source.replace("amount -", "other -"),
                    source.replace(width, narrow, 1),
                    source.replace("- 9", "- 10")]
        for changed in failures:
            try:
                lower(read(language, changed))
            except ValueError:
                continue
            raise ValueError(f"{language}: accepted a changed operation, binding, width or fee")
