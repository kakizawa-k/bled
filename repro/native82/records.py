"""BLEX instructions for bounded relations and signed decimal text; no oracle data is embedded."""
def emit_relational(k, a):
    from .bridge import LANES, choose, instructions, threshold, word
    # record = row count then (one ASCII identifier, amount present, signed amount) triples.
    # Locals 4..11 hold sortable keys, 3 holds the number retained.
    body = ["push 0", "lset 3"]
    def expr(e):
        body.extend(instructions(e))
    for i in range(LANES):
        if k == "bindings":
            from .bridge import text_words
            base = 1 + 7*i
            ident, amount = word(base), word(base+6)
            present = 1
            for j,v in enumerate(text_words("urn:amount")):
                present = ("and",present,("eq",word(base+1+j),v))
            duplicate = 0
            for j in range(i):
                prior = 1+7*j
                match = ("and",("eq",word(prior),ident),("eq",word(prior+6),amount))
                duplicate = ("or",duplicate,("and",("local",12+j),match))
            present = ("and",present,("eqz",duplicate))
        else:
            ident, present, amount = [word(1+3*i+j) for j in range(3)]
        eligible = ("and", ("ltu", i, word(0)), ("and", present, threshold(amount, a, signed=True)))
        expr(eligible)
        body.append("lset 2")
        if k == "bindings":
            body.extend(["lget 2",f"lset {12+i}"])
        if k == "filter-rows":
            for j, val in enumerate((ident, amount)):
                expr(("add", ("local",1), ("mul", ("local",3), 8)))
                expr(val)
                body.append(f"st32 {4+4*j}")
        else:
            expr(choose(("local",2), ident, 256))
            body.append(f"lset {4+i}")
        expr(("add", ("local",3), ("local",2)))
        body.append("lset 3")
    if k != "filter-rows":
        # Inactive rows sort after every valid key. Keep duplicate matches.
        for end in range(LANES-1,0,-1):
            for i in range(end):
                left, right = ("local",4+i), ("local",5+i)
                expr(("ltu",right,left))
                body.append("lset 2")
                expr(choose(("local",2),left,right))
                expr(choose(("local",2),right,left))
                body.extend([f"lset {4+i}",f"lset {5+i}"])
        for i in range(LANES):
            body.extend(["lget 1", f"lget {4+i}", f"st32 {4+4*i}"])
    body.extend(["lget 1","lget 3","st32 0"])
    return body


def emit_decimal(a):
    from .bridge import instructions
    # Raw ASCII input, padded with zero. Keep counts instead of accumulating
    # the decimal as an i32, so an oversized integer cannot wrap into range.
    body = []
    dec, integer_digits, fraction_digits, nonzero_tail = [("local",i) for i in range(4,8)]
    ch, digit, nonzero = [("local",i) for i in (2,3,8)]
    def assign(i, e):
        body.extend(instructions(e))
        body.append(f"lset {i}")
    for i in range(26):
        body.extend(["lget 0",f"ld8 {i}","lset 2"])
        assign(3, ("and", ("ltu",47,ch), ("ltu",ch,58)))
        assign(8, ("and",digit,("ltu",48,ch)))
        significant = ("or", nonzero, ("ltu",0,integer_digits))
        assign(5, ("add",integer_digits,("and",("eqz",dec),("and",digit,significant))))
        assign(6, ("add",fraction_digits,("and",dec,digit)))
        assign(7, ("or",nonzero_tail,("and",nonzero,("ltu",a["scale"],fraction_digits))))
        assign(4, ("or",dec,("eq",ch,46)))
    body.append("lget 1")
    body.extend(instructions(("eqz",("or",nonzero_tail,("ltu",a["digits"]-a["scale"],integer_digits)))))
    body.append("st32 0")
    return body
