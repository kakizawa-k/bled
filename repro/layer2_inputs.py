"""Public inputs and expected observations, independent of Bled's lowering and the reference runners."""
AMOUNTS = [0, 6, 7, 8, 9, 2147483647]
DECIMALS = ["0", "0.004", "0.005", "12.345", "9999999.994", "9999999.995",
            "10000000.00", "99999999.995"]
ORDERS = [{"id": name, "amount": value} for name, value in
          [("A", 7), ("D", 6), ("B", 8), ("A", 7), ("E", 9), ("Z", None)]]
XML = '<orders><order amount="7">A</order><order>B</order><other amount="9">X</other><order amount="8">C</order></orders>'
WAVE = [dict(clk=clk, d=d, alt=alt) for clk, d, alt in
        [(1, 0, 1), (1, 1, 0), (0, 1, 1), (1, 1, 0), (0, 0, 1), (1, 0, 0)]]


def vectors(kind):
    if kind == "decimal-fit":
        return ["0","-99999.99","100000.00","999999.99","1000000","0.001"], [
            [True,True,False,False,False,False], [True,True,True,True,False,False]]
    if kind == "rung":
        return [[{"Start":False,"Enable":True},{"Start":True,"Enable":False},{"Start":True,"Enable":True}]], [
            [[{"Motor":False},{"Motor":True},{"Motor":True}]], [[{"Motor":True},{"Motor":False},{"Motor":True}]]]
    if kind == "lookup":
        return ["WORKERS", "workers", "missing"], [["7", None, None], ["8", None, None]]
    if kind == "lookup-lower":
        return ["WORKERS", "workers", "missing"], [[None, "7", None], [None, "8", None]]
    if kind == "bounded-predicate":
        return [-16, 6, 7, 8, 15], [[False,False,True,True,True], [False,False,False,True,True]]
    if kind == "fee":
        return [0,6,7,8,9], [[6,6,0,0,0], [6,6,6,0,0]]
    if kind in ("graph-nodes", "filter-rows"):
        rows = [{"id":"D","amount":6}, {"id":"A","amount":7}, {"id":"C","amount":8}, {"id":"B","amount":None}]
        expected = [[[], ["A","C"]], [[], ["C"]]] if kind == "graph-nodes" else [[[], [rows[1], rows[2]]], [[], [rows[2]]]]
        return [[], rows], expected
    if kind in ("current", "derivative"):
        return [-2,0,3], [[-14,0,21],[-16,0,24]]
    if kind in ("block-store","grid-store"):
        data = [dict(buffer=[1,2,3,4],lanes=1,groups=1), dict(buffer=[9,3,-1,4,2],lanes=2,groups=2)]
        if kind == "block-store":
            data[1]["groups"] = 1
            return data, [[[7,2,3,4],[7,7,-1,4,2]], [[8,2,3,4],[8,8,-1,4,2]]]
        return data, [[[7,2,3,4],[7,7,7,7,2]], [[8,2,3,4],[8,8,8,8,2]]]
    if kind == "position":
        return [1,2], [[[[7.0]*4], [[7.0]*4,[7.0]*4]], [[[8.0]*4], [[8.0]*4,[8.0]*4]]]
    if kind == "pixel":
        p, q = [7.0,0.0,0.0,1.0], [8.0,0.0,0.0,1.0]
        return [1,2], [[[p],[p,p]], [[q],[q,q]]]
    if kind == "invocations":
        return [0,1,3], [[0,7,21],[0,8,24]]
    if kind == "quantum":
        return [6,7,8], [[[0,0], [0,"out-of-range"], [0,"out-of-range"]], [[0,0], [0,0], [0,"out-of-range"]]]
    if kind == "subtract":
        return [-1,0,6,7,8], [[-8,-7,-1,0,1], [-9,-8,-2,-1,0]]
    if kind == "counter":
        return [-8,-1,0,1], [[-1,6,7,8], [0,7,8,9]]
    if kind == "move":
        return [dict(mode="G90", x=5, y=-2), dict(mode="G91", x=-7, y=3)], [
            [[7,-2,120], [0,3,120]], [[8,-2,120], [1,3,120]]]
    if kind == "bindings":
        return [[], [["urn:a","urn:amount",7], ["urn:a","urn:amount",8], ["urn:b","urn:amount",6],
                     ["urn:c","urn:other",9], ["urn:a","urn:amount",8]]], [
                     [[], ["urn:a","urn:a"]], [[], ["urn:a"]]]
    if kind == "store":
        return [dict(buffer=[1,-1,0,4], offset=0, count=1), dict(buffer=[-3,1,2,4], offset=1, count=3)], [
            [[7,-1,0,4], [-3,7,7,7]], [[8,-1,0,4], [-3,8,8,8]]]
    if kind == "cell":
        return [[0,0],[0,1],[1,0]], [[[7,"Total"],None,None], [[8,"Total"],None,None]]
    if kind == "margin":
        return [dict(classes=[],base=2), dict(classes=["fee","big"],base=2),
                dict(classes=["fee"],base=2,inline=11)], [[2,7,11],[2,8,11]]
    if kind == "add32":
        words = [0, 1, 2**32-9, 2**32-8, 2**32-7, 2**32-1]
        return [dict(eax=x, w1=x, a1=x) for x in words], [[7,8,4294967294,4294967295,0,6], [8,9,4294967295,0,1,7]]
    if kind == "outdated":
        return [{"input": 1, "source": 1}, {"build": 2, "input": 2, "source": 2},
                {"build": 2, "input": 3, "source": 1}, {"build": 2, "input": 1, "source": 3}], [
                [True, False, True, False], [True, False, False, True]]
    if kind == "predicate":
        return AMOUNTS, [[False, False, True, True, True, True], [False, False, False, True, True, True]]
    if kind == "echo-if":
        return AMOUNTS, [[[], [], ["free"], ["free"], ["free"], ["free"]],
                         [[], [], [], ["free"], ["free"], ["free"]]]
    if kind == "select":
        return [{"orders": []}, {"orders": ORDERS}], [[[], ["A", "A", "B", "E"]], [[], ["B", "E"]]]
    if kind == "awk":
        return [[], ["D 6", "A 7", "B 8", "A 7"]], [[[], ["A", "B", "A"]], [[], ["B"]]]
    if kind == "rounded":
        return DECIMALS, [["0.00", "0.00", "0.01", "12.35", "9999999.99", "overflow", "overflow", "overflow"],
                          ["0.00", "0.00", "0.01", "12.35", "9999999.99", "10000000.00", "10000000.00", "overflow"]]
    if kind == "edge":
        return [WAVE], [[[0, 0, 0, 1, 1, 0]], [[1, 1, 1, 0, 0, 0]]]
    if kind == "nodes":
        return ["<orders/>", XML, "<orders><order amount='8'> A &amp; B </order></orders>"], [
            [[], ["A", "C"], [" A & B "]], [[], ["C"], [" A & B "]]]
    if kind == "first-text":
        return ["<orders/>", XML, "<orders><order amount='8'> A &amp; B </order></orders>"], [
            ["", "A", " A & B "], ["", "C", " A & B "]]
    raise KeyError(kind)
