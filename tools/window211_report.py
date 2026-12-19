"""Validate the extra rereads separately, then apply all original 204 observable checks."""
from unittest.mock import patch
import json
import window211_runs as d
import joint204_report as old
from joint204_report import b,ref,f,check,cli


def audit(rows,j):
    control=[]
    mode=j[-1]
    for i,r in enumerate(rows):
        bounded=128<=i<896
        pages=int(bounded and mode in "PW")*2
        extra=int(bounded)*dict(F=16384,P=128,W=4,D=0)[mode]
        revokes=int(bounded and mode=="F")*2
        check((r["mode"],r["pages"],r["touched"],r["rereads"],r["revokes"])==
              (ord(mode),pages,2*pages,extra if pages else 0,revokes),"capability")
        # Every fresh bucket costs exactly one lookup, one query and 27 reads.
        # Full invalidation also makes the next query rebuild the fold from all addresses.
        control.append(dict(r,mode=ord("D"),reads=r["reads"]-27*extra,
            queries=r["queries"]-extra,lookups=r["lookups"]-extra,rebuilds=r["rebuilds"]-revokes,
            visits=r["visits"]-8192*revokes))
    old.audit(control,j[0]+"D")


def report(root,out):
    groups=[(i,str(i)+x,str(i)+y) for i in range(3) for x,y in ("FP","FW","FD","PW","PD","WD")]
    with patch.multiple(ref,FANS=d.j.old.FANS,MOVES=d.j.old.MOVES,expected=f.expected),patch.object(b,"STAGES",f.STAGES):
        b.collect(root,out,d,audit,groups)
    meta=json.loads((root/"runs/manifest.json").read_text())
    check({k for k in meta["server"] if k.startswith("fuse/")}==
          {"fuse/"+n+".jar" for n in d.j.fuse.MODS},"consumer jars")
    reference=ref.read(old.d.EXP/"runs/0D.csv.gz")
    observed=("step active inserted sent taken denied checks hash wave production admitted delivered work records "
              "subscribers answer edits intermediate sets holds image_B signals crc callbacks proof").split()
    counts=[]
    for j in d.JOBS:
        rows=ref.read(root/("runs/"+j+".csv.gz"))
        for i,(x,y) in enumerate(zip(rows,reference,strict=True)):
            for key in observed:
                check(x[key]==y[key],f"204 divergence {j} {i} {key}")
        for k,name in enumerate(f.STAGES):
            section=rows[k*128:k*128+128]
            counts.append(dict(job=j,scene=name,**{key:sum(t[key] for t in section) for key in
                ("callbacks","pages","touched","rereads","revokes","rebuilds","visits","sets","queries","edits")}))
    ref.write({"consumers":counts},out)


if __name__=="__main__":
    cli(report)
