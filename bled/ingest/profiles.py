"""Layer-one input dialects. Fragment rules consume the entire input."""
TREE = {
    name: name for name in """
    javascript typescript java csharp php ruby go c cpp rust ada swift kotlin
    objc dart pascal apex erlang elixir scala clojure haskell ocaml fortran r julia
    matlab sql sparql cuda glsl hlsl wgsl lua gdscript verilog vhdl bash powershell
    perl make cmake hcl nix html css latex
    """.split()
}
TREE.update(systemverilog="verilog")

# Each start rule accepts a syntax fragment in its stated dialect. Field names
# are grammar roles, so changing an identifier or operand changes the unit.
FRAGMENTS = {
    "opencl": r'''start: kernel
kernel: "__kernel" "void" NAME "(" "__global" "int" "*" NAME ")" "{" store "}"
store: NAME "[" "get_global_id" "(" INT ")" "]" "=" INT ";"''',
    "metal": r'''start: kernel
kernel: "kernel" "void" NAME "(" "device" "int" "*" NAME "," "uint" NAME "[[" "thread_position_in_grid" "]]" ")" "{" store "}"
store: NAME "[" NAME "]" "=" INT ";"''',
    "x86": r'''start: add_immediate
add_immediate: "add" dest "," immediate
dest: /e(ax|bx|cx|dx)/
immediate: INT''',
    "arm": r'''start: add_immediate
add_immediate: "add" dest "," source "," "#" immediate
dest: REG
source: REG
REG: /w([12][0-9]|30|[0-9])/
immediate: INT''',
    "riscv": r'''start: add_immediate
add_immediate: "addi" dest "," source "," immediate
dest: REG
source: REG
REG: /a[0-7]/
immediate: SIGNED_INT''',
    "cobol": r'''start: item | posting
posting: "COMPUTE"i data_name rounding? "=" data_name "*" INT "/" INT "."
rounding: "ROUNDED"i
item: level data_name "PIC"i decimal_picture "."
level: "01"
data_name: /[a-zA-Z][a-zA-Z0-9-]*/
decimal_picture: "9" "(" whole_digits ")" "V"i "9" "(" fractional_digits ")"
whole_digits: INT
fractional_digits: INT''',
    "rpg": r'''start: declaration
declaration: "dcl-s"i NAME packed_type ";"
packed_type: "packed"i "(" precision ":" scale ")"
precision: INT
scale: INT''',
    "pli": r'''start: declaration
declaration: "dcl"i NAME fixed_decimal ";"
fixed_decimal: "fixed"i "decimal"i "(" precision "," scale ")"
precision: INT
scale: INT''',
    "abap": r'''start: check | ledger
ledger: "CLEAR"i NAME "." "LOOP"i "AT"i NAME "INTO"i NAME "WHERE"i NAME "=" CURRENCY "." NAME "=" NAME "+" NAME "-" NAME "." "ENDLOOP"i "."
CURRENCY: /'[A-Z]{3}'/
check: "CHECK"i comparison "."
comparison: NAME ">=" INT''',
    "vba": r'''start: assignment
assignment: NAME "=" comparison
comparison: NAME ">=" INT''',
    "fsharp": r'''start: function
function: "let" NAME NAME "=" comparison
comparison: NAME ">=" INT''',
    "sas": r'''start: data_step
data_step: "data"i NAME ";" "set"i NAME ";" where_clause ";" "run"i ";"
where_clause: "where"i NAME ">=" INT''',
    "wolfram": r'''start: definition
definition: SYMBOL "[" SYMBOL "_" "]" ":=" comparison
comparison: SYMBOL ">=" INT
SYMBOL: /[A-Za-z][A-Za-z0-9]*/''',
    "plsql": r'''start: "BEGIN"i assignment "END"i ";"
assignment: NAME ":=" subtraction ";"
subtraction: NAME "-" INT''',
    "tsql": r'''start: "SET"i variable "=" subtraction ";"
variable: "@" NAME
subtraction: variable "-" INT''',
    "plpgsql": r'''start: "BEGIN"i "RETURN"i subtraction ";" "END"i ";"
subtraction: NAME "-" INT''',
    "dax": r'''start: measure
measure: NAME "=" "IF"i "(" comparison "," INT "," INT ")"
comparison: "[" NAME "]" ">=" INT''',
    "powerquery": r'''start: conditional
conditional: "if" comparison "then" INT "else" INT
comparison: NAME ">=" INT''',
    "cypher": r'''start: "MATCH" "(" NAME ":" NAME ")" where_clause "RETURN" NAME
where_clause: "WHERE" property ">=" INT
property: NAME "." NAME''',
    "verilogams": r'''start: "analog" contribution
contribution: access "<+" product ";"
access: "I" "(" NAME "," NAME ")"
product: INT "*" "V" "(" NAME "," NAME ")"''',
    "st": r'''start: assignment
assignment: NAME ":=" comparison ";"
comparison: NAME ">=" INT''',
    "gcode": r'''start: linear_move
linear_move: "G1" x_axis feed_rate
x_axis: "X" SIGNED_NUMBER
feed_rate: "F" INT''',
    "modelica": r'''start: equation_section
equation_section: "equation" derivative "=" product ";"
derivative: "der" "(" NAME ")"
product: INT "*" NAME''',
    "awk": r'''start: rule
rule: comparison "{" "print" field "}"
comparison: field ">=" INT
field: "$" INT''',
    "xpath": r'''start: path
path: "/" NAME "/" NAME "[" predicate "]"
predicate: "@" NAME ">=" INT''',
    "xquery": r'''start: flwor
flwor: "for" variable "in" "/" NAME "/" NAME "where" comparison "return" variable
variable: "$" NAME
comparison: variable "/" "@" NAME ">=" INT''',
    "tla": r'''start: definition
definition: NAME "(" NAME ")" "==" comparison
comparison: NAME ">=" INT''',
    "alloy": r'''start: predicate
predicate: "pred" NAME "[" NAME ":" "Int" "]" "{" comparison "}"
comparison: NAME ">=" INT''',
    "prolog": r'''start: clause
clause: ATOM "(" VAR ")" ":-" comparison "."
comparison: VAR ">=" INT
ATOM: /[a-z][a-zA-Z0-9_]*/
VAR: /[A-Z][a-zA-Z0-9_]*/''',
    "lean": r'''start: definition
definition: "def" NAME "(" NAME ":" "Nat" ")" ":" "Prop" ":=" comparison
comparison: NAME ">=" INT''',
    "openqasm": r'''start: "OPENQASM" "3.0" ";" declaration measure
declaration: "qubit" "[" width "]" NAME ";"
width: INT
measure: "measure" NAME "[" INT "]" ";"''',
}
COMMON = """
%import common.CNAME -> NAME
%import common.INT
%import common.SIGNED_INT
%import common.SIGNED_NUMBER
%import common.WS
%ignore WS
"""
