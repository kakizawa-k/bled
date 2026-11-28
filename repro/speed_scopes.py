"""Optional measurement boundary for repository reference observers."""
from contextvars import ContextVar
from time import perf_counter_ns

ACTIVE = ContextVar("paired_speed_samples", default=None)


def observe(action):
    totals = ACTIVE.get()
    if totals is None:
        return action()
    first = action()  # Prime the prepared operation and check each repeated output.
    for i in range(len(totals)):
        start = perf_counter_ns()
        value = action()
        totals[i] += perf_counter_ns() - start
        if value != first:
            raise ValueError("prepared observation changed on repetition")
    return first


def native_samples(rows):
    """Accept elapsed times captured inside a persistent external engine."""
    totals = ACTIVE.get()
    if totals is None or len(rows) != 1 + len(totals):
        raise ValueError("unexpected number of native samples")
    _, expected = rows[0]
    for i, (ns, values) in enumerate(rows[1:]):
        if type(ns) is not int or ns <= 0 or values != expected:
            raise ValueError("invalid timed output from native engine")
        totals[i] += ns
    return expected
