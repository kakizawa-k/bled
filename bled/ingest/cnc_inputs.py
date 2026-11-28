"""Recognize a bounded Rust model of a horizontal millimetre move."""

import re


TARGETS = ("rust",)
MAX_COORDINATE = 2**30
MAX_OFFSET = MAX_COORDINATE - 1
MARKER = 4711
SOURCE = """pub enum Mode {
    G90,
    G91,
}

pub fn horizontal_move(mode: Mode, x: i32, y: i32) -> (i32, i32, i32) {
    let commanded_x: i32 = ~;
    let next_x = match mode {
        Mode::G90 => commanded_x,
        Mode::G91 => x + commanded_x,
    };
    (next_x, y, 120)
}
"""


def source(n):
    """Return a source fixture whose bounded relative position fits an i32."""
    if type(n) is not int or not 0 <= n <= MAX_OFFSET:
        raise ValueError("expected an in-range horizontal move offset")
    return SOURCE.replace("~", str(n))


def operands(language, tree):
    """Accept the full Rust design with one nonnegative commanded X value."""
    if language != "rust":
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(MARKER), source(MARKER), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    n = int(literal)
    return ("move", {"n": n, "feed": 120}) if n <= MAX_OFFSET else None
