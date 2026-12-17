"""Force two depths in one explicit flush. Trace only the original save invocations."""
import argparse
import gzip
import hashlib
import tempfile
from pathlib import Path
from unittest.mock import patch

import refill116_runs as prior
from refill116_runs import lab, h, view, d, era, fast, ref, orbit, check

EXP = lab.ROOT/"experiments/123"
JAVA = [EXP/p for p in ("Cuts123.java","Parts123.java","Trace123.java")]
JOBS = [f"{i}A123{k}" for i,order in enumerate(("PD","DP","PD")) for k in order]
STEPS = range(9,41)


def sources():
    return prior.sources() | {p.relative_to(lab.ROOT).as_posix(): lab.digest(p)
                              for p in [*JAVA,Path(__file__)]}


def plan(j):
    return [("cuts"+j[-1],1024,17,41)]


def bench():
    return ref.replace(prior.bench(),[
        ("direct=mode.endsWith(\"C\");","direct=false; Trace123.detail=mode.endsWith(\"D\");"),
        ("if (!reload) in[i]", """if (p.getX()>=32)
                for (int s=0;s<23;s++) out[i].setItem(s,new ItemStack(Items.STONE,64));
            if (!reload) in[i]"""),
        ("check(a+b+c+d==6);","check(a+b+c+d==6+(pos[i].getX()>=32?1472:0));"),
        ("active=true;","active=true; Trace123.head();"),
        ("if (step==13) {","if (step>=9) {"),("check(server.saveEverything(true,true,true));","Trace123.save(server);"),
        ("snapshot();",""),("record(elapsed);","record(0);"),('Files.writeString(Path.of("ticks.csv"),log);',
         'Trace123.finish(); Files.writeString(Path.of("ticks.csv"),log);')])


def build(folder,a,detail):
    with patch.object(fast.flow,"core",prior.core):
        return view.build(folder,a,bench(),[*d.JAVA[1:],*view.JAVA,*era.JAVA,*JAVA],
                          [*d.HOOKS,"Hopper96","Clock100",*orbit.HOOKS,"Output105","Cuts123",
                           *(["Parts123","Items123"] if detail else [])])


def validate(rows,j):
    check(len(rows)==41*1024,"length")
    for n,r in enumerate(rows):
        k,i=divmod(n,1024)
        deep=1472 if i%32>=16 else 0
        check((r["step"],r["id"])==(k,i) and r["source"]==5-k//8 and
              r["input"]==int(k>=8) and r["hopper"]==1 and r["cool"]==8-k%8 and
              r["out"]==deep+max(0,k//8-1) and r["progress"]==(k%8 if k>=8 else 0) and
              r["updated"]==1 and r["before"]==(2*i+1 if k>=16 and k%8==0 else 0) and
              r["after"]==(2*i+2 if k>=16 and k%8==0 else 0),"state "+str(r))


def run(out,jobs=JOBS):
    base=view.f.base
    meta=base.config(jobs)
    meta.update(plans={j:plan(j) for j in jobs},sources=sources(),
                generated=hashlib.sha256(bench().encode()).hexdigest(),jars={})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        source,old=base.setup(tmp)
        a=old["A"]
        meta["jars"]["A"]=lab.digest(a)
        probes={}
        for j in jobs:
            arm=j[-1]
            if arm not in probes:
                (tmp/arm).mkdir()
                probes[arm]=build(tmp/arm,a,arm=="D")
                meta["jars"][arm]=lab.digest(probes[arm])
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                p=Path(work)
                with patch.object(h.host,"plan",plan),patch.object(h.host,"validate",validate):
                    h.host.execute(p,source,{"A":a,"time":probes[arm]},j,out)
                for name in ("cuts","time"):
                    raw=(p/f"{name}.csv").read_bytes()
                    (out/f"{j}-{name}.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
                with (out/f"{j}.anvil").open("wb") as f:
                    for step in STEPS:
                        for x in (0,2):
                            raw=(p/f"sample-{step}-{x}.bin").read_bytes()
                            f.write(len(raw).to_bytes(4,"big")+raw)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
