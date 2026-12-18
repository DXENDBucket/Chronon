"""Audit the two cold handoffs against both the independent golden model and round 136."""
import json

import bridge138_runs as d
from gates131_report import old,check,write,cli,verify,disk,command


def compare(lines,other):
    def events(seq):
        return [line for line in seq if line.startswith("EV ")]
    def ticks(seq):
        return [line.split(" work=")[1] for line in seq if line.startswith("LINE tick=")]
    check(events(lines)==events(other) and ticks(lines)==ticks(other),"host divergence")


def report(root,out):
    path=root/"runs"
    extra=[j+"-flush"+s for j in d.NEO for s in (".bin",".dat")]
    m=old.manifest(path,[j+s for j in d.JOBS for s in (".bin",".txt")]+[j+".dat" for j in d.BASE]+extra)
    original=d.native.EXP/"runs"
    base=json.loads((original/"manifest.json").read_text())
    check(m["sources"]==d.sources() and m["jobs"]==d.JOBS and m["neo"]==sorted(d.NEO)
          and m["base_world"]==d.BASE and set(m["worlds"])==set(d.JOBS)
          and all(m[k]==base[k] for k in ("host","modules","flags","properties","java","bundle","mappings","libraries")),
          "provider identity")
    rows=[]
    for j in d.JOBS:
        oldjob="C"+j[2:] if j in d.BASE and j!="inspect" else j
        text=(path/(j+".txt")).read_text().splitlines()
        check(text.count("CHRONON tickHook=1 source=ServerTickEvent.Post")==int(j in d.NEO),"host")
        record=verify(path,j)
        compare(text,(original/(oldjob+".txt")).read_text().splitlines())
        host="NeoForge" if j in d.NEO else "vanilla" if j in ("seed","inspect") else "agent"
        seen=""
        if j in d.NEO:
            seen=disk((path/(j+"-flush.bin")).read_bytes(),8 if j.endswith("cut") else 16)
            check(seen==record["disk"] and command((path/(j+"-flush.dat")).read_bytes())==
                  command((path/(j+".dat")).read_bytes()),"flush differs from shutdown")
        rows.append(dict(host=host,from_job=d.BASE.get(j,""),pre_stop=seen,**record))
    write(dict(summary=rows),out)


if __name__=="__main__":
    cli(report)
