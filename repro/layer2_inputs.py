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
        return ["<orders/>", XML], [[[], ["A", "C"]], [[], ["C"]]]
    if kind == "first-text":
        return ["<orders/>", XML], [["", "A"], ["", "C"]]
    raise KeyError(kind)
