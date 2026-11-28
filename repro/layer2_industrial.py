"""Execute the original industrial fragments with the external compilers and solvers."""
import csv
import json
import os
from pathlib import Path


def run_st(source, data, work, call):
    (work/"fee.st").write_text("FUNCTION freeFee : BOOL\nVAR_INPUT amount : DINT; END_VAR\n" +
                               source + "\nEND_FUNCTION\n")
    lib = Path(os.environ["BLED_MATIEC_LIB"])
    call(["iec2c","-I",lib,"fee.st"], work)
    driver = ('#include <stdio.h>\n#include "iec_std_lib.h"\n#include "POUS.c"\nint main(void){\n' +
              '\n'.join(f'printf("%d\\n", (int)FREEFEE(1, NULL, {x}));' for x in data) +
              '\nreturn 0;}')
    (work/"probe.c").write_text(driver)
    call(["gcc","-I", lib/"C","probe.c","-lm","-o","probe"],work)
    return [int(x) == 1 for x in call([work/"probe"],work)[0].splitlines()]


def run_analog(source, data, work, call):
    # Positive current is defined into the device at p. SPICE measures source
    # branch current in the opposite direction across the same two terminals.
    (work/"conduct.va").write_text('`include "disciplines.vams"\nmodule conduct(p,n);\n'
                                  'inout p,n; electrical p,n;\n'+source+'\nendmodule\n')
    call(["openvaf-r","conduct.va","-o","conduct.osdi"], work)
    circuit = ("Bled conductance observer\nVdrive p 0 DC 0\nN1 p 0 gm\n.model gm conduct\n"
               ".control\npre_osdi ./conduct.osdi\ndc Vdrive -2 3 1\nset wr_singlescale\n"
               "wrdata output.dat i(Vdrive)\nquit\n.endc\n.end")
    (work/"conduct.cir").write_text(circuit)
    call(["ngspice","-b","conduct.cir"],work)
    currents = {float(v): -float(i) for v,i in
                (line.split() for line in (work/"output.dat").read_text().splitlines())}
    return [int(currents[x]) if currents[x].is_integer() else currents[x] for x in data]


def run_modelica(source, data, work, call):
    result = []
    for x in data:
        (work/"Rate.mo").write_text(f"model Rate\nReal x(start={x},fixed=true);\n"+source+"\nend Rate;")
        (work/"run.mos").write_text('loadFile("Rate.mo"); simulate(Rate, stopTime=0.01, outputFormat="csv"); getErrorString();')
        (work/"Rate_res.csv").unlink(missing_ok=True)
        call(["omc","run.mos"],work)
        with (work/"Rate_res.csv").open() as f:
            derivative = float(next(csv.DictReader(f))["der(x)"])
        result.append(int(derivative) if derivative.is_integer() else derivative)
    return result

