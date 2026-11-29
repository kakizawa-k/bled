"""Emit the bounded CMake string-variable declaration as a GNU Make variable."""


def emit(plan, target):
    """Keep the variable's exact spelling and its untyped string value."""
    if target != "make" or plan.kind != "variable" or plan.args.keys() != {"key", "n"}:
        return None
    key, value = plan.args["key"], plan.args["n"]
    if key != "WORKERS" or type(value) is not int or not 1 <= value <= 9:
        return None
    return f"{key} := {value}\n"
