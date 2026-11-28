"""Observe declarations using GNU Make expansion in a fresh environment."""
from functools import lru_cache
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2_reference import MissingReference, ReferenceError


_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_PROBE = """\
$(info BLED_BEFORE=$(origin $(BLED_QUERY)))
include variable.mk
$(info BLED_AFTER=$(origin $(BLED_QUERY)))
$(info BLED_VALUE=$(value $(BLED_QUERY)))
.PHONY: bled_probe
bled_probe:
"""


def _make(arguments, directory):
    if under_pressure():
        raise ReferenceError("memory pressure flag is set")
    executable = shutil.which("make")
    if executable is None:
        raise MissingReference("GNU Make")
    # Variables, MAKEFLAGS, GNUMAKEFLAGS and MAKEFILES are all inherited by
    # default. Keep only the system variables needed to launch the executable.
    environment = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT", "COMSPEC", "PATHEXT")
                   if name in os.environ}
    environment["LC_ALL"] = "C"
    result = run_capped([executable, *arguments], 4, 20, cwd=str(directory), env=environment)
    if not result.cap_applied or result.timed_out or result.returncode != 0:
        raise ReferenceError(f"GNU Make exit {result.returncode}: {(result.stderr + result.stdout)[-600:]}")
    return result.stdout


@lru_cache(maxsize=1)
def runtime(target):
    if target != "make":
        raise ValueError(f"unknown variable target: {target}")
    with TemporaryDirectory() as temp:
        output = _make(["--version"], Path(temp))
    name = output.splitlines()[0]
    if not name.startswith("GNU Make "):
        raise ReferenceError(f"expected GNU Make, got {name!r}")
    return name


def _result(output):
    before, after, value = (tuple(line.removeprefix(prefix) for line in output.splitlines() if line.startswith(prefix))
                            for prefix in ("BLED_BEFORE=", "BLED_AFTER=", "BLED_VALUE="))
    if (len(before), len(after), len(value)) != (1, 1, 1):
        raise ReferenceError("expected one before, after and value observation")
    # Some names already belong to Make itself. Only a new file declaration
    # belongs to the generated artifact. A declaration can contain empty text.
    if before != ("undefined",) or (after == ("undefined",) and value == ("",)):
        return None
    if after != ("file",):
        raise ReferenceError(f"unexpected Make variable origin {after[0]!r}")
    return value[0]


def execute(target, text, kind, inputs):
    """Return native Make strings or None for undeclared case-sensitive names."""
    if target != "make" or kind != "variable":
        raise ValueError(f"unsupported variable observation {target}/{kind}")
    guard_input(text, 4096, "Make declaration")
    if len(inputs) > 128 or any(type(x) is not str or not _KEY.fullmatch(x) for x in inputs):
        raise ValueError("expected at most 128 simple Make variable names")
    with TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "variable.mk").write_bytes(text.encode("utf-8"))
        (path / "probe.mk").write_bytes(_PROBE.encode("ascii"))
        args = ["-rRs", "--no-print-directory", "-f", "probe.mk", "bled_probe"]
        return [_result(_make([*args, f"BLED_QUERY={key}"], path)) for key in inputs]


def controls():
    """Distinguish numeric-looking strings, undefined names and defined empty values."""
    unit = ingest.read("cmake", "set(WORKERS 9)")
    declaration = export_unit(unit, "make")
    names = ["WORKERS", "workers", "missing", "MAKEFILE_LIST", "BLED_QUERY"]
    expected = ["9", None, None, None, None]
    if [lower(unit).execute(x) for x in names] != expected:
        raise ValueError("Bled changed the CMake string or its name")
    with TemporaryDirectory() as temp:
        poison = Path(temp) / "inherited.mk"
        poison.write_text("$(error inherited MAKEFILES was read)\n", encoding="ascii")
        environment = {"WORKERS": "wrong value", "workers": "wrong case", "MAKEFILES": str(poison),
                       "MAKEFLAGS": "-e", "GNUMAKEFLAGS": "-e"}
        with patch.dict(os.environ, environment):
            actual = execute("make", declaration, "variable", names)
    if actual != expected or type(actual[0]) is not str:
        raise ValueError("GNU Make lost the string type, case or clean environment")

    for mutation, want in (("WORKERS :=\n", ["", None]), ("workers := 9\n", [None, "9"]), ("", [None, None])):
        if execute("make", mutation, "variable", names[:2]) != want:
            raise ValueError("GNU Make failed to distinguish a changed declaration")
