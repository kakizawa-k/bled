"""A bounded, signed two-terminal static conductance in Modelica."""
import re


LANGUAGE = "modelica"
TARGETS = (LANGUAGE,)
_MARKER = 4

# Append these productions after the original Modelica fragment rules so the
# existing derivative profile's token names and serialized units stay stable.
CONDUCTANCE_GRAMMAR = r'''
static_conductance: "model" NAME pin_decl pin_pair gain_decl real_decl "equation" differential current_law current_balance "end" NAME ";"
pin_decl: "connector" NAME real_decl "flow" real_decl "end" NAME ";"
pin_pair: NAME NAME "," NAME ";"
real_decl: "Real" NAME unit_annotation ";"
gain_decl: "constant" "Real" NAME unit_annotation "=" SIGNED_NUMBER ";"
unit_annotation: "(" "unit" "=" CONDUCTANCE_UNIT ")"
terminal: NAME "." NAME
differential: NAME "=" terminal ("-"|"+") terminal ";"
current_law: terminal "=" NAME "*" NAME ";"
current_balance: terminal ("+"|"-") terminal "=" SIGNED_NUMBER ";"
CONDUCTANCE_UNIT: /"(?:V|A|S)"/
'''

_SOURCE = """\
model BledConductance
  connector Pin
    Real v(unit="V");
    flow Real i(unit="A");
  end Pin;
  Pin p, n;
  constant Real conductance(unit="S") = ~.0;
  Real v_drop(unit="V");
equation
  v_drop = p.v - n.v;
  p.i = conductance * v_drop;
  p.i + n.i = 0.0;
end BledConductance;
"""


def source(language, gain):
    """Return the complete Modelica component with an integral gain in siemens."""
    if language != LANGUAGE or type(gain) is not int or not 1 <= gain <= 9:
        raise ValueError("expected the Modelica conductance fixture and an integer gain from 1 to 9")
    return _SOURCE.replace("~", str(gain))


def operands(language, tree):
    """Keep the gain only after checking the terminals, units, polarity and KCL."""
    if language != LANGUAGE:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, f"{_MARKER}.0", source(language, _MARKER), tree)
    if literal is None:
        return None
    match = re.fullmatch(r"([1-9])\.0", literal)
    return ("current", {"n": int(match[1])}) if match else None
