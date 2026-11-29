"""Recognize a bounded JavaScript zero-state circuit measurement."""

import re


TARGETS = ("javascript",)
MARKER = 5
SOURCE = """const QuantumCircuit = require("quantum-circuit");

function measureRegister(index) {
    const count = ~;
    const circuit = new QuantumCircuit(count);
    circuit.addMeasure(0, "primary", 0);
    const inRange = index < count;
    if (inRange) {
        circuit.addMeasure(index, "probe", 0);
    }
    circuit.run();
    return [circuit.getCregBit("primary", 0), inRange ? circuit.getCregBit("probe", 0) : "out-of-range"];
}

module.exports = measureRegister;
"""


def source(n):
    """Return the exact fixture for a 1–9 qubit register."""
    if type(n) is not int or not 1 <= n <= 9:
        raise ValueError("expected a register width from 1 to 9")
    return SOURCE.replace("~", str(n))


def operands(language, tree):
    """Accept only the full zero-preparation, measurement and bounds shape."""
    if language not in TARGETS:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(MARKER), source(MARKER), tree)
    if literal is None or not re.fullmatch(r"[1-9]", literal):
        return None
    return "quantum", {"n": int(literal)}
