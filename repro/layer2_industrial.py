"""Execute the original industrial fragments with the external compilers and solvers."""

import csv
from speed_scopes import observe, ACTIVE
import os
from pathlib import Path


def run_st(source, data, work, call):
    (work / "fee.st").write_text(
        "FUNCTION freeFee : BOOL\nVAR_INPUT amount : DINT; END_VAR\n" + source + "\nEND_FUNCTION\n"
    )
    if ACTIVE.get() is not None:
        fee = load_func(work, call, "int amount", "___FREEFEE(1, NULL, amount)")
        return observe(lambda: [bool(fee(x)) for x in data])
    return _compile_st(work, call, [f'printf("%d\\n", (int)___FREEFEE(1, NULL, {x}));' for x in data])


def run_ladder(source, data, work, call):
    header = '<project xmlns="http://www.plcopen.org/xml/tc6_0201"><fileHeader companyName="Bled" productName="probe" productVersion="1" creationDateTime="2020-01-01T00:00:00"/><contentHeader name="probe"><coordinateInfo>'
    header += "".join(f'<{k}><scaling x="1" y="1"/></{k}>' for k in ("fbd", "ld", "sfc"))
    header += '</coordinateInfo></contentHeader><types><dataTypes/><pous><pou name="Motor" pouType="function"><interface><returnType><BOOL/></returnType><inputVars>'
    header += "".join(f'<variable name="{k}"><type><BOOL/></type></variable>' for k in ("Start", "Enable"))
    (work / "rung.xml").write_text(
        header
        + "</inputVars></interface><body>"
        + source
        + "</body></pou></pous></types><instances><configurations/></instances></project>"
    )
    call(["xvfb-run", "-a", "/usr/bin/python3", Path(__file__).with_name("layer2_beremiz.py")], work)
    if ACTIVE.get() is not None:
        motor = load_func(work, call, "int start, int enable", "___MOTOR(1, NULL, start, enable)")
        return observe(lambda: [[{"Motor": bool(motor(scan["Start"], scan["Enable"]))} for scan in scans]
                                for scans in data])
    result = []
    for scans in data:
        lines = [
            f'printf("%d\\n", (int)___MOTOR(1, NULL, {int(s["Start"])}, {int(s["Enable"])}));' for s in scans
        ]
        result.append([{"Motor": bit} for bit in _compile_st(work, call, lines)])
    return result


def load_func(work, call, arguments, expression):
    import ctypes
    lib = Path(os.environ["BLED_MATIEC_LIB"])
    call(["iec2c", "-I", lib, "fee.st"], work)
    (work / "observe.c").write_text(
        '#include <stddef.h>\n#include "iec_std_lib.h"\n#include "accessor.h"\n#include "POUS.h"\n#include "POUS.c"\n'
        f'__attribute__((visibility("default"))) int probe({arguments}) {{ return {expression}; }}')
    call(["gcc", "-O2", "-shared", "-fPIC", "-fvisibility=hidden", "-ffunction-sections",
          "-Wl,--gc-sections", "-I", lib / "C", "observe.c", "-lm", "-o", "observe.so"], work)
    function = ctypes.CDLL(str(work / "observe.so")).probe
    function.argtypes = [ctypes.c_int] * len(arguments.split(","))
    function.restype = ctypes.c_int
    return function


def _compile_st(work, call, lines):
    lib = Path(os.environ["BLED_MATIEC_LIB"])
    call(["iec2c", "-I", lib, "fee.st"], work)
    driver = (
        '#include <stdio.h>\n#include "iec_std_lib.h"\n#include "accessor.h"\n#include "POUS.h"\n#include "POUS.c"\nint main(void){\n'
        + "\n".join(lines)
        + "\nreturn 0;}"
    )
    (work / "probe.c").write_text(driver)
    call(
        [
            "gcc",
            "-O2",
            "-ffunction-sections",
            "-fdata-sections",
            "-Wl,--gc-sections",
            "-I",
            lib / "C",
            "probe.c",
            "-lm",
            "-o",
            "probe",
        ],
        work,
    )
    lines = observe(lambda: call([work / "probe"], work)[0].splitlines())
    if any(x not in ("0", "1") for x in lines):
        raise ValueError("invalid BOOL output")
    return [x == "1" for x in lines]


def run_analog(source, data, work, call):
    # Positive current is defined into the device at p. SPICE measures source
    # branch current in the opposite direction across the same two terminals.
    (work / "conduct.va").write_text(
        '`include "disciplines.vams"\nmodule conduct(p,n);\n'
        "inout p,n; electrical p,n;\n" + source + "\nendmodule\n"
    )
    call(["openvaf-r", "conduct.va", "-o", "conduct.osdi"], work)
    circuit = (
        "Bled conductance observer\nVdrive p 0 DC 0\nN1 p 0 gm\n.model gm conduct\n"
        f".control\npre_osdi {work}/conduct.osdi\ndc Vdrive -2 3 1\nset wr_singlescale\n"
        "wrdata output.dat i(Vdrive)\nquit\n.endc\n.end"
    )
    (work / "conduct.cir").write_text(circuit)
    def simulate_and_read():
        call(["ngspice", "-b", "conduct.cir"], work)
        currents = {
            float(v): -float(i)
            for v, i in (line.split() for line in (work / "output.dat").read_text().splitlines())
        }
        return [int(currents[x]) if currents[x].is_integer() else currents[x] for x in data]
    return observe(simulate_and_read)


def run_modelica(source, data, work, call):
    result = []
    for x in data:
        (work / "Rate.mo").write_text(f"model Rate\nReal x(start={x},fixed=true);\n" + source + "\nend Rate;")
        if ACTIVE.get() is not None:
            (work / "run.mos").write_text('loadFile("Rate.mo"); buildModel(Rate, stopTime=0.01, outputFormat="csv"); getErrorString();')
            call(["omc", "run.mos"], work)
            def simulate_prebuilt():
                (work / "Rate_res.csv").unlink(missing_ok=True)
                call(["docker", "run", "--rm", "--network=none", "--user", f"{os.getuid()}:{os.getgid()}",
                      "-v", f"{work}:/work", "-w", "/work", "openmodelica/openmodelica:v1.25.3-minimal",
                      "./Rate", "-r=Rate_res.csv"], work)
                with (work / "Rate_res.csv").open() as f:
                    value = float(next(csv.DictReader(f))["der(x)"])
                return int(value) if value.is_integer() else value
            result.append(observe(simulate_prebuilt))
            continue
        (work / "run.mos").write_text(
            'loadFile("Rate.mo"); simulate(Rate, stopTime=0.01, outputFormat="csv"); getErrorString();'
        )
        (work / "Rate_res.csv").unlink(missing_ok=True)
        call(["omc", "run.mos"], work)
        with (work / "Rate_res.csv").open() as f:
            derivative = float(next(csv.DictReader(f))["der(x)"])
        result.append(int(derivative) if derivative.is_integer() else derivative)
    return result
