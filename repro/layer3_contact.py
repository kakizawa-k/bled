"""Compile the C source and observe one Motor result per input scan."""
from pathlib import Path
from tempfile import TemporaryDirectory
from layer2_reference import call


def native(source, batches):
    harness = """
#include <stdio.h>
int main(void) {
    int start, enable;
    while (scanf("%d%d", &start, &enable) == 2)
        puts(motor(start != 0, enable != 0) ? "1" : "0");
    return feof(stdin) ? 0 : 1;
}
"""
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "motor.c").write_bytes((source + harness).encode())
        exe = work / "motor.exe"
        call(["cc", "-std=c17", "-Wall", "-Werror", "motor.c", "-o", exe], work)
        wire = "".join(f"{int(x['Start'])} {int(x['Enable'])}\n" for batch in batches for x in batch)
        lines = call([exe], work, wire)[0].splitlines()
    if len(lines) != sum(map(len, batches)) or any(v not in ("0", "1") for v in lines):
        raise ValueError("invalid Motor outputs")
    values = iter(lines)
    return [[{"Motor": next(values) == "1"} for _ in batch] for batch in batches]
