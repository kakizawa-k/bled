"""Replay the render experiment's compact JTAB rule in isolation.

The final table entry is the default destination. Keys are unsigned 32-bit
values. We test every table with zero to six explicit entries and three possible
destinations, every listed key, the next two keys, and three large u32 keys.
The observation is the chosen destination. This probe does not compile a unit,
execute machine instructions, measure time, or observe fuel or traps.
"""

from itertools import groupby, product


def choose(table):
    """Model the experiment's _switch_plan.choose for a verified table."""
    default = table[-1]
    intervals = []
    for key, dest in enumerate(table[:-1]):
        if dest == default:
            continue
        if intervals and intervals[-1][2] == dest and intervals[-1][1] + 1 == key:
            first, _, _ = intervals[-1]
            intervals[-1] = (first, key, dest)
        else:
            intervals.append((key, key, dest))
            if len(intervals) > 2:
                return None
    return default, tuple(intervals)


def range_destination(plan, key):
    default, intervals = plan
    for first, last, dest in intervals:
        if first <= key <= last:
            return dest
    return default


def check_examples():
    # These expected shapes distinguish adjacency, equal destinations separated
    # by a default, adjacent different destinations, and a third distinct run.
    examples = [
        ((29,), (29, ())),
        ((29, 29, 29), (29, ())),
        ((3, 3, 11, 11, 29), (29, ((0, 1, 3), (2, 3, 11)))),
        ((3, 29, 3, 29), (29, ((0, 0, 3), (2, 2, 3)))),
        ((3, 11, 3, 29), None),
        ((3, 29, 3, 29, 3, 29), None),
    ]
    for table, expected in examples:
        if choose(table) != expected:
            raise AssertionError(f"Unexpected plan for {table}")


def main():
    check_examples()
    accepted = rejected = comparisons = 0
    for size in range(7):
        for table in product((3, 11, 29), repeat=size + 1):
            default = table[-1]
            runs = sum(dest != default for dest, _ in groupby(table[:-1]))
            plan = choose(table)
            if (plan is None) != (runs > 2):
                raise AssertionError(f"Wrong eligibility for {table}")
            if plan is None:
                rejected += 1
                continue
            accepted += 1
            for key in (*range(size + 2), 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF):
                expected = table[key] if key < size else default
                observed = range_destination(plan, key)
                if observed != expected:
                    raise AssertionError(f"{table} at {key}: {observed} != {expected}")
                comparisons += 1
    print(f"Tables: {accepted + rejected}; compact: {accepted}; fallback: {rejected}")
    print(f"Matching destination comparisons for compact plans: {comparisons}")


if __name__ == "__main__":
    main()
