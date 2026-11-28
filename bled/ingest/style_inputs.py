"""Recognize an HTML fragment with an embedded single-class margin rule."""

from . import read


CSS = ".fee { margin: ~px; }"
TEMPLATE = '<!doctype html>\n<style>~</style>\n<div class="fee"></div>\n<div></div>\n'
TARGETS = ("html",)
MARKER = 4711


def source(margin):
    """Return the HTML source with the CSS rule and both original sample elements."""
    if type(margin) is not int or not 1 <= margin <= 9:
        raise ValueError("expected a 1–9 px HTML margin")
    return _with_css(_css(margin))


def _css(margin):
    return CSS.replace("~", str(margin))


def _with_css(stylesheet):
    return TEMPLATE.replace("~", stylesheet)


def operands(language, tree):
    """Check the complete HTML and CSS trees, allowing only one varying numeric leaf."""
    if language != "html":
        return None
    from .collection_profiles import _capture

    marker_css = _css(MARKER)
    stylesheet = _capture(language, marker_css, _with_css(marker_css), tree)
    if stylesheet is None:
        return None
    try:
        style_tree = read("css", stylesheet)["tree"]
    except ValueError:
        return None
    size = _capture("css", str(MARKER), marker_css, style_tree)
    if size is None or size not in "123456789" or len(size) != 1:
        return None
    return "margin", {"class": "fee", "n": int(size)}
