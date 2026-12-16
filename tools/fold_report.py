"""Experiment 38. Verify every version, materialization and deadline before computing paired costs."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
from statistics import fmean,median
import tempfile
import zlib

import fold_runs as run
import wal_report as previous
from wal_report import PERIOD,describe,require,rows,save

SIZES=(480,360,240,120,80,40)
ARMS=("direct","all","last","half")
PAIRS=((0,1),(0,2),(1,2),(0,3),(2,3))
FORKS=8
WIN=("active","paced","setup","service","close","decode","index","export","read","barrier",
     "cpu","alloc","heap","gc_count","gc_ms","index_alloc","writes","bytes","journal","unfinished","worst")
BATCH=("work","encode","io","queue","response","cpu","alloc","prior","bytes")
TIME=set(WIN[:10]+BATCH[:5])


def order(s):
    result=[]
    for step in s.split(","):
        n,a=step.split("-")
        require(sorted(a)==list("0123"),"arm order")
        result.extend((int(n),int(x)) for x in a)
    require(len(result)==28 and {n for n,_ in result[4:]}==set(SIZES),"scales")
    return result


def provenance(root):
    m=json.loads((root/"manifest.json").read_text())
    old=previous.provenance(run.previous.EXP/"runs")
    require(m["sources"]==run.sources() and all(m[k]==old[k] for k in
            ("flags","input","region","libraries","java","javac")),"provenance")
    extra={"Trace38","Mailbox38","Mailbox38$Gate","Fold38","Fold38$Stage"}
    require(old["classes"].items()<=m["classes"].items() and
            m["classes"].keys()-old["classes"].keys()=={k+".class" for k in extra},"classes")
    expected=["mailbox.csv",*(f"{f}/{k}" for f in range(FORKS)
             for k in ("ticks.csv","windows.csv","stages.csv",*(f"{n}.wal" for n in SIZES)))]
    require(m["files"]=={k:run.lab.digest(root/k) for k in expected},"raw files")
    require(len(m["runs"])==FORKS and len({r["check"] for r in m["runs"]})==1 and
            m["guards"]=="MAILBOX_OK 18","processes")
    for f,r in enumerate(m["runs"]):
        require(r["fork"]==f and r["order"]==run.order(f) and r["check"].startswith("FOLD_OK 24 72 "),"order")
    return m


def mailbox(raw):
    result=[]
    for n in SIZES:
        for k in (1,6,12):
            group=[r for r in raw if r["distinct"]==n and r["every"]==k]
            require([r["start"] for r in group]==list(range(0,12,k)),"gates")
            for r in group:
                require(r["submitted"]==40*k and r["pending"]==r["checked"]==min(n,40*k),"pending set")
            result.append(dict(distinct=n,every=k,gates=len(group),submitted=480,
                               pending=sum(r["pending"] for r in group)))
    require(len(raw)==90,"mailbox shape")
    return result


def inputs():
    fixture=run.fixture
    with tempfile.TemporaryDirectory() as tmp:
        fixture.prepare(tmp=Path(tmp))
        base=(Path(tmp)/"before").read_bytes()
    table=rows(run.FIELDS)
    require([r["slot"] for r in table]==[fixture.slot(*xy)//4 for xy in fixture.trace()[1]],"slot order")
    for row in table:
        old=zlib.decompress(fixture.chunk(base,4*row["slot"])[5:])
        require(row["count_at"]==old.index(b"\x03\0\x05count")+8 and
                row["last_at"]==old.index(b"\x04\0\nLastUpdate")+13,"tag positions")
        row["old"]=old
    return base,table


def last(entries):
    """Independent last-by-slot reference, ordered by the last occurrence."""
    index={slot:i for i,(slot,_) in enumerate(entries)}
    return [e for i,e in enumerate(entries) if index[e[0]]==i]


def scenario(base,table,f,n,journal,packed_size):
    start=0 if n==480 else (f*200)%480
    frames=previous.replay(base,journal,[40]*12)
    weight=0
    totals=[]
    edits=[]
    for t,(length,changes) in enumerate(frames):
        direct=0
        for slot,data in changes.items():
            i=len(edits)
            row=table[(start+i%n)%480]
            count=row["before"]+i//n+1
            require(row["slot"]==slot and 1<=count<=64,"wrong slot or stack")
            expected=bytearray(row["old"])
            c,l=row["count_at"],row["last_at"]
            expected[c:c+4]=count.to_bytes(4,"big")
            expected[l:l+8]=(261+t).to_bytes(8,"big")
            require(expected==data,"wrong intermediate value")
            weight+=len(data)
            size=packed_size(slot,count,t)+5+8192
            edits.append((slot,size))
            direct+=size
        totals.append((direct,length))
    require(len(last(edits))==n and len(edits)==480,"trace length")
    if n==480:
        require(journal==(run.previous.EXP/"runs/delta.wal").read_bytes(),"37 control changed")
    return dict(key=start,raw=weight,edits=edits,totals=totals,sha256=run.fixture.sha(journal))


def materialization(edits,arm):
    result=[]
    for a,b in ([(0,6),(6,12)] if arm==3 else [(0,12)] if arm else []):
        part=edits[a*40:b*40]
        keep=last(part) if arm!=1 else part
        result.append((a,b,len(keep),sum(x[1] for x in keep)))
    return result


def check_window(f,w,n,a,trace,r,b,stages):
    require((r["window"],r["arm"],r["distinct"],r["key"],r["raw"])==
            (w,a,n,trace["key"],trace["raw"]),"window ID")
    require(r["sha256"]==(trace["sha256"] if a else "-"),"journal mismatch")
    start,anchor,done,closed,end=(r[k] for k in ("setup","anchor","done","closed","end"))
    require(start<=anchor<=done<=closed<=end and len(b)==12,"window clock")
    plan=materialization(trace["edits"],a)
    require(len(stages)==len(plan),"checkpoint count")
    visible={}
    decode=index=export=read=barrier=0
    for p,goal in zip(stages,plan,strict=True):
        require(p["window"]==w and tuple(p[k] for k in ("from","to","writes","bytes"))==goal,"checkpoint output")
        x,y,z,u,v=(p[k] for k in ("begin","decoded","selected","exported","read"))
        require(x<=y<=z<=u<=v,"stage clock")
        if goal[1]==6:
            require(b[5]["ack"]<=x and v<=b[6]["wait_begin"],"missing mid-window reader")
            barrier=v-x
            visible[5]=v
        else:
            require(closed<=x and v<=end,"export out of window")
        decode+=y-x
        index+=z-y
        export+=u-z
        read+=v-u
    metrics=[]
    previous_end=anchor
    for t,row in enumerate(b):
        due,wait,begin,encoded,ack=(row[k] for k in ("due","wait_begin","start","encoded","ack"))
        require(previous_end<=wait<=begin<=encoded<=ack<=done and due==anchor+t*PERIOD<=begin,"tick clock")
        require((row["window"],row["tick"],row["bytes"])==(w,t,trace["totals"][t][int(a>0)]),"tick mismatch")
        require(min(row[k] for k in ("alloc","cpu","wait_cpu"))>=0,"negative counter")
        metrics.append(dict(fork=f,window=w,distinct=n,arm=a,tick=t,work=ack-begin,encode=encoded-begin,
                            io=ack-encoded,queue=begin-due,response=ack-due,cpu=row["cpu"],alloc=row["alloc"],
                            prior=sum(x["ack"]>due for x in b[:t]),bytes=row["bytes"]))
        previous_end=visible.get(t,ack)
    journal=sum(x["bytes"] for x in b) if a else 0
    active=end-start-sum(x["start"]-x["wait_begin"] for x in b)
    service=sum(x["work"] for x in metrics)
    require(active>=service+anchor-start+closed-done+decode+index+export+read,"overlap")
    cost=dict(fork=f,window=w,distinct=n,arm=a,key=trace["key"],raw=r["raw"],active=active,paced=end-start,
              setup=anchor-start,service=service,close=closed-done,decode=decode,index=index,export=export,read=read,
              barrier=barrier,cpu=r["cpu"]-sum(x["wait_cpu"] for x in b),alloc=r["alloc"],
              heap=max(x["heap"] for x in [r,*b,*stages]),gc_count=r["gc_count"],gc_ms=r["gc_ms"],
              index_alloc=sum(p["index_alloc"] for p in stages),writes=sum(p["writes"] for p in stages) if a else 480,
              bytes=sum(x["bytes"] for x in [*b,*stages]),journal=journal,
              unfinished=sum(x["ack"]>anchor+12*PERIOD for x in b),worst=max(x["prior"] for x in metrics))
    require(min(cost[k] for k in WIN)>=0,"cost")
    return metrics,cost


def aggregate(ticks,windows):
    summary=[]
    pairs=[]
    effects=[]
    for n in SIZES:
        selected=[r for r in windows if r["distinct"]==n]
        index={(r["fork"],r["arm"]):r for r in selected}
        require(len(selected)==len(index)==FORKS*4,"window coverage")
        for a in range(4):
            for kind,table,keys,count in (("batch",ticks,BATCH,12),("window",selected,WIN,1)):
                group=[r for r in table if r["arm"]==a and r["distinct"]==n]
                require(len(group)==FORKS*count,"coverage")
                for k in keys:
                    v=[x[k] for x in group]
                    summary.append(dict(distinct=n,arm=a,name=ARMS[a],kind=kind,metric=k,**describe(v),
                                        over50=sum(y>PERIOD for y in v) if k in TIME else None))
        for a,b in PAIRS:
            for key in ("active","paced","cpu","alloc","export","service"):
                group=[]
                for f in range(FORKS):
                    x,y=index[f,a],index[f,b]
                    before=int(y["window"]<x["window"])
                    group.append(dict(distinct=n,ref=a,trial=b,metric=key,fork=f,first=before,
                                      baseline=x[key],candidate=y[key],delta=y[key]-x[key]))
                pairs.extend(group)
                diffs=[r["delta"] for r in group]
                effects.append(dict(distinct=n,ref=a,trial=b,metric=key,**describe(diffs),
                                    median=median(diffs),lower=sum(x<0 for x in diffs),
                                    first=fmean(r["delta"] for r in group if r["first"]),
                                    second=fmean(r["delta"] for r in group if not r["first"]),
                                    omit_min=(sum(diffs)-max(diffs))/(FORKS-1),
                                    omit_max=(sum(diffs)-min(diffs))/(FORKS-1)))
    return summary,pairs,effects


def report(source,out):
    root=source/"runs"
    m=provenance(root)
    pending=mailbox(rows(root/"mailbox.csv"))
    base,table=inputs()
    by_slot={r["slot"]:r for r in table}

    @lru_cache(None)
    def packed_size(slot,count,t):
        row=by_slot[slot]
        c,l=row["count_at"],row["last_at"]
        raw=bytearray(row["old"])
        raw[c:c+4]=count.to_bytes(4,"big")
        raw[l:l+8]=(261+t).to_bytes(8,"big")
        return len(zlib.compress(raw))

    ticks=[]
    windows=[]
    for f,info in enumerate(m["runs"]):
        folder=root/str(f)
        traces={n:scenario(base,table,f,n,(folder/f"{n}.wal").read_bytes(),packed_size) for n in SIZES}
        raw=rows(folder/"ticks.csv")
        costs=rows(folder/"windows.csv")
        stages=rows(folder/"stages.csv")
        require((len(raw),len(costs),len(stages))==(336,28,28),"raw count")
        for i,(n,a) in enumerate(order(info["order"])):
            records=[p for p in stages if p["window"]==i-4]
            chunk,win=check_window(f,i-4,n,a,traces[n],costs[i],raw[12*i:12*i+12],records)
            if i:
                require(costs[i-1]["end"]<=costs[i]["setup"],"concurrent windows")
            if i>=4:
                ticks.extend(chunk)
                windows.append(win)
    summary,pairs,effects=aggregate(ticks,windows)
    out.mkdir(parents=True,exist_ok=True)
    for name,data in (("windows",windows),("ticks",ticks),("summary",summary),("pairs",pairs),
                      ("effects",effects),("pending",pending)):
        save(out,name,data)
    template=Path(__file__).with_name("fold_view.html").read_text(encoding="utf8")
    data=dict(windows=windows,pending=pending)
    (out/"fold.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                 encoding="utf8",newline="\n")
    print(f"Verified {len(windows)} windows, {len(ticks)} batches, {len(pending)} mailbox schedules")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.source,args.output)
