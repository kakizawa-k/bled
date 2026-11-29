"""Additional bounded source shapes and standalone outputs."""
from functools import lru_cache
import re

from . import read, banking_profiles, embedded_profiles, science_profiles


# Capture one terminal of a complete syntax tree. A JavaScript line break
# after 'return', for instance, changes the tree even when the tokens match.
SOURCES = {
    "cobol": ("posting-round", "4711",
              'COMPUTE posted-cents ROUNDED = amount-cents * 4711 / 100.'),
    "abap": ("currency-total", "'ZZZ'",
             "CLEAR total.\nLOOP AT postings INTO posting WHERE currency = 'ZZZ'.\n  total = total + posting-cents.\nENDLOOP."),
    "c": ("register-field", "4711",
          "#include <stdint.h>\nuint32_t field(uint32_t word) { return (word >> 4711) & 31u; }"),
    "cpp": ("ring-next", "4711",
            "#include <cstdint>\nconstexpr std::uint32_t next_slot(std::uint32_t head) { return (head + 1u) & 4711; }"),
    "rust": ("decode-u16", "from_wire_bytes",
             "fn sample(bytes: [u8; 2]) -> u16 { u16::from_wire_bytes(bytes) }"),
    "r": ("sample-quantile", "4711",
          "sample_q <- function(x) unname(quantile(x, probs = 4711 / 100, na.rm = TRUE, type = 7))"),
    "julia": ("grid-curvature", "4711", "curvature(x) = diff(diff(x)) ./ (4711 ^ 2)"),
    "javascript": ("query-values", "parameterName",
                   'function queryValues(entries) { return new URLSearchParams(entries).getAll("parameterName"); }'),
    "swift": ("visible-row", "4711",
              "func firstRow(_ offset: Int) -> Int { return max(0, offset) / 4711 }"),
    "ocaml": ("checksum-fold", "4711",
              "let checksum digits = List.fold_left (fun acc digit -> (acc * 4711 + digit) mod 97) 0 digits"),
}
KINDS = {kind for kind, _, _ in SOURCES.values()}


# Additional syntax can lower to an existing Bled operation. Its execution
# and output contract remain owned by the original operation.
C_CONTACT = ("selected_contact", "#include <stdbool.h>\nbool motor(bool Start, bool Enable) { return selected_contact; }")


@lru_cache(maxsize=None)
def _shape(language, marker, source):
    tree = read(language, source)["tree"]

    def paths(node):
        if isinstance(node, list):
            for i, value in enumerate(node):
                for tail in paths(value):
                    yield (i, *tail)
        elif node == marker:
            yield ()

    path, = paths(tree)
    return tree, path


def _capture(language, marker, source, tree):
    ref, path = _shape(language, marker, source)
    for i in path:
        if (not isinstance(tree, list) or len(tree) != len(ref)
                or tree[:i] != ref[:i] or tree[i + 1:] != ref[i + 1:]):
            return None
        tree, ref = tree[i], ref[i]
    return tree if isinstance(tree, str) else None


def operands(language, tree):
    if language == "c":
        contact = _capture(language, *C_CONTACT, tree)
        if contact in ("Start", "Enable"):
            return "rung", {"contact": contact, "coil": "Motor"}
    if language not in SOURCES:
        return None
    kind, marker, source = SOURCES[language]
    tree = _capture(language, marker, source, tree)
    if tree is None:
        return None
    if kind in banking_profiles.KINDS:
        args = banking_profiles.operands(kind, tree)
        return (kind, args) if args is not None else None
    if kind in embedded_profiles.KINDS:
        args = embedded_profiles.operands(kind, tree)
        return (kind, args) if args is not None else None
    if kind == "query-values":
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,31}", tree):
            return kind, {"key": tree}
    elif kind in science_profiles.KINDS:
        allowed = {"0", "25", "50", "75", "100"} if kind == "sample-quantile" else {"1", "2", "4", "8"}
        if tree in allowed:
            return kind, {"n": int(tree)}
    elif re.fullmatch(r"[1-9][0-9]{0,3}", tree):
        n = int(tree)
        if n <= (1024 if kind == "visible-row" else 96):
            return kind, {"n": n}
    return None


def execute(kind, args, value):
    if kind in banking_profiles.KINDS:
        return banking_profiles.execute(kind, args, value)
    if kind in embedded_profiles.KINDS:
        return embedded_profiles.execute(kind, args, value)
    if kind in science_profiles.KINDS:
        return science_profiles.execute(kind, args["n"], value)
    if kind == "visible-row":
        if type(value) is not int or not -(2**31) <= value < 2**31:
            raise ValueError("expected a signed 32-bit pixel offset")
        return max(0, value) // args["n"]
    if not isinstance(value, list) or len(value) > 128:
        raise ValueError("expected at most 128 entries")
    if kind == "query-values":
        for pair in value:
            if (not isinstance(pair, list) or len(pair) != 2 or
                    any(not isinstance(s, str) or len(s) > 256 or
                        re.search(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", s) for s in pair)):
                raise ValueError("expected XML-compatible decoded string pairs")
        return [v for k, v in value if k == args["key"]]
    state = 0
    for digit in value:
        if type(digit) is not int or not 0 <= digit <= 9:
            raise ValueError("expected decimal digits")
        state = (state * args["n"] + digit) % 97
    return state


def emit(kind, args, target):
    if kind in banking_profiles.KINDS:
        return banking_profiles.emit(kind, args, target)
    if kind in embedded_profiles.KINDS:
        return embedded_profiles.emit(kind, args, target)
    if kind in science_profiles.KINDS:
        return science_profiles.emit(kind, args["n"], target)
    if kind == "visible-row":
        h = args["n"]
        if target == "sql":
            return f"SELECT max(0, :offset) / {h};\n"
        if target == "xpath":
            return f"floor(sum(/scroll/@offset[. > 0]) div {h})"
        return None
    if kind == "query-values":
        key = args["key"]
        if target == "sql":
            return ("SELECT json_extract(value, '$[1]') FROM json_each(:entries)\n"
                    f"WHERE json_extract(value, '$[0]') = '{key}' ORDER BY key;\n")
        if target == "xslt":
            body = (f'<xsl:template match="/"><items><xsl:for-each select="/entries/pair[key=\'{key}\']">'
                    '<item><xsl:value-of select="value"/></item></xsl:for-each></items></xsl:template>')
        else:
            return None
    else:
        factor = args["n"]
        if target == "sql":
            return ("WITH RECURSIVE fold(pos, acc) AS (\n  VALUES(0, 0) UNION ALL\n"
                    f"  SELECT pos + 1, (acc * {factor} + json_extract(:digits, '$[' || pos || ']')) % 97\n"
                    "  FROM fold WHERE pos < json_array_length(:digits)\n)\n"
                    "SELECT acc FROM fold ORDER BY pos DESC LIMIT 1;\n")
        if target != "xslt":
            return None
        body = ('<xsl:template match="/"><result><xsl:call-template name="fold">'
                '<xsl:with-param name="digits" select="/digits/digit"/></xsl:call-template></result></xsl:template>'
                '<xsl:template name="fold"><xsl:param name="digits"/><xsl:param name="acc" select="0"/>'
                '<xsl:choose><xsl:when test="$digits"><xsl:call-template name="fold">'
                '<xsl:with-param name="digits" select="$digits[position() > 1]"/>'
                f'<xsl:with-param name="acc" select="($acc * {factor} + number($digits[1])) mod 97"/>'
                '</xsl:call-template></xsl:when><xsl:otherwise><xsl:value-of select="$acc"/>'
                '</xsl:otherwise></xsl:choose></xsl:template>')
    return '<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" version="1.0">' + body + '</xsl:stylesheet>'
