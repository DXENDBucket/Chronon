"""Rebuild the gated FIFO experiment using the original full-server, movement and storage audits."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import tempfile
from unittest.mock import patch

import admission318_report as a
import retry319_report as q
import fork321_report as p
import holder322
import lease322_runs as d
from admission318_report import check,write,cli

COMMON=("groups","peers","queue","after","budget","end","rotation","fixed","guard","bricks","stock",
        "service","challenge","action","rush","order","foot","path","passes","episodes","transition",
        "window","tasks","attempt")
TRACE=("generations","references","dependencies","long","failures","exposure","production","cohorts","fullwait")

def inspect(t,j,path,trace):
    # Both sides keep the same early flush, the original stage chain and the original unload time checks.
    with patch.object(a.r.prior.d,"early",lambda _:True):
        a.r.inspect(t,j,path)
    a.queues(t,j,path)
    q.recheck(t,j,a.v.parse(path/f"{j}-visit.csv.gz"))
    records=p.passes(j,path,trace)
    p.summarize(t,j,records)
    if trace:
        holder322.ledger(t,j,path)
        holder322.cohorts(t,j,records)

def stats(tmp,out,jobs,trace):
    def read(name):return list(a.r.core.rows(tmp/(name+".csv")))
    def total(rows,key):return sum(int(e[key]) for e in rows)
    tables={k:read(k) for k in ("groups","peers","end","fixed","action","rush","service","passes",
            "episodes","rotation","bricks","window","after","budget")}
    result=defaultdict(list)
    for arm in (0,1):
        cohort=sorted(j for j in jobs if int(j[0])%2==arm)
        for name,chosen in [("ordinary",cohort),*((j,[j]) for j in cohort)]:
            def rows(k,**filters):
                return [r for r in tables[k] if r["job"] in chosen and all(r[t]==str(v) for t,v in filters.items())]
            def line(k,**filters):
                e,=[r for r in tables[k] if r["study"]==name and int(r["arm"])==arm and
                    all(r[t]==str(v) for t,v in filters.items())]
                return e
            clk=line("groups",phase=-1)
            tail=line("groups",phase=5)
            cold=line("end")
            normal=rows("action")
            first=[int(e["use"]) for e in normal if e["saved"]=="1" and e["z"]=="3"]
            rush=rows("rush")
            fixed=rows("fixed",seconds=32)
            path=rows("window")
            count=len(chosen)
            check(len(path)==217*count and len(normal)==len(rush)==14*count and len(fixed)==count,"route")
            check(total(normal+rush,"saved")==total(rows("bricks"),"built"),"lost build")
            formal=[r for r in rows("passes") if int(r["tick"])<=768]
            rot=[r for r in rows("rotation") if int(r["phase"])<6]
            check(total(rot,"refused")==total(formal,"refused") and total(rot,"unload")==int(clk["unloading"]),
                "world totals")
            ep=rows("episodes")
            odds=[int(r["start"]) for r in ep if int(r["start"])<=768<=int(r["end"])]
            row=dict(group=name,arm=arm,trace=int(trace),servers=count,
                **{k:clk[k] for k in ("n","mean_ms","p50_ms","p95_ms","p99_ms","max_ms","over50","work",
                    "cpu","cycles","alloc","unload","unloading","ready","sent","byte_out","simulated","queue","oldest")},
                home_p99=line("peers",phase=-1,player="home")["p99"],
                away_p99=line("peers",phase=-1,player="away")["p99"],
                first=len(first),first_p50=median(first) if first else "",first250=sum(n<=250000000 for n in first),
                first500=sum(n<=500000000 for n in first),two=total(normal,"saved"),single=total(rush,"saved"),
                early=sum(int(r["added_lead"])>0 for r in rows("service")),clicks=len(rows("service")),
                center_full=sum(int(x["full"])>=0 for x in path),get_ns=total(path,"get_ns"),
                visits32=total(fixed,"visits"),timely32=total(fixed,"timely"),joint32=total(fixed,"joint"),
                built32=total(fixed,"used"),issued=total(rot,"issued"),revived=total(formal,"revived"),
                denied=total(formal,"no_poll"),failures=total(rot,"refused"),forced=total(rot,"forced"),
                late_episodes=len(odds),onset=min(odds,default=-1),last128=total(rows("rotation",phase=5),"refused"),
                tail_alloc=tail["alloc"],tail_ns=tail["unload"],tail_done=tail["unloading"],
                budget=total(rows("budget"),"sustained"),backlog=cold["stopping"],peak=cold["peak"],
                heap_mib=cold["peak_mib"],last=cold["last"],recovery=cold["alloc"],
                recover_ns=total(rows("after"),"span"),recover_unloads=total(rows("after"),"unloaded"))
            result["outcome"].append(row)
    write(result,out)

def compare(root,out,runner):
    meta=a.baseline(root)
    archive=runner.EXP.resolve()==root.resolve()
    if archive:
        check(meta["rebuilt_seed_sha256"]==d.lab.digest(a.d.EXP/"baseline/state.json") and
              meta["preparation_sha256"]==d.lab.digest(Path(d.factory318.__file__)),"paired snapshot")
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp=Path(folder)
        def gather(t,j,path):inspect(t,j,path,runner.TRACE)
        extra=["life236.csv.gz"] if runner.TRACE else []
        a.rebuild(root,tmp,runner,gather,extra=extra,families={"ordinary":q.PAIRS[:len(runner.JOBS)//2]})
        stats(tmp,out,runner.JOBS,runner.TRACE)
        for k in COMMON+(TRACE if runner.TRACE else ()):
            name=k+".csv"
            (out/name).write_bytes((tmp/name).read_bytes())

def report(root,out):compare(root,out,d)

if __name__=="__main__":cli(report)
