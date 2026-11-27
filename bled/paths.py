# -*- coding: utf-8 -*-
"""paths.py -- where the samples (examples/notes, examples/tickets) are, in a source tree and in an installed package.
Search order: the directory named by the environment variable BLED_EXAMPLES, then the copy inside the package (bled/data/examples,
written when the wheel is built), then examples/ next to the package in a source tree. Nothing is searched anywhere else."""
from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent


class ExamplesNotFound(FileNotFoundError):
    """the sample is not on this machine; the message says why and how to get it"""


def _roots():
    env = os.environ.get("BLED_EXAMPLES", "").strip()
    if env:
        yield Path(env)
    yield HERE / "data" / "examples"
    yield HERE.parent / "examples"


def examples_dir(name="notes"):
    """the directory of one sample, or ExamplesNotFound"""
    tried = []
    for r in _roots():
        if (r / name).is_dir():
            return r / name
        tried.append(str(r / name))
    raise ExamplesNotFound(
        "the sample %r is not in this installation (looked in: %s). The samples are part of the source tree, not of every install: "
        "get the source (the directory that holds bled/ and examples/) and either run from it or set BLED_EXAMPLES to its examples directory, "
        "for example BLED_EXAMPLES=/path/to/source/examples" % (name, "; ".join(tried)))


def have_examples(name="notes"):
    try:
        examples_dir(name)
        return True
    except ExamplesNotFound:
        return False
