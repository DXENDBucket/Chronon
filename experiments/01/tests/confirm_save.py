"""Separate diagnostic run with timing around saveEverything. Excluded from the paired runs."""
import json, subprocess, sys, gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import run
from lab import ROOT,WORK,BIN,prepare,server

prepare()
run.build()
classes = WORK/"classes"
subprocess.run([BIN/"javac","@"+str(WORK/"javac.args"),
                ROOT/"tests/chronon/mixin/Save.java"],check=True)
config = classes/"chronon.mixins.json"
data = json.loads(config.read_text())
data["mixins"] = ["Tick","Save"]
config.write_text(json.dumps(data))
subprocess.run([BIN/"jar","--create","--file",WORK/"save.jar","-C",classes,"."],check=True)
(WORK/"plan.csv").write_text((ROOT/"plans/spike.csv").read_text())
instance=server("save", ["-Dchronon.lab=true","-Dchronon.sprint=true"])
log=(WORK/"save.log").read_text(encoding="utf8",errors="replace")
if "Autosave probe tick=6000 " not in log:
    raise AssertionError("missing save marker")
(WORK/"save.csv.gz").write_bytes(gzip.compress((instance/"ticks.csv").read_bytes(),mtime=0))
print(next(s for s in log.splitlines() if "Autosave probe tick=6000 " in s))
