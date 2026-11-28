"""Native byte-level operations on the two bounded text formats."""
def rounded(digits, scale):
    from . import bridge
    if not 1 <= digits <= 8 or scale != 2:
        raise bridge.OutsideABI("unsigned fixed point, scale 2, at most 8 whole digits")
    code = []
    def assign(i, e):
        code.extend(bridge.instructions(e))
        code.append(f"lset {i}")
    def local(i):
        return ("local",i)
    ch, digit, decimal, whole, frac, place, up, value = map(local, range(2,10))
    cap = 10**digits
    for i in range(20):
        code.extend(["lget 0",f"ld8 {i}","lset 2"])
        assign(3, ("and",("ltu",47,ch),("ltu",ch,58)))
        assign(9, ("sub",ch,48))
        append = ("and",digit,("and",("eqz",decimal),("ltu",whole,cap)))
        assign(5,bridge.choose(append,("add",("mul",whole,10),value),whole))
        assign(7,("add",place,("and",digit,decimal)))
        fraction = ("and",digit,decimal)
        weight = ("add",("mul",10,("eq",place,1)),("eq",place,2))
        assign(6,("add",frac,("mul",fraction,("mul",weight,value))))
        assign(8,("or",up,("and",fraction,("and",("eq",place,3),("ltu",4,value)))))
        assign(4,("or",decimal,("eq",ch,46)))
    assign(6,("add",frac,up))
    assign(5,("add",whole,("eq",frac,100)))
    assign(6,("remu",frac,100))
    cursor, overflow = local(10), local(11)
    assign(11,("eqz",("ltu",whole,cap)))
    def write(ch):
        code.extend(bridge.instructions(("add",local(1),("mul",cursor,4))))
        code.extend(bridge.instructions(ch))
        code.append("st32 4")
    for p in reversed(range(digits)):
        assign(9,("remu",("divu",whole,10**p),10))
        write(("add",48,value))
        include = 1 if p==0 else ("or",("ltu",0,cursor),("ltu",0,value))
        assign(10,("add",cursor,include))
    for char in [46,("add",48,("divu",frac,10)),("add",48,("remu",frac,10))]:
        write(char)
        assign(10,("add",cursor,1))
    code.append("lget 1")
    code.extend(bridge.instructions(bridge.choose(overflow,8,cursor)))
    code.append("st32 0")
    for i,ch in enumerate(b"overflow"):
        code.extend(["lget 1","lget 1",f"ld32 {4+4*i}","lset 2"])
        code.extend(bridge.instructions(bridge.choose(overflow,ch,local(2))))
        code.append(f"st32 {4+4*i}")
    return code


def awk(a):
    from . import bridge
    if (a["fieldno"],a["printno"]) != (2,1):
        raise bridge.OutsideABI("AWK second numeric field and first text field")
    code = ["push 0","lset 3"]
    def assign(i,e):
        code.extend(bridge.instructions(e))
        code.append(f"lset {i}")
    ch, cursor, ident, number, negative, digit = [("local",i) for i in range(2,8)]
    for i in range(bridge.LANES):
        code.extend(["push 0","lset 4","push 0","lset 5","push 0","lset 6"])
        for j in range(16):
            code.extend(["lget 0",f"ld8 {4+16*i+j}","lset 2"])
            assign(7,("and",("ltu",47,ch),("ltu",ch,58)))
            assign(4,bridge.choose(("ltu",64,ch),ch,ident))
            assign(5,bridge.choose(digit,("add",("mul",number,10),("sub",ch,48)),number))
            assign(6,("or",negative,("eq",ch,45)))
        signed_value = bridge.choose(negative,("sub",0,number),number)
        selected = ("and",("ltu",i,bridge.word(0)),bridge.threshold(signed_value,a,signed=True))
        code.extend(bridge.instructions(("add",("local",1),("mul",cursor,4))))
        code.extend(["lget 4","st32 4"])
        assign(3,("add",cursor,selected))
    return code + ["lget 1","lget 3","st32 0"]
