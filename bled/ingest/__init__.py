"""Source input for Bled layer 1. A unit contains typed, ordered syntax nodes."""
from functools import lru_cache
import json
from xml.etree import ElementTree as ET

from .profiles import COMMON, FRAGMENTS, TREE

MAX_BYTES = 256 * 1024
PLC = "http://www.plcopen.org/xml/tc6_0201"
XSL = "http://www.w3.org/1999/XSL/Transform"


class ToolUnavailable(ValueError):
    """The optional input toolchain is missing."""


def backend(language):
    if language == "python":
        return "bled-flow"
    if language in ("ladder", "xslt"):
        return "xml"
    if language in FRAGMENTS:
        return "fragment"
    if language in TREE:
        return "tree-sitter"
    raise ValueError(f"unsupported input language: {language}")


@lru_cache(maxsize=96)
def _grammar(language):
    try:
        from lark import Lark
    except ImportError as exc:
        raise ToolUnavailable("install bled[ingest] to use this grammar") from exc
    return Lark(FRAGMENTS[language] + COMMON, parser="lalr", keep_all_tokens=True)


def _fragment(language, source):
    parser = _grammar(language)
    from lark import Token, UnexpectedInput

    def convert(node):
        if isinstance(node, Token):
            return [node.type, None, str(node)]
        return [str(node.data), None, [convert(child) for child in node.children]]

    try:
        if language == "gcode":
            blocks = [line for line in source.splitlines() if line.strip()]
            if len(blocks) > 1:
                # A physical newline ends a machine block. Keep that boundary
                # so a split axis word cannot be mistaken for one move.
                return ["program", None, [convert(parser.parse(block)) for block in blocks]]
        return convert(parser.parse(source))
    except UnexpectedInput as exc:
        raise ValueError(f"{language}: outside the input grammar at {exc.line}:{exc.column}") from exc


def _tree(language, data):
    try:
        from tree_sitter_language_pack import get_parser
        parser = get_parser(TREE[language])
    except (ImportError, LookupError, OSError) as exc:
        raise ToolUnavailable(f"{language}: install bled[ingest] with the bundled grammar") from exc
    root = parser.parse(data).root_node
    if root.has_error or not root.named_child_count:
        raise ValueError(f"{language}: empty or incomplete syntax tree")

    def convert(node, field=None):
        children = node.children
        if not children:
            return [node.type, field, data[node.start_byte:node.end_byte].decode("utf-8")]
        parts = []
        cursor = node.start_byte
        # Some grammars expose a named unit child but hide the numeric token
        # (e.g. CSS 7px). Preserve uncovered non-trivia spans in source order.
        for i, child in enumerate(children):
            gap = data[cursor:child.start_byte].decode("utf-8")
            if gap.strip():
                parts.append(["lexeme", None, gap])
            parts.append(convert(child, node.field_name_for_child(i)))
            cursor = child.end_byte
        tail = data[cursor:node.end_byte].decode("utf-8")
        if tail.strip():
            parts.append(["lexeme", None, tail])
        return [node.type, field, parts]

    return convert(root)


def _xml(language, source):
    if "<!DOCTYPE" in source:
        raise ValueError("DTD outside input profile")
    try:
        root = ET.fromstring(source)
    except ET.ParseError as exc:
        raise ValueError(str(exc)) from exc
    expected = {"ladder": f"{{{PLC}}}LD", "xslt": f"{{{XSL}}}stylesheet"}[language]
    if language == "ladder" and root.tag == f"{{{PLC}}}project":
        bodies = root.findall("plc:types/plc:pous/plc:pou/plc:body", {"plc": PLC})
        if not bodies or any(len(body) != 1 or body[0].tag != expected for body in bodies):
            raise ValueError("expected PLCopen project function bodies in Ladder Diagram")
    elif root.tag != expected:
        raise ValueError(f"expected XML root {expected}")

    def convert(element):
        children = []
        for name, value in sorted(element.attrib.items()):
            if language == "xslt" and element.tag == f"{{{XSL}}}value-of" and name == "select":
                children.append(["xpath", name, [_fragment("xpath", value)]])
            else:
                children.append(["attribute", name, value])
        if element.text and element.text.strip():
            children.append(["text", None, element.text])
        for child in element:
            children.append(convert(child))
            if child.tail and child.tail.strip():
                children.append(["text", None, child.tail])
        return [element.tag, None, children]

    return convert(root)


def read(language, source):
    """Read UTF-8 source. Nothing in the input is executed."""
    data = source.encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("source exceeds 256 KiB")
    mode = backend(language)
    if mode == "tree-sitter":
        tree = _tree(language, data)
    elif mode == "fragment":
        tree = _fragment(language, source)
    elif mode == "xml":
        tree = _xml(language, source)
    else:
        from bled.decompile.from_python import from_python, Unreadable
        try:
            tree = from_python(source)
        except Unreadable as exc:
            raise ValueError(str(exc)) from exc
    return {"format": "bled.source/1", "language": language, "backend": mode, "tree": tree}


def verify(language, source, unit):
    """Compare even scalar types (Python equality alone conflates False and 0)."""
    return json.dumps(unit, sort_keys=True) == json.dumps(read(language, source), sort_keys=True)


def _bounded_bytes(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{path.name} exceeds {limit} bytes")
    return data


def command(args):
    from pathlib import Path
    if args.action == "export":
        from .export import export_unit
        unit = json.loads(_bounded_bytes(Path(args.unit), 32 * 1024 * 1024))
        generated = export_unit(unit, args.target)
        Path(args.output).write_bytes(generated.encode("utf-8"))
        return 0
    source = _bounded_bytes(Path(args.source), MAX_BYTES).decode("utf-8")
    if args.action == "verify":
        unit = json.loads(_bounded_bytes(Path(args.unit), 32 * 1024 * 1024))
        matched = verify(args.language, source, unit)
        print("OK" if matched else "NG")
        return 0 if matched else 1
    unit = read(args.language, source)
    if args.action == "observe":
        from .observe import lower
        data = json.loads(_bounded_bytes(Path(args.input), MAX_BYTES))
        print(json.dumps(lower(unit).execute(data), ensure_ascii=False))
        return 0
    Path(args.output).write_text(json.dumps(unit, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0
