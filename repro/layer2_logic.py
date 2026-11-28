"""Evaluate constraints through TLC and the Alloy Analyzer Java API."""

import os
import re


def observe(lang, source, data, work, call):
    jar = os.environ["BLED_" + lang.upper() + "_JAR"]
    java = ["java", "-Xmx256m", "-XX:+UseSerialGC", "-XX:CompressedClassSpaceSize=32m", "-cp", jar]
    if lang == "tla":
        expressions = ", ".join(f"Free({v})" for v in data)
        module = (
            "---- MODULE Probe ----\nEXTENDS Integers, TLC\nVARIABLE x\n"
            + source
            + "\nInit == /\\ x = 0\n        /\\ PrintT(<<"
            + expressions
            + ">>)\nNext == UNCHANGED x\n===="
        )
        (work / "Probe.tla").write_text(module)
        (work / "Probe.cfg").write_text("INIT Init\nNEXT Next\n")
        out = call([*java, "tlc2.TLC", "-workers", "1", "-deadlock", "Probe"], work)[0]
        line = next(x for x in out.splitlines() if x.startswith("<<"))
        return [s == "TRUE" for s in re.findall(r"TRUE|FALSE", line)]
    # One SAT result per input. Use a 5-bit integer scope for [-16,15].
    driver = """
import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.translator.*;
import java.nio.file.*;
class Probe {
  public static void main(String[] xs) throws Exception {
    var src=Files.readString(Path.of("fee.als"));
    for (String x:xs) {
      var world=CompUtil.parseEverything_fromString(A4Reporter.NOP,src+"\\nrun { free["+x+"] } for 5 Int");
      var ans=TranslateAlloyToKodkod.execute_command(A4Reporter.NOP,world.getAllReachableSigs(),
                    world.getAllCommands().get(0),new A4Options());
      System.out.println("SAT="+ans.satisfiable());
    }
  }
}
"""
    (work / "Probe.java").write_text(driver)
    (work / "fee.als").write_text(source)
    out = call([*java, "Probe.java", *map(str, data)], work)[0]
    return [line == "SAT=true" for line in out.splitlines() if line.startswith("SAT=")]
