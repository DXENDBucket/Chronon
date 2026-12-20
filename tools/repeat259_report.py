"""Check repeated runs against their own schedules before comparing observation settings."""
import argparse
from pathlib import Path
from unittest.mock import patch
import json
import fixed257_report as prev
import repeat259_runs as d
from fixed257_report import check,write


def report(root,out,reference=d.EXP.parent/"257"):
    def read(folder):
        return json.loads((folder/"runs/manifest.json").read_text(encoding="ascii"))
    a,b=read(reference),read(root)
    check(all(a[k]==b[k] for k in ("world","server","mods","flags","replay254")),"different baseline")
    earlier={}
    data={}
    with patch.object(prev,"write",lambda t,_:earlier.update(t)):
        prev.report(reference,out)
    with patch.object(d.d,"sources",d.sources),patch.object(d.d,"SCHEDULE",d.SCHEDULE),\
         patch.object(prev,"write",lambda t,_:data.update(t)):
        prev.report(root,out)
    combined={r["job"]:r for tables in (earlier,data) for r in tables["timeline"] if not r["job"].startswith("lease")}
    data["comparison"]=[]
    for arm in d.d.r.ARMS:
        key="normal_"+arm
        control=reference/f"runs/{key}.cmds"
        trials=[key,"second_"+arm,"third_"+arm]
        for j in trials[1:]:
            check(control.read_bytes()==(root/f"runs/{j}.cmds").read_bytes(),"changed commands")
        seq=[combined[j] for j in trials]
        data["comparison"].append(dict(arm=arm,**{k:" ".join(str(r[k]) for r in seq)
            for k in ("add","repair","w16","cut","slate","receipt")}))
    write(data,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--reference",type=Path,default=d.EXP.parent/"257")
    args=parser.parse_args()
    report(args.root,args.output,args.reference)
