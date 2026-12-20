"""Compare forecast tickets, including their cost outside the synchronous wait."""
from collections import Counter
import scout256_runs as d
import visit255_report as prev
from visit255_report import check,cli,parse
from terrain255 import unpack


def leases(mode):
    k={"W":8,"P":7,"B":0}[mode]
    return sorted((step+16*i,event,256 if i==3 and mode=="W" else 32*(i+1) if i<7 else 288)
                  for i in range(k) for step,event in ((113,"grant"),(131,"drop")))


def audit(tables,j,path,result):
    events=parse(path/f"{j}-visit.csv.gz")
    for i in (8,9):
        x=i*32
        group=[e for e in events if e["x"]==x]
        count=Counter(e["event"] for e in group)
        size,n=map(int,(path/f"{j}-unvisited{i}.txt").read_text().split())
        saved=(path/f"{j}-unvisited{i}.bin").read_bytes()
        centre=unpack(saved,x) if saved else {}
        check(not any(count[y] for y in ("send","simulate","order","player")),"unexpected access")
        check((not bool(group) and not size and not n and not saved) or j=="0WM","control touched extra region")
        tables["unvisited"].append(dict(job=j,x=x,size=size,records=n,centre_B=len(saved),
                 status=centre.get("status","absent"),inhabited=centre.get("inhabited",-1),
                 full=sum(e["event"]=="publish" and e["a"]==11 for e in group),
                 unload=count["unload"],sim=count["simulate"],sent=count["send"]))
    first=[r for r in tables["visit"] if r["job"]==j and r["cycle"]==1]
    for v in first:
        x=v["x"]
        group=[e for e in events if e["x"]==x]
        command=next(e["ns"] for e in group if e["event"]=="order")
        end=command+v["got"]
        def point(key,k):
            return next((e["ns"] for e in group if e["ns"]<=end and e["event"]==key and e["a"]==k),None)
        stamps=[point(key,k) for key,k in (("publish",2),("start",3),("enter",3),("return",3),
                                         ("publish",3),("publish",11))]
        check(all(q is not None for q in stamps) and stamps==sorted(stamps),"generation order "+str((j,x,stamps)))
        s,r,b,e,c,f=stamps
        lo=command+v["start"]
        overlap=lambda a,z:max(0,min(end,z)-max(lo,a))
        focus=[overlap(0,s),overlap(s,r),overlap(r,c),overlap(c,f),overlap(f,end)]
        check(sum(focus)==v["get_ns"],"unaccounted interval")
        tables["gaps"].append(dict(job=j,x=x,step=v["step"],get_ns=v["get_ns"],park=v["park_ns"],
            gap=r-s,dispatch=b-r,work=e-b,future=c-e,ready=f-command,
            until2=focus[0],between=focus[1],during3=focus[2],until11=focus[3],finish=focus[4]))
    rows,loop,_,_,cover=result
    total=next(v for v in tables["timing"] if v["job"]==j and v["scene"]=="all" and
               v["part"]=="all" and v["scope"]=="loop")
    one=next(v for v in tables["summary"] if v["job"]==j and v["cycle"]==1)
    tail=tables["after"][-1]
    sel=[r for r in tables["gaps"] if r["job"]==j]
    tables["trial"].append(dict(job=j,**{k:total[k] for k in
          "n mean_us p50_us p95_us p99_us max_us over50 cpu_us alloc_B peak_MiB peak_debt_ms end_debt_ms sent checks".split()},
          **{k:one[k] for k in "available get_ns park_ns gc_ns clear sim both".split()},
          **{k:sum(r[k] for r in sel) for k in "until2 between during3 until11 finish".split()},
          unload_ns=sum(t["unload_ns"] for t in loop),submitted=sum(v["submitted"] for v in cover),
          unloads=sum(v["unloading"] for v in cover),ready=sum(v["ready"] for v in cover),
          sent_chunks=sum(v["sent"] for v in cover),simulations=tail["simulated"],
          net_B=tail["sent"],tail_B=tail["alloc"],last10=tail["last10"]))


def report(root,out):
    extra=[f"{j}-unvisited{i}.{suffix}" for j in d.JOBS for i in (8,9) for suffix in ("txt","bin")]
    prev.report(root,out,d,leases,extra,audit)


if __name__=="__main__":cli(report)
