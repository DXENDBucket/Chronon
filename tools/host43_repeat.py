"""Rerun fork 4 separately with JFR. The replay's timings never replace the main sample."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

import host43_runs as h
from host43_runs import lab
from deadline_report import require

FORK=4
DIAG=h.EXP/"Diagnostic43.java"
EDITS=[("if (t==40 || t==68) {","if (t==39) Diagnostic43.init();\n        if (t==40 || t==68) {"),
       ("s.begin=now();","Diagnostic43.begin(t);\n        s.begin=now();"),
       ("s.end=now();","s.end=now();\n        Diagnostic43.end();"),
       ("snapshot(lastGame);","Diagnostic43.dump();\n            snapshot(lastGame);")]


def sources():
    return {**h.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (Path(__file__),DIAG)}}


def build(tmp):
    tmp.mkdir()
    first,*others=h.JAVA
    text=first.read_text(encoding="utf8")
    for a,b in EDITS:
        require(text.count(a)==1,"diagnostic drift")
        text=text.replace(a,b)
    src=tmp/first.name
    src.write_text(text,encoding="utf8",newline="\n")
    return h.world.build(tmp,[src,*others,DIAG],h.MIXINS)


def run(root):
    main=json.loads((root/"runs/manifest.json").read_text())
    require(h.sources()==main["sources"] and main["flags"]==lab.FLAGS and
            h.t.runtime()==main["seed"]["java"],"runtime")
    before=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as directory:
        tmp=Path(directory)
        probe,classes=build(tmp/"measured")
        control,untouched=h.build(tmp/"control",False)
        require(untouched==main["control"],"reload driver")
        work=tmp/"replay"
        h.fixed.instance(work,probe)
        with zipfile.ZipFile(h.SNAP) as archive:
            archive.extractall(work)
        require(lab.manifest(work/"world")==main["seed"]["world"],"input")
        h.start(work,FORK,False)
        text=(lab.WORK/f"host43-{FORK}-FINISHED_43.log").read_text(encoding="utf8",errors="replace")
        require(text.count("JFR43_OK")==1,"diagnostic incomplete")
        verify=work/"verify"
        h.fixed.instance(verify,control)
        shutil.copytree(work/"checkpoint",verify/"world")
        shutil.copyfile(work/"time.txt",verify/"time.txt")
        h.start(verify,FORK,True)
        folder=root/"repeat"
        dest=folder/str(FORK)
        dest.mkdir(parents=True)
        for name in ("ticks.csv","writes.csv","records.gz","images.gz","events.csv"):
            shutil.copyfile(work/name,dest/name)
        require(sources()==before,"source changed")
        meta=dict(sources=before,classes=classes,checked=(work/"time.txt").read_text(),
                  fork=FORK,main=lab.digest(root/"runs/manifest.json"),files=lab.manifest(folder))
        (folder/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    run(p.parse_args().root)
