"""Headless wrapper around the pinned Beremiz PLCopen import and ST generator."""

import builtins
import gettext
import os
from pathlib import Path
import sys

builtins._ = gettext.gettext
sys.path.insert(0, os.environ["BLED_BEREMIZ"])
from PLCControler import PLCControler

controller = PLCControler()
error = controller.OpenXMLFile(str(Path("rung.xml").resolve()))
if error:
    if "formalParameter" in str(error) and "required" in str(error):
        print("PLCOPEN_MISSING_FORMAL_PARAMETER")
        sys.exit(3)
    raise ValueError(error)
program, errors, _ = controller.GenerateProgram(noconfig=True)
if errors:
    raise ValueError(str(errors))
Path("fee.st").write_text(program, encoding="utf-8")
