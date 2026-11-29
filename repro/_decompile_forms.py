"""The fixed 64 fixtures used by decompile_forms.py. Each expected value is a JSON value."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    code: str
    expected: object
    proc: str = ""


def expr(name, expression, expected):
    return Case(name, "value = " + expression, expected)


CASES = (
    expr("const.none", "None", None),
    expr("const.bool", "False", False),
    expr("const.int", "17", 17),
    expr("const.text", "'notes'", "notes"),
    expr("const.float", "1.5", 1.5),
    expr("const.list", "flow.c([3, 1])", [3, 1]),
    Case("local", "x = 11\nvalue = x", 11),
    expr("attribute", "user.tenant_id", "t1"),
    expr("subscript", "['a', 'b'][1]", "b"),
    expr("list", "[2, 'x']", [2, "x"]),
    expr("dict", "{'n': 4}", {"n": 4}),
    Case("setitem", "value = {'n': 1}\nvalue['n'] = 3", {"n": 3}),
    expr("cmp.eq", "2 == 2", True),
    expr("cmp.ne", "2 != 2", False),
    expr("cmp.lt", "3 < 2", False),
    expr("cmp.le", "3 <= 3", True),
    expr("cmp.gt", "3 > 2", True),
    expr("cmp.ge", "2 >= 3", False),
    expr("cmp.in", "'a' in ['b', 'a']", True),
    expr("cmp.not_in", "'a' not in ['a']", False),
    expr("identity.none", "user is None", False),
    expr("identity.not_none", "user is not None", True),
    Case("identity.object", "xs = [1]\nvalue = xs is xs", True),
    Case("identity.not_object", "xs = [1]\nys = [1]\nvalue = xs is not ys", True),
    expr("bool.and", "'left' and 'right'", "right"),
    expr("bool.or", "'' or 'right'", "right"),
    expr("bool.not", "not (3 == 3)", False),
    expr("conditional", "'yes' if 1 < 3 else 'no'", "yes"),
    Case("if.truthy", "if [1]:\n    value = 'yes'\nelse:\n    value = 'no'", "yes"),
    Case("if.compare", "if 3 < 2:\n    value = 'yes'\nelse:\n    value = 'no'", "no"),
    expr("method.lower", "'Ab'.lower()", "ab"),
    expr("method.strip", "' ab '.strip()", "ab"),
    expr("method.split", "'a:b'.split(':')", ["a", "b"]),
    expr("method.replace", "'aba'.replace('a', 'x')", "xbx"),
    expr("method.startswith", "'abc'.startswith('ab')", True),
    expr("method.endswith", "'abc'.endswith('bc')", True),
    expr("method.count", "'ababa'.count('a')", 3),
    expr("method.removesuffix", "'abc'.removesuffix('bc')", "a"),
    expr("method.get", "{'a': 4}.get('a')", 4),
    # Convert the view to a JSON value, outside a for-loop.
    expr("method.items_value", "list({'a': 4}.items())", [["a", 4]]),
    Case("method.pop", "xs = [2, 7]\nlast = xs.pop()\nvalue = [last, xs]", [7, [2]]),
    Case("method.clear", "xs = [2]\nr = xs.clear()\nvalue = [xs, r]", [[], None]),
    Case("method.setdefault", "d = {'a': 4}\nx = d.setdefault('b', 7)\nvalue = [x, d]", [7, {"a": 4, "b": 7}]),
    Case("method.append", "xs = [2]\nr = xs.append(7)\nvalue = [xs, r]", [[2, 7], None]),
    expr("builtin.len", "len(['a', 'b'])", 2),
    expr("builtin.int", "int('17')", 17),
    expr("builtin.bool", "bool('')", False),
    expr("builtin.sorted", "sorted([3, 1, 2])", [1, 2, 3]),
    expr("builtin.sum", "sum([2, 5])", 7),
    expr("builtin.sum_start", "sum([2, 5], 4)", 11),
    Case("for.name", "value = 0\nfor x in [2, 7]:\n    value = x", 7),
    Case("for.items", "value = []\nfor pair in {'a': 3}.items():\n    value = [pair[0], pair[1]]", ["a", 3]),
    Case("for.unpack", "value = 0\nfor a, b in [[2, 7]]:\n    value = b", 7),
    Case("try.except", "try:\n    value = {'a': 3}['missing']\nexcept (KeyError,):\n    value = 'caught'", "caught"),
    Case("main.return", "return {'items': [rows, 7]}", 7),
    Case("proc.call", "value = fns.echo('ok')", "ok", "def echo(x):\n    return x"),
    Case("proc.return_bare", "value = fns.empty()", None, "def empty():\n    return"),
    Case("commit", "flow.commit()\nvalue = 'after'", "after"),
    expr("ctx", "flow.ctx().tenant_id", "t1"),
    expr("rows", "db.rows('list_notes', [user.tenant_id], ['text', 'text'])", [{"id": "1", "title": "fixture"}]),
    expr("builtin.min", "min([7, 2])", 2),
    expr("builtin.max", "max([2, 7])", 7),
    expr("builtin.abs", "abs(flow.c(-3))", 3),
    expr("builtin.all", "all([True, False])", False),
)
