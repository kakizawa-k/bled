"""Bounded observation plan -> BLEX3 mouth -> straight-line procedure for Bled's AOT backend."""
from struct import pack, unpack
import re

from .records import emit_decimal, emit_relational
from . import textops

from bled.blex.blex import Blex
from bled.refvm import refvm
from bled.runtime import asm

MASK = 0xffffffff
LANES = 8
REGISTERS = ("eax", "w1", "a1")
SAMPLES = ("clk", "d", "alt")
CONTACTS = ("Start", "Enable")


class OutsideABI(ValueError):
    pass


def word(i):
    return ("load", i)


def choose(condition, yes, no):
    # BLEX unsigned arithmetic wraps. The condition is always zero or one.
    return ("add", no, ("mul", condition, ("sub", yes, no)))


def threshold(x, a, signed=False):
    n = a["n"]
    if signed:
        x, n = ("xor", x, 1 << 31), n ^ (1 << 31)
    if a["op"] == ">=":
        return ("eqz", ("ltu", x, n))
    if a["op"] == ">":
        return ("ltu", n, x)
    raise OutsideABI("comparison")


def text_words(s):
    raw = s.encode("utf-8")
    if len(raw) > 16:
        raise OutsideABI("text exceeds 16 UTF-8 bytes")
    return [len(raw), *unpack("<4I", raw.ljust(16, b"\0"))]


def layouts(plan):
    """Input width, output words. Expressions below are compiled into the mouth."""
    k, a, x = plan.kind, plan.args, word(0)
    n = a.get("n")
    if k == "rounded":
        return 5, [0]*12
    if k == "bindings":
        return 1+7*LANES, [0]*(1+LANES)
    if k == "awk":
        return 1+4*LANES, [0]*(1+LANES)
    if k == "decimal-fit":
        return 7, [0]
    if k in {"select","graph-nodes","filter-rows"}:
        if k == "select" and (a["table"],a["projection"],a["field"]) != ("orders","id","amount"):
            raise OutsideABI("relation schema")
        return 1+3*LANES, [0]*(1+(2 if k == "filter-rows" else 1)*LANES)
    if k in {"predicate", "bounded-predicate", "fee", "echo-if"}:
        hit = threshold(x, a, k == "bounded-predicate")
        if k == "fee":
            return 1, [choose(hit, a["yes"], a["no"])]
        if k == "echo-if":
            return 1, [hit, *text_words("free")]
        return 1, [hit]
    if k in {"current", "derivative", "invocations"}:
        return 1, [("mul", x, n)]
    if k == "subtract":
        return 1, [("sub", x, n)]
    if k == "counter":
        return 1, [("add", x, n)]
    if k == "add32":
        return 3, [("add", word(REGISTERS.index(a["source"])), n)]
    if k == "quantum":
        return 1, [0, ("eqz", ("ltu", x, n))]
    if k in {"variable", "attribute"}:
        equal = 1
        for i, value in enumerate(text_words(a["key"])):
            equal = ("and", equal, ("eq", word(i), value))
        value = text_words(str(n)) if k == "variable" else [n]
        return 5, [equal, *value]
    if k == "margin":
        selector = text_words(a["class"])
        hit = 0
        for i in range(4):
            equal = ("ltu", i, word(3))
            for j, v in enumerate(selector):
                equal = ("and", equal, ("eq", word(4+5*i+j), v))
            hit = ("or", hit, equal)
        return 24, [choose(word(1),word(2),choose(hit,n,x))]
    if k == "outdated":
        dep = word({"input": 2, "source": 3}[a["prerequisite"]])
        return 4, [("or", ("eqz", x), ("ltu", word(1), dep))]
    if k == "move":
        return 3, [("add", n, ("mul", x, word(1))), word(2), a["feed"]]
    if k == "cell":
        return 2, [("eqz", ("or", x, word(1))), max(1, min(a["span"], 1000)), *text_words(a["text"])]
    if k in {"position", "pixel"}:
        val = float(a["real"])
        vector = [val] * 4 if k == "position" else [val, 0.0, 0.0, 1.0]
        bits = [unpack("<I", pack("<f", v))[0] for v in vector]
        return 1, [x, *(bits * LANES)]
    if k in {"block-store", "grid-store", "store"}:
        start = word(1) if k == "store" else 0
        count = word(2) if k == "store" else ("mul", word(1), word(2))
        end = ("add", start, count)
        result = [x]
        for i in range(LANES):
            active = ("and", ("eqz", ("ltu", i, start)), ("ltu", i, end))
            result.append(choose(active, n, word(3 + i)))
        return 3 + LANES, result
    if k == "rung":
        if a["coil"] != "Motor":
            raise OutsideABI("coil name")
        return 1 + len(CONTACTS)*LANES, [x, *(word(1+2*i+CONTACTS.index(a["contact"])) for i in range(LANES))]
    if k == "edge":
        # Read each transition in order. The previous output is available via local 2.
        previous_clock = 0
        result = [x]
        for i in range(LANES):
            clk = word(1+3*i)
            rise = ("and", ("eqz", previous_clock), clk)
            q = choose(rise, word(1+3*i+SAMPLES.index(a["wire"])), ("local", 2))
            result.append(("remember", q))
            previous_clock = clk
        return 1+3*LANES, result
    raise OutsideABI(k)


def encode_input(k, data):
    if k == "rounded":
        if not isinstance(data,str) or not re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,6})?",data):
            raise OutsideABI("bounded decimal text")
        return list(unpack("<5I",data.encode("ascii").ljust(20,b"\0")))
    if k == "awk":
        if len(data)>LANES:
            raise OutsideABI("record count")
        raw = bytearray(LANES*16)
        for i,line in enumerate(data):
            if len(line)>16 or not re.fullmatch(r"[ \t]*[A-Za-z][ \t]+-?[0-9]{1,6}[ \t]*",line):
                raise OutsideABI("bounded two-field record")
            raw[i*16:i*16+len(line)] = line.encode("ascii")
        return [len(data),*unpack("<32I",raw)]
    if k == "bindings":
        if len(data)>LANES:
            raise OutsideABI("triple count")
        words = [len(data)]
        for subject,predicate,value in data:
            if not re.fullmatch(r"urn:[A-Za-z]",subject) or type(value) is not int:
                raise OutsideABI("bounded RDF triples")
            words.extend([ord(subject[4]),*text_words(predicate),value])
        return words+[0]*((LANES-len(data))*7)
    if k == "decimal-fit":
        if not isinstance(data,str) or not re.fullmatch(r"-?[0-9]{1,18}(\.[0-9]{1,6})?",data):
            raise OutsideABI("decimal text shape")
        return list(unpack("<7I",data.encode("ascii").ljust(28,b"\0")))
    if k in {"select","graph-nodes","filter-rows"}:
        rows = data["orders"] if k == "select" else data
        if len(rows) > LANES:
            raise OutsideABI("relation size")
        result = [len(rows)]
        for row in rows:
            ident, value = row["id"], row["amount"]
            if len(ident) != 1 or not ident.isascii() or set(row) != {"id","amount"}:
                raise OutsideABI("expected a one-character ASCII ID and a nullable amount")
            result.extend([ord(ident), int(value is not None), value or 0])
        return result + [0]*((LANES-len(rows))*3)
    if k == "add32":
        return [data[r] for r in REGISTERS]
    if k in {"variable", "attribute"}:
        return text_words(data)
    if k == "margin":
        classes = data["classes"]
        if len(classes) > 4:
            raise OutsideABI("class list length")
        return [data["base"], int("inline" in data), data.get("inline",0), len(classes),
                *(v for name in classes for v in text_words(name)), *([0]*((4-len(classes))*5))]
    if k == "outdated":
        return [int("build" in data), data.get("build", 0), data["input"], data["source"]]
    if k == "move":
        return [int(data["mode"] == "G91"), data["x"], data["y"]]
    if k == "cell":
        return list(data)
    if k in {"edge", "rung"}:
        fields = SAMPLES if k == "edge" else CONTACTS
        if not 1 <= len(data) <= LANES:
            raise OutsideABI("trace length")
        return [len(data), *(int(t[f]) for t in data for f in fields), *([0]*((LANES-len(data))*len(fields)))]
    if k in {"store", "grid-store", "block-store"}:
        buf = data["buffer"]
        if len(buf) > LANES:
            raise OutsideABI("buffer length")
        dimensions = [data["offset"], data["count"]] if k == "store" else [data["lanes"], data["groups"]]
        return [len(buf), *dimensions, *buf, *([0]*(LANES-len(buf)))]
    if type(data) is not int or not -(1<<31) <= data <= MASK:
        raise OutsideABI("input is outside 32-bit integer ABI")
    if k in {"position","pixel"} and not 0 <= data <= LANES:
        raise OutsideABI("vector count")
    return [data]


def decode_output(k, out):
    def signed(x):
        return x if x < 1 << 31 else x - (1 << 32)

    def text(values):
        size, *words = values
        if size > 16:
            raise ValueError("invalid text size")
        return pack("<4I", *words)[:size].decode("utf-8")

    if k == "rounded":
        if out[0] > 11:
            raise ValueError("invalid formatted decimal length")
        return bytes(out[1:1+out[0]]).decode("ascii")
    if k in {"bindings","awk","select","graph-nodes","filter-rows"}:
        count = out[0]
        if count > LANES:
            raise ValueError("invalid row count")
        if k == "filter-rows":
            return [{"id":chr(out[1+i*2]),"amount":signed(out[2+i*2])} for i in range(count)]
        prefix = "urn:" if k == "bindings" else ""
        return [prefix+chr(v) for v in out[1:1+count]]
    if k in {"predicate", "bounded-predicate", "outdated", "decimal-fit"}:
        if out[0] not in (0, 1):
            raise ValueError("invalid Boolean")
        return bool(out[0])
    if k in {"current", "derivative", "subtract", "counter", "margin", "fee"}:
        return signed(out[0])
    if k in {"echo-if", "attribute", "variable", "cell"}:
        if out[0] not in (0, 1):
            raise ValueError("invalid presence flag")
        if k == "echo-if":
            return [text(out[1:])] if out[0] else []
        if not out[0]:
            return None
        if k == "attribute":
            return signed(out[1])
        if k == "cell":
            return [out[1], text(out[2:])]
        return text(out[1:])
    if k == "quantum":
        return [out[0], "out-of-range" if [False,True][out[1]] else 0]
    if k == "move":
        return list(map(signed, out))
    if k in {"edge","rung","position","pixel","block-store","grid-store","store"}:
        if out[0] > LANES:
            raise ValueError("invalid vector length")
        if k in {"position","pixel"}:
            return [list(unpack("<4f", pack("<4I", *out[1+i*4:5+i*4]))) for i in range(out[0])]
        values = out[1:1+out[0]]
        if k == "rung":
            return [{"Motor": [False,True][v]} for v in values]
        return list(map(signed, values))
    return out[0]


def instructions(expr):
    if isinstance(expr, int):
        yield f"push {expr & MASK}"
        return
    op, *args = expr
    if op == "load":
        yield "lget 0"
        yield f"ld32 {4*args[0]}"
    elif op == "local":
        yield f"lget {args[0]}"
    elif op == "remember":
        yield from instructions(args[0])
        yield from ("dup", "lset 2")
    else:
        for child in args:
            yield from instructions(child)
        yield op


def main_adapter(width, outputs):
    return f"push 0\npush {width*4}\nreq 2\ndrop\npush 0\npush 512\npcall work\npush 200\npush 512\npush {outputs*4}\nresp"


def emit(plan):
    width, outputs = layouts(plan)
    body = [".id 1", ".region 1024", main_adapter(width, len(outputs)), "work: proc 2 0", "lset 1", "lset 0"]
    if plan.kind == "rounded":
        body.extend(textops.rounded(plan.args["digits"],plan.args["scale"]))
    elif plan.kind == "awk":
        body.extend(textops.awk(plan.args))
    elif plan.kind in {"bindings","select","graph-nodes","filter-rows"}:
        body.extend(emit_relational(plan.kind, plan.args))
    elif plan.kind == "decimal-fit":
        body.extend(emit_decimal(plan.args))
    else:
        for i, expr in enumerate(outputs):
            body.extend(["lget 1", *instructions(expr), f"st32 {4*i}"])
    body.append("pret")
    binary = asm.assemble("\n".join(body))
    if refvm.verify(binary) != (0, 0):
        raise ValueError("invalid BLEX mouth")
    return binary, width, len(outputs)


def aot_body(binary, width, outputs):
    """Lower the actual verified BLEX file. Only the fixed request/response adapter is replaced by batched IO."""
    if refvm.verify(binary) != (0, 0):
        raise ValueError("BLEX verification failed")
    program = Blex(binary)
    marker = next(i for i, (_, op, _) in enumerate(program.ins) if op == "PROC")
    adapter = asm.assemble(f".id 1\n.region 1024\n{main_adapter(width,outputs)}\nwork: proc 2 0\nlset 1\nlset 0\npret")
    if (program.ins[:marker+3] != Blex(adapter).ins[:-1] or program.ins[-1][1] != "PRET"
            or program.region != 1024 or program.data or program.rows):
        raise ValueError("unsupported BLEX adapter")
    names = {"ADD":"i32.add", "SUB":"i32.sub", "MUL":"i32.mul", "OR":"i32.or", "AND":"i32.and",
             "DIVU":"i32.div_u", "REMU":"i32.rem_u", "XOR":"i32.xor", "EQ":"i32.eq", "EQZ":"i32.eqz", "LTU":"i32.lt_u"}
    body = program.ins[marker+3:-1]
    highest = max([1]+[args[0] for _,op,args in body if op in {"LGET","LSET"}])
    code = ["(local i32)" for _ in range(highest - 1)]
    if any(op=="DUP" for _,op,_ in body):
        code.append("(local $scratch i32)")
    for _, op, args in body:
        if op in names:
            code.append(names[op])
        elif op in {"LGET","LSET"}:
            code.append(("local.get " if op == "LGET" else "local.set ") + str(args[0]))
        elif op == "PUSH":
            code.append(f"i32.const {args[0]}")
        elif op == "LD8":
            code.append(f"i32.load8_u offset={args[0]}")
        elif op in {"LD32","ST32"}:
            code.append(("i32.load" if op == "LD32" else "i32.store") + f" offset={args[0]}")
        elif op == "DUP":
            code.extend(("local.tee $scratch","local.get $scratch"))
        else:
            raise OutsideABI("opcode " + op)
    return "\n".join(code)
