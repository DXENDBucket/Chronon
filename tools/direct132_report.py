"""Check every transition, keep the full service and the synchronous tail separate."""
from types import SimpleNamespace

import batch107_report as history
import direct132_runs as d
from direct132_runs import lab,check
from off92_report import write,cli,stats,prev
from joint128_report import inventory_check


def driver(exp):
    jobs=iter(exp.JOBS)

    def code(config):
        name=next(jobs)
        check(exp.JOBS[name]==config,"order")
        return exp.bench(config,name[-1])
    return SimpleNamespace(JOBS=exp.JOBS,sources=exp.sources,bench=code)


def verify(rows,config,policy):
    n,stacks,_=config
    end=stacks*512
    for r in rows:
        k=r["step"]
        due=16<=k<=end and k%8==0
        direct=policy!="P" and due and k<end
        done=n*direct
        repeated=done if policy=="C" else 0
        check((r["projected"],r["direct"],r["restored"],r["avoided"])==
              (n*int(8<k<end and k%8!=0),done,n*due-done,repeated),"transition "+str(k))
        check(r["cuts"]==r["encodes"] and (0<r["learned"]<=128*r["cuts"] and r["repeated"]>0
              if r["cuts"] else r["learned"]==r["repeated"]==0),"dictionary")
        if stacks==24 and n==61440 and r["cuts"]:
            inventory_check(r)
        depth=max(0,(k//8-2)//64)
        check(0<=r["prefix"]<=2*r["made"]-repeated and 0<=r["slots"]<=depth*r["prefix"],"slot proof")
    check(rows[-1]["pending"]==0 and rows[-1]["issued"]==rows[-1]["completed"],"drain")


def tables(root,exp,policy=lambda job:job[-1]):
    result=history.tables(root,driver(exp))
    groups={}
    pooled=[]
    parts=[]
    work=[]
    for j,c,rows,clock,enc,gc,_ in history.read(root,driver(exp)):
        history.overlay(rows,enc,list(history.clocks(clock,gc)))
        verify(rows,c,policy(j))
        work.append(dict(job=j,**{key:sum(r[key] for r in rows) for key in
                     ("made","projected","restored","direct","avoided","prefix","slots","cuts","learned","repeated")}))
        stop=121+(len(rows)-129)//40*40
        for r in rows[121:stop]:
            if r["made"]:
                check(r["made"]==c[0],"peak output")
        for kind in ("all","delivery","ordinary"):
            seq=[r for r in rows[121:stop] if kind=="all" or bool(r["made"])==(kind=="delivery")]
            parts.append(dict(job=j,part=kind,**prev.stats(seq)))
            groups.setdefault((c,j[-1],kind),[]).extend(seq)
    for (c,arm,kind),seq in groups.items():
        pooled.append(dict(size=c[0],stacks=c[1],arm=arm,part=kind,**prev.stats(seq)))
    return dict(**result,work=work,parts=parts,pooled=pooled)


def report(root,out):
    result=tables(root,d)
    pairs=[]
    index={(r["job"],r["part"]):r for r in result["parts"]}
    for (j,kind),r in index.items():
        if j.endswith("C"):
            p=index[j[:-1]+"P",kind]
            pairs.append(dict(job=j,part=kind,**{k:round(p[k]-r[k],3) for k in
                         ("mean_us","p50_us","p95_us","p99_us","blocks_us","other_us","cpu_us","alloc_B","over50")}))
    write(dict(**result,pairs=pairs),out)


if __name__=="__main__":
    cli(report)
