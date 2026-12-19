"""Relate synchronous operations, class loads and pauses to complete tick intervals."""
from collections import defaultdict
import csv
import gzip
from statistics import mean
import line205_runs as d
import phase200_report as p
from phase200_report import f,cli,check,read,write

SYNC=("ThreadPark","JavaMonitorWait","JavaMonitorEnter","ThreadSleep","FileRead","FileWrite","SocketRead","SocketWrite")
KINDS=(*SYNC,"ClassLoad","GCPhasePause","SafepointBegin")


def duration(events):
    last=total=0
    for a,b in sorted(events):
        total+=max(0,b-max(last,a))
        last=max(last,b)
    return total


def audit(rows,j):
    p.audit(rows[:768],"1"+j[-1])
    check(len(rows)==(768 if j.endswith("P") else 2560),"length")
    # Later service waves still issue all 64 attempts to exhausted machines.
    fold=0
    for port in range(64):
        line=99999999-port%32
        fold=(fold*1000003+31*31*(31*port+line))&f.MASK
    for i,r in enumerate(rows[768:],768):
        prev=rows[i-1]
        check(r["time"]==prev["time"]+1 and r["step"]==i+1 and r["seq"]==prev["seq"]+1
              and r["begin"]>=prev["begin"]+prev["wall"] and r["wall"]==r["host"]+r["engine"]
              and r["cycles"]>0 and r["players_n"]==r["root_n"]==1,"tail clock")
        check((r["stone"],r["slate"],r["coal"],r["bricks"],r["deep"],r["active"],r["records"])==
              (1280,1280,2560,1280,1280,0,0),"tail stock")
        check((r["checks"],r["hash"])==((0,0) if i%8 else (64,f.signed(fold))),"tail events")


def intervals(path,rows):
    frames={}
    events=defaultdict(lambda:defaultdict(list))
    with gzip.open(path,"rt",encoding="ascii",newline="") as stream:
        for seq,kind,start,end in list(csv.reader(stream))[1:]:
            i,a,b=map(int,(seq,start,end))
            if kind=="frame":
                check(i==len(frames)+1 and a==0 and b>0,"frame")
                frames[i]=b
            else:
                check(kind in KINDS and i in frames and 0<=a<b<=frames[i],"bounds")
                events[i][kind].append((a,b))
    check(len(frames)==rows[-1]["seq"],"capture end")
    for row in rows:
        seq=row["seq"]
        check(frames[seq]+1000>=row["wall"],"short frame")
        yield row,frames[seq],events[seq]


def report(root,out):
    path=root/"runs"
    m=f.old.manifest(path,[j+k for j in d.JOBS for k in (*f.SUFFIX,"-jfr.csv.gz")])
    check(m["sources"]==d.sources() and m["jobs"]==d.JOBS and m["snapshot"] and m["flags"]==d.lab.FLAGS,"trial")
    tables=defaultdict(list)
    for j in d.JOBS:
        log=(path/(j+".txt")).read_text().splitlines()
        rows=read(path/(j+".csv.gz"))
        check(log[:6]==f.HEADER and "ports=64 in=0,0,0 out=0,0" in log[6] and
              f"LIVE measured {len(rows)}" in log and log[-1]=="All dimensions are saved" and
              any("ports=64 in=1280,1280,2560 out=1280,1280 active=0 records=0 players=0" in l for l in log)
              and any(l.startswith("Sprint completed") for l in log)==j.endswith("S"),"lifecycle")
        audit(rows,j)
        tables["stock"].append(f.disk(path,j))
        seen=[]
        for r,span,events in intervals(path/(j+"-jfr.csv.gz"),rows):
            point=dict(job=j,step=r["step"],seq=r["seq"],frame_ns=span,wall_ns=r["wall"],
                       players_ns=r["players_ns"],players_B=r["players_B"],save_ns=r["save_ns"],
                       alloc_B=r["alloc"],cycles=r["cycles"],class_n=len(events["ClassLoad"]),
                       class_ns=duration(events["ClassLoad"]),
                       sync_ns=duration(t for k in SYNC for t in events[k]),
                       pause_ns=duration(events["GCPhasePause"]+events["SafepointBegin"]))
            seen.append((point,events))
            if r["seq"]%601==0:
                tables["broadcast"].append(point)
            if r["wall"]>=2000000 or r["save_B"]>10000 or point["sync_ns"]>=100000:
                tables["spikes"].append(point)
        for name,start,stop in (("steady",128,640),("all",0,len(rows))):
            part=seen[start:stop]
            tables["timing"].append(f.timing(j,name,"all",rows[start:stop]))
            tables["aggregate"].append(dict(job=j,scene=name,n=len(part),
                **{k:mean(row[k] for row,e in part) for k in ("wall_ns","class_ns","sync_ns","pause_ns","cycles")}))
            for k in KINDS:
                totals=[duration(e[k]) for row,e in part]
                tables["blocking"].append(dict(job=j,scene=name,kind=k,frames=sum(t>0 for t in totals),
                    events=sum(len(e[k]) for row,e in part),sum_ns=sum(totals),max_ns=max(totals)))
    write(tables,out)


if __name__=="__main__":
    cli(report)
