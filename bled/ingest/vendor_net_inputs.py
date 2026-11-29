"""Bounded free-form ILE RPG and Enterprise PL/I procedures deducting a fee."""

TARGETS = ("rpg", "pli")

# The fully free RPG directive starts in column one and occupies its own line.
RPG_GRAMMAR = r'''
net_procedure: FREE_DIRECTIVE "ctl-opt"i "nomain"i ";" procedure_header procedure_interface net_return "end-proc"i ";"
FREE_DIRECTIVE: /(?i:\A\*\*free)(?=[ \t]*\r?\n)/
procedure_header: "dcl-proc"i NAME "export"i ";"
procedure_interface: "dcl-pi"i "*n"i signed_integer ";" NAME signed_integer "value"i ";" "end-pi"i ";"
signed_integer: "int"i "(" INT ")"
net_return: "return"i NAME "-" fee ";"
fee: INT
'''

PLI_GRAMMAR = r'''
net_procedure: procedure_header parameter_declaration net_return "end"i NAME ";"
procedure_header: NAME ":" "procedure"i "(" NAME ")" "returns"i "(" signed_integer ")" ";"
parameter_declaration: "dcl"i NAME signed_integer ";"
signed_integer: "fixed"i "binary"i "(" INT ")"
net_return: "return"i "(" NAME "-" fee ")" ";"
fee: INT
'''

_SOURCES = {
    "rpg": """\
**free
ctl-opt nomain;
dcl-proc NetCents export;
  dcl-pi *n int(10);
    amount int(10) value;
  end-pi;
  return amount - ~;
end-proc;
""",
    "pli": """\
 NetCents: procedure(amount) returns(fixed binary(31));
   dcl amount fixed binary(31);
   return (amount - ~);
 end NetCents;
""",
}


def source(language, fee):
    if language not in TARGETS or type(fee) is not int or not 1 <= fee <= 9:
        raise ValueError("expected an RPG or PL/I deduction of 1 to 9 cents")
    return _SOURCES[language].replace("~", str(fee))


def operands(language, tree):
    if language not in TARGETS:
        return None
    from .collection_profiles import _capture

    # Keep both integer widths, the parameter binding and the return operation.
    # Only the fee in the checked procedure can vary.
    fee = _capture(language, "9", source(language, 9), tree)
    if fee is not None and len(fee) == 1 and fee in "123456789":
        return "subtract", {"n": int(fee)}
    return None
