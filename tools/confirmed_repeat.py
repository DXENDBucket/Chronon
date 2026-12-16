"""Repeat the full-change, non-flushing trace from JVM 2 on fresh RegionFiles."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import confirmed_runs as main

lab=main.lab


def plan(f):
    # Same warmup and source as JVM 2. Each arm appears in each position six times in total.
    return main.order(2)[:4]+[8+(f+j+k)%4 for j in range(6) for k in (0,1,3,2)]


def run(root):
    ref=json.loads((root/"runs/manifest.json").read_text())
    java=lab.BIN/"java"
    out=root/"repeat"
    before=lab.digest(Path(__file__))
    with tempfile.TemporaryDirectory(dir=lab.WORK) as name:
        tmp=Path(name)
        args,classes,libs=main.build(tmp)
        if (main.sources()!=ref["sources"] or main.inputs(tmp)!=ref["input"] or libs!=ref["libraries"] or
            lab.manifest(classes)!=ref["classes"] or main.execute(java,"-version")!=ref["java"] or
            main.FLAGS!=ref["flags"]):
            raise ValueError("rerun drift")
        out.mkdir()
        meta=dict(script=before,main=lab.digest(root/"runs/manifest.json"),trace=4,orders=[])
        for f in range(4):
            print("Full change",f,flush=True)
            dest=out/str(f)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                cmd=[java,*main.FLAGS,"@"+str(args),"Replay42",tmp,work,dest,"4",",".join(map(str,plan(f)))]
                if subprocess.check_output(cmd,cwd=tmp,text=True,timeout=180).strip()!="REPLAY_OK 28 7280":
                    raise ValueError("incomplete repeat")
            meta["orders"].append(plan(f))
        if lab.digest(Path(__file__))!=before:
            raise ValueError("script changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    run(p.parse_args().root.resolve())
