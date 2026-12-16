"""Separate regression check. No writes to any non-test world."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import mailbox_runs as q
from mailbox_runs import lab

JAVA=[*q.JAVA,*(q.HERE/name for name in ("OfferOnce22.java","Verify22.java","Overwrite.java"))]


def sources():
    return {**q.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                              for p in [*JAVA,Path(__file__)]}}


def run(out):
    meta=dict(java=q.t.runtime(),sources=sources(),flags=lab.FLAGS,classes=[])
    out.mkdir(parents=True,exist_ok=False)
    for mode in range(3):
        with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
            tmp=Path(root)
            mixins=["Verify22","FileAccess","Use22","OfferOnce22" if mode==2 else "Offer22"]
            probe,classes=q.world.build(tmp,JAVA,mixins)
            meta["classes"].append(classes)
            work=tmp/"server"
            q.fixed.instance(work,probe)
            log=lab.WORK/f"overwrite22-{mode}.log"
            print("Overwrite",mode,flush=True)
            with log.open("wb") as stream:
                rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,"-Dchronon.fork=0",f"-Dchronon.mode={mode}",
                                   "@"+lab.ARGS.as_posix(),"nogui"],cwd=work,stdout=stream,
                                  stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=180)
            text=log.read_text(encoding="utf8",errors="replace")
            if (rc.returncode or text.count(f"OVERWRITE22 {mode}")!=1 or
                text.count("Failed to store chunk")!=int(mode==2) or "Failed to save" in text):
                raise RuntimeError(log)
            shutil.copyfile(work/"prep.csv",out/f"{mode}.csv")
    if sources()!=meta["sources"]:
        raise ValueError("source drift")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    run(parser.parse_args().out)
