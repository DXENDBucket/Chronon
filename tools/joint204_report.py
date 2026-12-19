"""Directly check every terminal vector and both reads separated by an actual move."""
from functools import lru_cache
import json
from unittest.mock import patch

import joint204_runs as d
import fan199_report as f
from fan199_report import b,ref,check,cli
from viewers185_report import FACTOR


@lru_cache(None)
def vector(pulse,scene):
    digests=[]
    for threshold in range(1,17):
        value=0
        for i in range(8):
            n=(pulse+7-i)//8
            value=31*value+2*n+int(n>=threshold)
        digests.append(value*FACTOR&ref.MASK)
    middle=f.expected(pulse,scene)[1]
    proof=0
    for v in range(d.old.FANS[scene]):
        word=middle if v==1 else digests[v%16]
        proof=(((proof<<7)|(proof>>57))^word)&ref.MASK
    return ref.signed(proof)


def audit(rows,j):
    f.audit(rows,j[0]+"N")
    for i,r in enumerate(rows):
        mode=j[-1]
        scene=i//128
        readers=d.old.FANS[scene]
        folds=dict(R=readers,J=18 if scene else 1,D=0)[mode]
        rebuilds=int(mode=="D")*(int(i==0)+2*int(scene==7))
        check((r["mode"],r["callbacks"],r["folds"],r["rebuilds"],r["visits"])==
              (ord(mode),readers,folds,rebuilds,(folds+rebuilds)*8192),"plan")
        check(r["proof"]==vector(i//8,scene),"terminal values")


def report(root,out):
    groups=[(i,str(i)+x,str(i)+y) for i in range(3) for x,y in ("RJ","JD","RD")]
    with patch.multiple(ref,FANS=d.old.FANS,MOVES=d.old.MOVES,expected=f.expected),patch.object(b,"STAGES",f.STAGES):
        b.collect(root,out,d,audit,groups)
    meta=json.loads((root/"runs/manifest.json").read_text())
    check({k for k in meta["server"] if k.startswith("fuse/")}==
          {"fuse/"+n+".jar" for n in d.fuse.MODS},"consumer jars")
    counts=[]
    for j in d.JOBS:
        rows=ref.read(root/("runs/"+j+".csv.gz"))
        for k,name in enumerate(f.STAGES):
            section=rows[k*128:k*128+128]
            counts.append(dict(job=j,scene=name,**{key:sum(t[key] for t in section) for key in
                               ("callbacks","folds","rebuilds","visits","sets","queries","edits")}))
    ref.write({"consumers":counts},out)


if __name__=="__main__":
    cli(report)
