"""Layer-one input dialects. Fragment rules consume the entire input."""
from .kernel_flag_inputs import OPENCL_FLAG, METAL_FLAG
from .sas_net_input import NET_STEP_GRAMMAR
from .gcode_flag import GRAMMAR as GCODE_FLAG_GRAMMAR
from .analog_comparison import GRAMMAR as ANALOG_COMPARISON_GRAMMAR
from .gpu_inputs import METAL_SUBTRACTION_GRAMMAR
from .modelica_inputs import CONDUCTANCE_GRAMMAR
from .isa_inputs import SUBTRACTION_GRAMMAR
from .isa_comparison_inputs import COMPARISON_GRAMMAR
from .compute_inputs import OPENCL_SUBTRACTION_GRAMMAR
from .xml_amount_inputs import SUBTRACTION_GRAMMAR as XML_SUBTRACTION_GRAMMAR
from .shell_predicate_inputs import AWK_PREDICATE_GRAMMAR
from .query_comparison_inputs import PREDICATE_GRAMMAR as QUERY_PREDICATE_GRAMMAR
from .openqasm_comparison import PREDICATE_GRAMMAR as QASM_PREDICATE_GRAMMAR
from .native_comparison_inputs import FRAGMENTS as NATIVE_PREDICATE_GRAMMAR
from .numeric_comparison_inputs import COBOL_GRAMMAR, MODELICA_GRAMMAR
from .vendor_net_inputs import RPG_GRAMMAR, PLI_GRAMMAR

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
    "opencl": r'''start: kernel | signed_subtract_kernel
kernel: "__kernel" "void" NAME "(" "__global" "int" "*" NAME ")" "{" store "}"
store: NAME "[" "get_global_id" "(" INT ")" "]" "=" INT ";"''' + OPENCL_SUBTRACTION_GRAMMAR + OPENCL_FLAG,
    "metal": r'''start: kernel
kernel: "kernel" "void" NAME "(" "device" "int" "*" NAME "," "uint" NAME "[[" "thread_position_in_grid" "]]" ")" "{" (store | signed_subtract | flag_kernel) "}"
store: NAME "[" NAME "]" "=" INT ";"''' + METAL_SUBTRACTION_GRAMMAR + METAL_FLAG,
    "x86": r'''start: add_immediate | sub_immediate | comparison
add_immediate: "add" dest "," immediate
dest: /e(ax|bx|cx|dx)/
immediate: INT''' + SUBTRACTION_GRAMMAR["x86"] + COMPARISON_GRAMMAR["x86"],
    "arm": r'''start: add_immediate | sub_immediate | comparison
add_immediate: "add" dest "," source "," "#" immediate
dest: REG
source: REG
REG: /w([12][0-9]|30|[0-9])/
immediate: INT''' + SUBTRACTION_GRAMMAR["arm"] + COMPARISON_GRAMMAR["arm"],
    "riscv": r'''start: add_immediate | comparison
add_immediate: "addi" dest "," source "," immediate
dest: REG
source: REG
REG: /a[0-7]/
immediate: SIGNED_INT''' + COMPARISON_GRAMMAR["riscv"],
    "cobol": r'''start: item | posting | deduction | amount_threshold
posting: "COMPUTE"i data_name rounding? "=" data_name "*" INT "/" INT "."
rounding: "ROUNDED"i
item: level data_name "PIC"i decimal_picture "."
level: "01"
data_name: /[a-zA-Z][a-zA-Z0-9-]*/
decimal_picture: "9" "(" whole_digits ")" "V"i "9" "(" fractional_digits ")"
whole_digits: INT
fractional_digits: INT
deduction: wide_item wide_item net_compute
wide_item: level data_name "USAGE"i "BINARY-DOUBLE"i "SIGNED"i "."
net_compute: "COMPUTE"i data_name "=" data_name "-" INT "."''' + COBOL_GRAMMAR,
    "rpg": r'''start: declaration | net_procedure
declaration: "dcl-s"i NAME packed_type ";"
packed_type: "packed"i "(" precision ":" scale ")"
precision: INT
scale: INT''' + RPG_GRAMMAR,
    "pli": r'''start: declaration | net_procedure
declaration: "dcl"i NAME fixed_decimal ";"
fixed_decimal: "fixed"i "decimal"i "(" precision "," scale ")"
precision: INT
scale: INT''' + PLI_GRAMMAR,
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
    "sas": r'''start: data_step | net_amount_step
data_step: "data"i NAME ";" "set"i NAME ";" where_clause ";" "run"i ";"
where_clause: "where"i NAME ">=" INT''' + NET_STEP_GRAMMAR,
    "wolfram": r'''start: definition
definition: SYMBOL "[" SYMBOL "_" "]" ":=" comparison
comparison: SYMBOL ">=" INT
SYMBOL: /[A-Za-z][A-Za-z0-9]*/''',
    "plsql": r'''start: "BEGIN"i assignment "END"i ";" | amount_eligible
assignment: NAME ":=" subtraction ";"
subtraction: NAME "-" INT''' + NATIVE_PREDICATE_GRAMMAR["plsql"],
    "tsql": r'''start: "SET"i variable "=" subtraction ";" | amount_eligible
variable: "@" NAME
subtraction: variable "-" INT''' + NATIVE_PREDICATE_GRAMMAR["tsql"],
    "plpgsql": r'''start: "BEGIN"i "RETURN"i (subtraction | amount_eligible) ";" "END"i ";"
subtraction: NAME "-" INT''' + NATIVE_PREDICATE_GRAMMAR["plpgsql"],
    "dax": r'''start: measure | amount_eligible
measure: NAME "=" "IF"i "(" comparison "," INT "," INT ")"
comparison: "[" NAME "]" ">=" INT''' + NATIVE_PREDICATE_GRAMMAR["dax"],
    "powerquery": r'''start: conditional | amount_eligible
conditional: "if" comparison "then" INT "else" INT
comparison: NAME ">=" INT''' + NATIVE_PREDICATE_GRAMMAR["powerquery"],
    "cypher": r'''start: "MATCH" "(" NAME ":" NAME ")" where_clause "RETURN" NAME
     | scalar_subtract | amount_eligible
scalar_subtract: "RETURN" "$" NAME ("-"|"+") INT "AS" NAME
where_clause: "WHERE" property ">=" INT
property: NAME "." NAME''' + NATIVE_PREDICATE_GRAMMAR["cypher"],
    "verilogams": r'''start: "analog" (contribution | flag_contribution)
contribution: access "<+" product ";"
access: "I" "(" NAME "," NAME ")"
product: INT "*" "V" "(" NAME "," NAME ")"''' + ANALOG_COMPARISON_GRAMMAR,
    "st": r'''start: assignment
assignment: NAME ":=" comparison ";"
comparison: NAME ">=" INT''',
    "gcode": r'''start: linear_move | incremental_mode | incremental_block | flag_assignment
linear_move: "G1" x_axis feed_rate
x_axis: "X" SIGNED_NUMBER
feed_rate: "F" INT
incremental_mode: "G91"
incremental_block: incremental_mode linear_move''' + GCODE_FLAG_GRAMMAR,
    "modelica": r'''start: equation_section | static_conductance | limit_function
equation_section: "equation" derivative "=" product ";"
derivative: "der" "(" NAME ")"
product: INT "*" NAME''' + CONDUCTANCE_GRAMMAR + MODELICA_GRAMMAR,
    "awk": r'''start: rule | signed_predicate
rule: comparison "{" "print" field "}"
comparison: field ">=" INT
field: "$" INT''' + AWK_PREDICATE_GRAMMAR,
    "xpath": r'''start: path | gross_subtract | amount_eligible
path: "/" NAME "/" NAME "[" predicate "]"
predicate: "@" NAME ">=" INT''' + XML_SUBTRACTION_GRAMMAR["xpath"] + QUERY_PREDICATE_GRAMMAR["xpath"],
    "xquery": r'''start: flwor | gross_subtract | amount_eligible
flwor: "for" variable "in" "/" NAME "/" NAME "where" comparison "return" variable
variable: "$" NAME
comparison: variable "/" "@" NAME ">=" INT''' + XML_SUBTRACTION_GRAMMAR["xquery"] + QUERY_PREDICATE_GRAMMAR["xquery"],
    "tla": r'''start: definition
definition: NAME "(" NAME ")" "==" comparison
comparison: NAME ">=" INT''',
    "alloy": r'''start: predicate | scalar_predicate
predicate: "pred" NAME "[" NAME ":" "Int" "]" "{" comparison "}"
comparison: NAME ">=" INT
scalar_predicate: "pred" NAME "[" NAME ":" "Int" "]" "{" INT "<=" NAME "}"''',
    "prolog": r'''start: clause
clause: ATOM "(" VAR ")" ":-" comparison "."
comparison: VAR ">=" INT
ATOM: /[a-z][a-zA-Z0-9_]*/
VAR: /[A-Z][a-zA-Z0-9_]*/''',
    "lean": r'''start: definition
definition: "def" NAME "(" NAME ":" "Nat" ")" ":" "Prop" ":=" comparison
comparison: NAME ">=" INT''',
    "openqasm": r'''start: "OPENQASM" "3.0" ";" (declaration measure | amount_eligibility)
declaration: "qubit" "[" width "]" NAME ";"
width: INT
measure: "measure" NAME "[" INT "]" ";"''' + QASM_PREDICATE_GRAMMAR,
}
COMMON = """
%import common.CNAME -> NAME
%import common.INT
%import common.SIGNED_INT
%import common.SIGNED_NUMBER
%import common.WS
%ignore WS
"""
