# -*- coding: utf-8 -*-
"""Build hook only; the package is described in pyproject.toml.
When the wheel is built from a source tree that has examples/, the samples are copied into the package (bled/data/examples),
so that `bled demo`, `bled guard` and `bled selftest` find them after an install (see bled/paths.py). A build from an
sdist without examples/ copies nothing."""
import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

HERE = Path(__file__).resolve().parent


class BuildPyWithExamples(build_py):
    def run(self):
        super().run()
        src = HERE / "examples"
        if src.is_dir():
            dst = Path(self.build_lib) / "bled" / "data" / "examples"
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


setup(cmdclass={"build_py": BuildPyWithExamples})
