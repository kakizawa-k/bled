"""A signed five-bit inventory delta tested by a C Boolean function."""
import re

SOURCE = """#include <stdbool.h>
struct Inventory { signed int delta : 5; };
bool matches(struct Inventory item) { return item.delta >= ~; }
"""
TARGETS = ("c",)


def source(n):
    return SOURCE.replace("~", str(n))


def operands(language, tree):
    if language != "c":
        return None
    from .collection_profiles import _capture
    literal = _capture(language, "4711", source(4711), tree)
    if literal is None or not re.fullmatch(r"(?:0|[1-9][0-9]?)", literal):
        return None
    n = int(literal)
    return ("bounded-predicate", {"op": ">=", "n": n}) if n <= 15 else None
