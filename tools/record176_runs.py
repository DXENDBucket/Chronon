"""Keep the exact frames passed to RegionFile.write on both sides of the controlled save."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch

import checkpoint174_runs as old
from checkpoint174_runs import lab,hashes,ref,check,wide,route
from supply165_runs import batch

EXP=lab.ROOT/"experiments/176"
ZIP=EXP/"Cost176.java"
CODE=EXP/"Record.java.inc"
COUNTS=old.COUNTS


class Trial(old.Trial):
    def __init__(self,n):
        super().__init__(n)
        self.JOBS={f"{n}A176{k}":(n*64*76,2,-58) for k in ("PC" if n==56 else "CP")}

    def sources(self):
        return super().sources()|hashes(CODE,ZIP,Path(__file__))

    def build(self,tmp,a,code):
        jar=ref.jar
        def wrapper(folder,mod,java,hooks):
            dst=folder/"record"
            dst.mkdir()
            trace=ref.generated(dst,old.TRACE,[
                ("import java.nio.ByteBuffer;","import java.nio.ByteBuffer;\nimport java.io.*;\nimport java.util.zip.DeflaterOutputStream;"),
                ("    private static int request;",CODE.read_text(encoding="utf8")+"\n    private static int request;"),
                ("version[id]=tag", "tracked[id]=request!=0;\n            version[id]=tag"),
                ("        bytes[id]=buf.remaining();","""        if (tracked[id]) {
            preserved[id]=new byte[buf.remaining()];
            buf.duplicate().get(preserved[id]);
        }
        bytes[id]=buf.remaining();"""),
                ("        long lo=now(),stamp=", "        dump();\n        long lo=now(),stamp=")])
            check(java.count(old.TRACE)==1,"trace injection")
            return jar(folder,mod,[*[trace if p==old.TRACE else p for p in java],ZIP],[*hooks,"Zip176","Cost176"])
        with patch.object(ref,"jar",wrapper):
            return super().build(tmp,a,code)

    def run(self,folder):
        records=folder/"frames"
        records.mkdir(parents=True)
        invoke=batch.execute
        def watch(tmp,source,a,probe,j,c,out):
            run=subprocess.run
            def keep(*args,**kwargs):
                result=run(*args,**kwargs)
                if "cwd" in kwargs and not result.returncode:
                    source_file=Path(kwargs["cwd"])/"records.bin"
                    if source_file.is_file():
                        shutil.copyfile(source_file,records/(j+".bin"))
                return result
            with patch.object(subprocess,"run",keep):
                result=invoke(tmp,source,a,probe,j,c,out)
            check((records/(j+".bin")).is_file(),"missing frames")
            return result
        with patch.object(batch,"execute",watch):
            super().run(folder)
        marker=folder/"runs/manifest.json"
        meta=json.loads(marker.read_text())
        meta["frames"]=lab.manifest(records)
        marker.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--chunks",type=int,choices=COUNTS)
    args=parser.parse_args()
    for n in ((args.chunks,) if args.chunks else COUNTS):
        Trial(n).run(args.output/str(n))
