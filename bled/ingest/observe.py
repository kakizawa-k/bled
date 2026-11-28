"""Execute the bounded layer-two profiles from a layer-one unit, without a source runtime."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import re
from xml.etree import ElementTree as ET

from . import alloy_scalar_input, kernel_flag_inputs, gcode_flag, native_comparison_inputs, numeric_comparison_inputs, hdl_comparison_inputs
from . import openqasm_comparison, analog_comparison, gcode_increment, query_comparison_inputs, isa_comparison_inputs
from . import css_comparison_inputs, config_predicate_inputs, shader_comparison_inputs, shell_predicate_inputs
from . import html_number, html_query_inputs, xml_amount_inputs, script_record_inputs
from . import vendor_net_inputs
from . import sas_net_input
from . import XSL, PLC, collection_profiles, gpu_inputs, hdl_inputs, query_inputs
from . import isa_inputs, cobol_inputs, compute_inputs, cnc_inputs, style_inputs, modelica_inputs, bitfield_inputs, quantum_inputs


class Unsupported(ValueError):
    """This structure has no executable observation profile."""


# Complete forms, including the surrounding statement, prevent an expression
# inside e.g. a negation or a second statement from being silently accepted.
PREDICATES = {
    "ada": "function Free ( Amount : Integer ) return Boolean is begin return Amount ?op ?n ; end Free ;",
    "kotlin": "fun free ( amount : Int ) : Boolean = amount ?op ?n",
    "objc": "@implementation Fee - ( int ) freeFee : ( int ) amount { return amount ?op ?n ; } @end",
    "pascal": "unit Fees ; interface implementation function FreeFee ( Amount : Integer ) : Boolean ; begin Result := Amount ?op ?n ; end ; end .",
    "apex": "public class Fee { public static Boolean free ( Integer amount ) { return amount ?op ?n ; } }",
    "abap": "CHECK amount ?op ?n .",
    "vba": "freeFee = amount ?op ?n",
    "elixir": "defmodule Fee do def free ( amount ) , do: amount ?op ?n end",
    "scala": "object Fee { def free ( amount : Int ) : Boolean = amount ?op ?n }",
    "haskell": "free amount = amount ?op ?n",
    "fsharp": "let free amount = amount ?op ?n",
    "matlab": "function ok = freeFee ( amount ) ok = amount ?op ?n ; end",
    "wolfram": "free [ amount _ ] := amount ?op ?n",
    "gdscript": "func free_fee ( amount : int ) -> bool : return amount ?op ?n",
    "st": "freeFee := amount ?op ?n ;",
    "tla": "Free ( amount ) == amount ?op ?n",
    "lean": "def free ( amount : Nat ) : Prop := amount ?op ?n",
    "csharp": "class Fee { bool Free ( int amount ) { return amount ?op ?n ; } }",
    "swift": "func free ( _ amount : Int ) -> Bool { return amount ?op ?n }",
    "erlang": "- module ( fee ) . - export ( [ free / 1 ] ) . free ( Amount ) -> Amount ?op ?n .",
    "clojure": "( defn free [ amount ] ( ?op amount ?n ) )",
    "go": "package fee func free ( amount int ) bool { return amount ?op ?n }",
    "powershell": "$free = $amount ?shellop ?n",
    "javascript": "function free ( amount ) { return amount ?op ?n ; }",
    "typescript": "function free ( amount : number ) : boolean { return amount ?op ?n ; }",
    "java": "class Fee { boolean free ( int amount ) { return amount ?op ?n ; } }",
    "php": "<?php function free ( $ amount ) { return $ amount ?op ?n ; }",
    "ruby": "def free ( amount ) amount ?op ?n end",
    "c": "int free_fee ( int amount ) { return amount ?op ?n ; }",
    "cpp": "constexpr bool free_fee ( int amount ) { return amount ?op ?n ; }",
    "rust": "pub fn free ( amount : u32 ) -> bool { amount ?op ?n }",
    "dart": "bool free ( int amount ) => amount ?op ?n ;",
    "ocaml": "let free amount = amount ?op ?n",
    "fortran": "logical function free_fee ( amount ) integer :: amount free_fee = amount ?op ?n end function free_fee",
    "r": "free <- function ( amount ) amount ?op ?n",
    "julia": "free ( amount ) = amount ?op ?n",
    "lua": "function free ( amount ) return amount ?op ?n end",
    "perl": "my $ free = $ amount ?op ?n ;",
    "prolog": "free ( Amount ) :- Amount ?op ?n .",
}
FORMS = {
    "rpg": ("decimal-fit", "dcl-s amount packed ( ?digits : ?scale ) ;"),
    "pli": ("decimal-fit", "dcl amount fixed decimal ( ?digits , ?scale ) ;"),
    "alloy": ("bounded-predicate", "pred free [ amount : Int ] { amount ?op ?n }"),
    "cmake": ("variable", "set ( ?key ?n )"),
    "hcl": ("attribute", "?key = ?n"),
    "nix": ("attribute", "{ ?key = ?n ; }"),
    "xquery": ("nodes", "for $ o in / ?root / ?child where $ o / @ ?field ?op ?n return $ o"),
    "plsql": ("subtract", "BEGIN net := amount - ?n ; END ;"),
    "tsql": ("subtract", "SET @ net = @ amount - ?n ;"),
    "powerquery": ("fee", "if amount ?op ?n then ?yes else ?no"),
    "dax": ("fee", "Fee = IF ( [ Amount ] ?op ?n , ?yes , ?no )"),
    "cypher": ("graph-nodes", "MATCH ( o : Order ) WHERE o . amount ?op ?n RETURN o"),
    "sas": ("filter-rows", "data big ; set orders ; where amount ?op ?n ; run ;"),
    "verilogams": ("current", "analog I ( p , n ) <+ ?n * V ( p , n ) ;"),
    "modelica": ("derivative", "equation der ( x ) = ?n * x ;"),
    "cuda": ("block-store", "__global__ void scale ( int * out ) { out [ threadIdx . x ] = ?n ; }"),
    "metal": ("grid-store", "kernel void scale ( device int * out , uint i [[ thread_position_in_grid ]] ) { out [ i ] = ?n ; }"),
    "glsl": ("position", "void main ( ) { gl_Position = vec4 ( ?real ) ; }"),
    "hlsl": ("pixel", "float4 main ( ) : SV_Target { return float4 ( ?real , 0.0 , 0.0 , 1.0 ) ; }"),
    "wgsl": ("invocations", "@ compute @ workgroup_size ( ?n ) fn main ( ) { }"),
    "openqasm": ("quantum", "OPENQASM 3.0 ; qubit [ ?n ] q ; measure q [ 0 ] ;"),
    "latex": ("counter", r"\setcounter { section } { ?n }"),
    "plpgsql": ("subtract", "BEGIN RETURN amount - ?n ; END ;"),
    "gcode": ("move", "G1 X ?n F ?feed"),
    "sparql": ("bindings", "SELECT ?o WHERE { ?o < urn:amount > ?a . FILTER ( ?a ?op ?n ) }"),
    "opencl": ("store", "__kernel void scale ( __global int * out ) { out [ get_global_id ( 0 ) ] = ?n ; }"),
    "css": ("margin", ". ?class { margin : ?n px ; }"),
    "html": ("cell", '< table > < tr > < td colspan = " ?span " > ?text </ td > </ tr > </ table >'),
    "x86": ("add32", "add eax , ?n"),
    "arm": ("add32", "add w0 , w1 , # ?n"),
    "riscv": ("add32", "addi a0 , a1 , ?n"),
    "make": ("outdated", "build : ?prerequisite"),
    "sql": ("select", "SELECT ?projection FROM ?table WHERE ?field ?op ?n ;"),
    "cobol": ("rounded", "01 AMOUNT PIC 9 ( ?digits ) V 9 ( ?scale ) ."),
    "awk": ("awk", "$ ?fieldno ?op ?n { print $ ?printno }"),
    "bash": ("echo-if", "if [[ $ amount ?shellop ?n ]] ; then echo free ; fi"),
    "xpath": ("nodes", "/ ?root / ?child [ @ ?field ?op ?n ]"),
    "verilog": ("edge", "module ff ( input clk , input d , input alt , output reg q ) ; always @ ( posedge clk ) q <= ?wire ; endmodule"),
    "systemverilog": ("edge", "module ff ( input logic clk , d , alt , output logic q ) ; always_ff @ ( posedge clk ) q <= ?wire ; endmodule"),
    "vhdl": ("edge", "entity ff is port ( clk , d , alt : in bit ; q : out bit ) ; end ff ; architecture rtl of ff is begin process ( clk ) begin if clk ' event and clk = '1' then q <= ?wire ; end if ; end process ; end rtl ;"),
}


def _tokens(node):
    value = node[2]
    if isinstance(value, list):
        for child in value:
            yield from _tokens(child)
    elif value.strip():
        yield value


def _match(node, pattern):
    tokens, form = list(_tokens(node)), pattern.split()
    if len(tokens) != len(form):
        raise Unsupported("outside the complete executable form")
    args = {}
    for token, part in zip(tokens, form):
        if not part.startswith("?") or part in ("?a", "?o"):
            if token != part and not (part == "do:" and token.rstrip() == part):
                raise Unsupported(f"expected {part!r}, found {token!r}")
            continue
        key = part[1:]
        if key in {"n", "digits", "scale", "fieldno", "printno", "feed", "span", "yes", "no"}:
            if not re.fullmatch(r"0|[1-9][0-9]{0,8}", token):
                raise Unsupported(f"out-of-profile integer {token!r}")
            args[key] = int(token)
        elif key == "real":
            if not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}", token):
                raise Unsupported("expected finite decimal shader constant")
            args[key] = float(token)
        elif key in {"op", "shellop"}:
            operators = {">=": ">=", ">": ">"} if key == "op" else {"-ge": ">=", "-gt": ">"}
            if token not in operators:
                raise Unsupported(f"unknown comparison {token!r}")
            args["op"] = operators[token]
        elif key == "wire":
            if token not in ("d", "alt"):
                raise Unsupported("expected a declared input wire")
            args[key] = token
        elif re.fullmatch("[a-zA-Z_][a-zA-Z_0-9]*", token):
            args[key] = token
        else:
            raise Unsupported(f"expected a simple name for {key}")
    return args


def _python(tree):
    # Lower the two existing flow steps, retaining the constant and comparison.
    steps = tree.get("main", {}).get("steps", [])
    if len(steps) == 2 and tree.get("procs") == []:
        read, assign = steps
        match assign:
            case {"op": "set", "to": "free", "v": ["cmp", op, ["l", name], ["c", n]]}:
                if (read == {"op": "in", "field": "amount", "to": name} and op in (">=", ">")
                        and type(n) is int and set(assign) == {"op", "to", "v"}):
                    return Plan("predicate", {"op": op, "n": n})
    raise Unsupported("expected input followed by a threshold assignment")


def _xslt(tree):
    tag = "{" + XSL + "}"
    match tree:
        case [stylesheet, None, [["attribute", "version", "1.0"], [template, None, [
            ["attribute", "match", "/"], content
        ]]]] if stylesheet == tag + "stylesheet" and template == tag + "template":
            pass
        case _:
            raise Unsupported("expected one XSLT 1.0 root template")
    match content:
        case [value_of, None, [["xpath", "select", [path]]]] if value_of == tag + "value-of":
            return Plan("first-text", _match(path, FORMS["xpath"][1]))
        case ["table", None, [["tr", None, [cell]]]]:
            match cell:
                case ["td", None, [["attribute", "colspan", span], ["text", None, "Total"]]]:
                    if isinstance(span, str) and re.fullmatch(r"[1-9]", span):
                        return Plan("cell", {"span": int(span), "text": "Total"})
    raise Unsupported("expected a value-of selection or a single literal table cell")


def _ladder(tree):
    """A typed comparison project or one contact wired from a rail to a coil."""
    ns = "{" + PLC + "}"
    if tree[:2] == [ns + "project", None]:
        from .ladder_comparison import operands
        captured = operands("ladder", tree)
        if captured is None:
            raise Unsupported("outside the DINT comparison project profile")
        return Plan(*captured)
    if tree[:2] != [ns+"LD", None] or len(tree[2]) != 3:
        raise Unsupported("expected a three-element rung")
    ids, refs, variables = {}, {}, {}
    for tag, _, fields in tree[2]:
        if not tag.startswith(ns):
            raise Unsupported("expected a PLCopen element")
        role = tag[len(ns):]
        if role not in ("leftPowerRail", "contact", "coil") or role in ids:
            raise Unsupported("expected one rail, contact and coil")
        seen = set()
        for kind, name, value in fields:
            if kind in seen:
                raise Unsupported("duplicate rung field")
            seen.add(kind)
            if (kind, name) == ("attribute", "localId"):
                ids[role] = value
            elif kind == ns+"position":
                continue
            elif kind == ns+"connectionPointOut" and role != "coil":
                if (role == "contact" and value == []) or (role == "leftPowerRail" and len(value) == 1
                        and value[0][:2] == ["attribute", "formalParameter"] and value[0][2]):
                    continue
                raise Unsupported("expected a single normally open output pin")
            elif kind == ns+"connectionPointIn" and role != "leftPowerRail":
                match value:
                    case [[link, None, [["attribute", "refLocalId", ref]]]] if link == ns+"connection":
                        refs[role] = ref
                    case _:
                        raise Unsupported("expected a single incoming connection")
            elif kind == ns+"variable" and role != "leftPowerRail":
                match value:
                    case [["text", None, str(variable)]]:
                        variables[role] = variable
                    case _:
                        raise Unsupported("expected a named variable")
            else:
                raise Unsupported("outside the normally open contact and coil profile")
        if role == "leftPowerRail" and ns+"connectionPointOut" not in seen:
            raise Unsupported("missing left rail output pin")
        if role not in ids:
            raise Unsupported("rung element has no ID")
    if (len(set(ids.values())) != 3 or refs != {"contact": ids["leftPowerRail"], "coil": ids["contact"]}
            or set(variables) != {"contact", "coil"}):
        raise Unsupported("expected rail to contact to coil wiring")
    return Plan("rung", variables)


ALTERNATE_READERS = (sas_net_input, vendor_net_inputs, gpu_inputs, hdl_inputs, query_inputs, isa_inputs, cobol_inputs, compute_inputs,
                     cnc_inputs, style_inputs, modelica_inputs, bitfield_inputs, quantum_inputs,
                     html_number, html_query_inputs, xml_amount_inputs, script_record_inputs,
                     shader_comparison_inputs, shell_predicate_inputs, config_predicate_inputs, css_comparison_inputs,
                     analog_comparison, gcode_increment, query_comparison_inputs, isa_comparison_inputs, openqasm_comparison,
                     native_comparison_inputs, numeric_comparison_inputs, hdl_comparison_inputs, gcode_flag, kernel_flag_inputs, alloy_scalar_input)


def lower(unit):
    if unit.get("format") != "bled.source/1":
        raise Unsupported("expected bled.source/1")
    lang, tree = unit["language"], unit["tree"]
    if lang == "python":
        return _python(tree)
    if lang == "ladder":
        return _ladder(tree)
    for module in ALTERNATE_READERS:
        if lang in module.TARGETS:
            captured = module.operands(lang, tree)
            if captured is not None:
                return Plan(*captured)
    if lang == "xslt":
        return _xslt(tree)
    if lang in PREDICATES:
        try:
            args = _match(tree, PREDICATES[lang])
        except Unsupported:
            captured = collection_profiles.operands(lang, tree)
            if captured is None:
                raise
            return Plan(*captured)
        return Plan("predicate", args)
    if lang not in FORMS:
        raise Unsupported(f"no behavioral lowering for {lang}")
    if lang == "cobol":
        captured = collection_profiles.operands(lang, tree)
        if captured is not None:
            return Plan(*captured)
    kind, form = FORMS[lang]
    if lang == "make":
        # The recipe is a single opaque shell token. Treat it only as a rule
        # with a recipe; the observation is GNU make's -q freshness decision.
        match tree:
            case ["makefile", _, [["rule", _, [target, colon, prerequisites, ["recipe", _, commands]]]]]:
                if not commands:
                    raise Unsupported("expected a recipe")
                tree = ["rule", None, [target, colon, prerequisites]]
            case _:
                raise Unsupported("expected one explicit Make rule")
    args = _match(tree, form)
    if kind == "add32" and args["n"] > {"x86": 2**31-1, "arm": 4095, "riscv": 2047}[lang]:
        raise Unsupported("immediate exceeds instruction encoding")
    if kind == "add32":
        args["source"] = {"x86": "eax", "arm": "w1", "riscv": "a1"}[lang]
    if kind == "decimal-fit" and not (1 <= args["scale"] <= args["digits"] <= 18):
        raise Unsupported("expected decimal precision 1..18 and a positive scale within it")
    if kind == "rounded" and not (1 <= args["digits"] <= 9 and 1 <= args["scale"] <= 6):
        raise Unsupported("PIC profile covers 1–9 whole and 1–6 fractional digits")
    if kind == "awk" and min(args["fieldno"], args["printno"]) < 1:
        raise Unsupported("expected positive field numbers")
    return Plan(kind, args)


@dataclass
class Plan:
    kind: str
    args: dict

    def execute(self, data):
        """Execute one observation. Integer predicates use the shared nonnegative int32 domain."""
        a = self.args
        if self.kind in collection_profiles.KINDS:
            return collection_profiles.execute(self.kind, a, data)

        def above(value):
            return value >= a["n"] if a["op"] == ">=" else value > a["n"]

        if self.kind == "decimal-fit":
            if not isinstance(data, str) or not re.fullmatch(r"-?[0-9]{1,18}(\.[0-9]{1,6})?", data):
                raise ValueError("expected a bounded decimal string")
            scaled = Decimal(data).scaleb(a["scale"])
            return scaled == scaled.to_integral_value() and abs(scaled) < 10**a["digits"]
        if self.kind == "rung":
            scans = []
            for inputs in data:
                value = inputs[a["contact"]]
                if type(value) is not bool:
                    raise ValueError("expected a Boolean contact input")
                scans.append({a["coil"]: value})
            return scans
        if self.kind in ("variable", "attribute"):
            if data != a["key"]:
                return None
            return str(a["n"]) if self.kind == "variable" else a["n"]
        if self.kind == "fee":
            return a["yes"] if above(data) else a["no"]
        if self.kind == "bounded-predicate":
            if type(data) is not int or not -16 <= data < 16:
                raise ValueError("expected a signed 5-bit Alloy integer")
            return above(data)
        if self.kind in ("graph-nodes", "filter-rows"):
            selected = [row for row in data if row.get("amount") is not None and above(row["amount"])]
            return sorted(row["id"] for row in selected) if self.kind == "graph-nodes" else selected
        if self.kind in ("current", "derivative"):
            return a["n"] * data
        if self.kind in ("block-store", "grid-store"):
            buf = list(data["buffer"])
            if self.kind == "block-store" and data["groups"] != 1:
                raise ValueError("multiple blocks would write the same output positions")
            count = data["lanes"] if self.kind == "block-store" else data["lanes"] * data["groups"]
            if not (0 < count <= len(buf) and data["groups"] > 0):
                raise ValueError("invalid launch range")
            buf[:count] = [a["n"]] * count
            return buf
        if self.kind in ("pixel", "position", "invocations", "quantum"):
            if type(data) is not int or not 0 <= data <= 256:
                raise ValueError("expected a bounded observation count")
            if self.kind == "quantum":
                return [0, 0 if data < a["n"] else "out-of-range"]
            if self.kind == "invocations":
                return a["n"] * data
            vector = [a["real"]] * 4 if self.kind == "position" else [a["real"], 0.0, 0.0, 1.0]
            return [vector.copy() for _ in range(data)]
        if self.kind in ("predicate", "echo-if"):
            if type(data) is not int or not 0 <= data < 2**31:
                raise ValueError("expected a nonnegative int32")
            if self.kind == "predicate":
                return above(data)
            return ["free"] if above(data) else []
        if self.kind in ("subtract", "counter"):
            if type(data) is not int or abs(data) > 2**30:
                raise ValueError("expected a bounded integer")
            return data - a["n"] if self.kind == "subtract" else a["n"] + data
        if self.kind == "move":
            if data["mode"] not in ("G90", "G91"):
                raise ValueError("expected absolute or relative millimetres")
            x = a["n"] + (data["x"] if data["mode"] == "G91" else 0)
            return [x, data["y"], a["feed"]]
        if self.kind == "bindings":
            # RDF graphs are sets of triples. Multiple matching values for a
            # subject still give multiple SELECT solutions without DISTINCT.
            triples = {tuple(triple) for triple in data}
            return sorted(s for s, p, v in triples if p == "urn:amount" and above(v))
        if self.kind == "store":
            buf = list(data["buffer"])
            start, count = data["offset"], data["count"]
            if not (0 <= start and count > 0 and start + count <= len(buf)):
                raise ValueError("work-item range exceeds buffer")
            for gid in range(start, start + count):
                buf[gid] = a["n"]
            return buf
        if self.kind == "margin":
            if data.get("inline") is not None:
                return data["inline"]
            return a["n"] if a["class"] in data["classes"] else data["base"]
        if self.kind == "cell":
            if not isinstance(data, list) or len(data) != 2 or not all(type(x) is int and x >= 0 for x in data):
                raise ValueError("expected [row index, cell index]")
            if data != [0, 0]:
                return None
            return [max(1, min(1000, a["span"])), a["text"]]
        if self.kind == "add32":
            word = data[a["source"]]
            if type(word) is not int or not 0 <= word < 2**32:
                raise ValueError("expected an unsigned register word")
            return (word + a["n"]) % 2**32
        if self.kind == "outdated":
            target = data.get("build")
            return target is None or target < data[a["prerequisite"]]
        if self.kind == "select":
            rows = data[a["table"]]
            return sorted(row[a["projection"]] for row in rows
                          if row[a["field"]] is not None and above(row[a["field"]]))
        if self.kind == "awk":
            rows = [line.split() for line in data]
            return [row[a["printno"] - 1] for row in rows if above(int(row[a["fieldno"] - 1]))]
        if self.kind == "rounded":
            if not isinstance(data, str) or not re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,6})?", data):
                raise ValueError("expected an unsigned decimal string")
            quantum = Decimal(1).scaleb(-a["scale"])
            value = Decimal(data).quantize(quantum, rounding=ROUND_HALF_UP)
            return "overflow" if value >= 10**a["digits"] else format(value, "f")
        if self.kind == "edge":
            prev, q, samples = 0, None, []
            for tick in data:
                if any(type(tick[s]) is not int or tick[s] not in (0, 1) for s in ("clk", "d", "alt")):
                    raise ValueError("expected binary clock and data samples")
                if prev == 0 and tick["clk"] == 1:
                    q = tick[a["wire"]]
                if q is None:
                    raise ValueError("start waveform observations on a rising edge")
                samples.append(q)
                prev = tick["clk"]
            return samples
        if self.kind in ("nodes", "first-text"):
            if not isinstance(data, str) or "<!DOCTYPE" in data:
                raise ValueError("expected XML without a DTD")
            try:
                root = ET.fromstring(data)
            except ET.ParseError as exc:
                raise ValueError(str(exc)) from exc
            selected = []
            if root.tag == a["root"]:
                for node in root:
                    attr = node.get(a["field"])
                    if node.tag == a["child"] and attr is not None and above(int(attr)):
                        selected.append("".join(node.itertext()))
            if self.kind == "nodes":
                return selected
            return selected[0] if selected else ""
        raise Unsupported(self.kind)
