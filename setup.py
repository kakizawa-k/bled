"""Ship the two runnable data sets. Local projects, generators and credentials stay out."""
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

HERE = Path(__file__).resolve().parent


def sample_files():
    """One explicit set for both the source distribution and the installed package."""
    for name, prefix, count in (("notes", "a", 6), ("tickets", "c", 14)):
        root = Path("examples") / name
        for filename in ("dev.db.json", "lib.names.json", "world.sql", "db/product.sql"):
            yield root / filename
        for figure in ("org", "relation", "correlation", "dependency", "world"):
            yield root / "figures" / (figure + ".json")
        for n in range(1, count + 1):
            for suffix in ("contract", "flow", "exprno"):
                yield root / ("op_0000000%s%02x.%s.json" % (prefix, n, suffix))


def checked_samples():
    for rel in sample_files():
        src = HERE / rel
        if not src.is_file() or src.resolve() != src or src.stat().st_nlink > 1:
            raise ValueError("missing or linked sample file: %s" % rel)
        yield rel


class BuildPyWithExamples(build_py):
    def get_source_files(self):
        return super().get_source_files() + [str(path) for path in checked_samples()]

    def run(self):
        target = Path(self.build_lib)
        expected = set(checked_samples())
        outputs = {Path(p) for p in self.get_outputs(include_bytecode=False)}
        outputs.update(target / "bled" / "data" / path for path in expected)
        # A previous build may have copied more than the inputs declared today.
        for path in (target, *target.rglob("*")):
            if path.is_symlink() or path.is_junction() or (path.is_file() and (
                    path not in outputs or path.stat().st_nlink > 1)):
                raise ValueError("unexpected file in build output. Build from a clean checkout.")
        self.force = True
        super().run()
        for rel in sorted(expected):
            dest = target / "bled" / "data" / rel
            self.mkpath(str(dest.parent))
            self.copy_file(str(HERE / rel), str(dest))


setup(cmdclass={"build_py": BuildPyWithExamples})
