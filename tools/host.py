"""Compile a separate verifier jar and run lifecycle checks on the snapshot."""
import sys, json, subprocess
from pathlib import Path
import run
from lab import ROOT,WORK,BIN,prepare,server

prepare()
run.build()
classes = WORK/"classes"
subprocess.run([BIN/"javac","@"+str(WORK/"javac.args"),
                *sorted((ROOT/"chronon-validation/host").rglob("*.java"))],check=True)
config = classes/"chronon.mixins.json"
data = json.loads(config.read_text())
data["mixins"] = ["Check"]
config.write_text(json.dumps(data))
subprocess.run([BIN/"jar","--create","--file",WORK/"checks.jar","-C",classes,"."],check=True)
(WORK/"plan.csv").write_text("")
instance = server("checks")
print((instance/"checks.txt").read_text(),end="")
