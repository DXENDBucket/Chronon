"""Build the single empty-input change and replay the frozen Stone Line contract."""
import argparse
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import line48_runs as h
import line48_report as r
from line48_runs import check, lab

EXP=lab.ROOT/"experiments/49"
OLD=h.EXP/"runs"


def source(mode):
    text=h.variant("reference")
    if mode=="A":
        return text
    if mode=="B":
        old="if (!level.hasNeighborSignal(pos) || !plain(input.get(0), Items.COBBLESTONE)) return;"
        new="if (input.get(0).isEmpty()) return;\n            "+old
    elif mode=="D":
        old="return (world, pos, block, entity) -> ((Machine)entity).advance(world, pos);"
        new="return null;"
    else:
        raise ValueError(mode)
    check(text.count(old)==1,"source drift")
    return text.replace(old,new)


def build(base,mode):
    # Feed a temporary source to the original compiler. Never alter the frozen example.
    with patch.object(h,"variant",return_value=source(mode)):
        return h.compile_jar(base/mode,"reference")


def environment():
    r.provenance(OLD)
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"existing EULA acceptance required")
    ref=json.loads((h.REF/"capacity/environment.json").read_text())
    check(lab.manifest(lab.LIB)==ref["libraries"] and lab.FLAGS==ref["flags"] and
          lab.PROPS==ref["server_properties"],"lab drift")


def verify(out):
    environment()
    out.mkdir(parents=True,exist_ok=False)
    meta={}
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        base=Path(temp)
        a,b=(build(base,k) for k in "AB")
        probe=h.compile_jar(base/"probe","probe",a)
        meta["jars"]={k:lab.digest(p) for k,p in zip(("A","B","probe"),(a,b,probe))}
        frozen=json.loads((OLD/"manifest.json").read_text())
        check(meta["jars"]["A"]==frozen["jars"]["reference"] and
              meta["jars"]["probe"]==frozen["jars"]["probe"],"reference build")
        disk=out/"own.zip"
        for label,start,end,seed in [("continuous",1,64,h.SNAP),("seed",1,36,h.SNAP),
                                     ("own",37,64,disk),("resumed",37,64,OLD/"checkpoint.zip")]:
            with tempfile.TemporaryDirectory(dir=base) as run:
                h.execute(Path(run),b,probe,seed,start,end,label,out)
                rows=r.trace(out/(label+".csv"))
                r.exact(label,r.select(r.model(r.commands()),start,end),rows)
                if label=="seed":
                    h.world_zip(Path(run)/"world",disk)
                    check(r.checkpoint(disk)==r.checkpoint(OLD/"checkpoint.zip"),"candidate disk")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    verify(parser.parse_args().output)
