"""Join original waits, server events and the second client's real chunk replacements by occurrence."""
import json
import re
from collections import Counter,defaultdict
from unittest.mock import patch
import player242_report as p
import visit255_runs as d
from player242_report import r,check,read,write,cli
from handoff246_report import differences


def cadence(cmd,count):
    targets=[]
    for k,v in enumerate(cmd):
        period=16 if k<384 else 32>>(k//128)
        move=k>=128 and (k%period==0 or 384<=k<512 and k%16==2)
        x=10+512*((len(targets)+1)%8) if move else 0
        check(v["step"]==k+1 and v["x"]==x and bool(v["ns"])==move,"command")
        if move:targets.append((x+0.5,3.5))
    check(len(targets)==248 and targets[:7]==targets[8:15],"itinerary")
    return targets


def parse(path):
    return [dict(v,**{k:int(q) for k,q in v.items() if k!="event"}) for v in p.records(path)]


def calibration(tables,j,path,events):
    clocks=[v for v in events if v["event"]=="clock"]
    check(len(clocks)>=25,"missing anchors")
    # RuntimeMXBean is millisecond-granular. Keep both a bracket and drift evidence.
    lo=max(v["b"]*1_000_000-v["c"] for v in clocks)
    hi=min((v["b"]+1)*1_000_000-v["a"] for v in clocks)
    check(lo<=hi,"contradictory clock anchors")
    offset=(lo+hi)//2
    gap=[v["epoch"]-v["ns"] for v in events]
    tables["clock"].append(dict(job=j,n=len(clocks),offset=offset,lo=lo,hi=hi,
             wall_range=max(gap)-min(gap),max_call=max(v["c"]-v["a"] for v in clocks)))
    raw=(path/(j+"-gc.txt")).read_text(encoding="ascii")
    pauses=[(int(z)-offset-round(float(d)*1e6),int(z)-offset) for z,d in
          re.findall(r"\[(\d+)ns\]\[gc\] GC\(\d+\) Pause [^\n]+? ([\d.]+)ms",raw)]
    check(len(pauses)==raw.count(" Pause ") and pauses,"incomplete GC timeline")
    return pauses


def intersection(left,right,windows):
    return sum(max(0,min(right,b)-max(left,a)) for a,b in windows)


def link(sends,replaced):
    # A skipped packet or an unmatched event makes packet rank an unreliable ID for this column.
    if len(sends)!=len(replaced):return {}
    result={}
    for a,b in zip(sends,replaced):
        if a["epoch"]>b["epoch"]+1_000_000:return {}
        result[a["ns"]]=b
    return result


def first(group,key,lo,hi):
    return next((v for v in group[key] if lo<=v["ns"]<hi),None)


def trace(tables,j,path,result,mode,expected):
    records=parse(path/(j+"-visit.csv.gz"))
    check(records[-1]["event"]=="end" and records[-1]["a"]==6 and records[-1]["b"]==0,"hooks")
    check(all(u["ns"]<=v["ns"] for u,v in zip(records,records[1:])),"clock")
    known=defaultdict(lambda:defaultdict(list))
    for v in records:known[v["x"]][v["event"]].append(v)
    check([v["a"] for v in known[0]["mode"]]==[ord(mode)],"mode")
    actions=[(v["step"],v["event"],v["x"]) for v in records if v["event"] in ("grant","drop")]
    check(actions==expected,"lease timeline")
    windows=calibration(tables,j,path,records)
    received=read(path/(j+"-receive.csv.gz"))
    check(all(v["accepted"] in (0,1) and v["z"]==0 for v in received),"reader")
    links={}
    for x in range(32,225,32):
        q=known[x]
        client=[v for v in received if v["x"]==x]
        match=link(q["send"],client)
        links.update(match)
        tables["columns"].append(dict(job=j,x=x,sent=len(q["send"]),received=len(client),linked=len(match),
            accepted=sum(v["accepted"] for v in client),sim=len(q["simulate"]),unload=len(q["unload"]),
            publishes=sum(v["a"]==11 for v in q["publish"]),starts=sum(v["a"]==11 for v in q["start"])))
    check(len(links)>=7,"no client coverage")
    orders=[v for v in records if v["event"]=="order"]
    check(len(orders)==248 and all(v["a"]==v["step"] for v in orders),"issue step")
    rows,loop,_,_,cover=result
    positions=[v for v in records if v["event"]=="player"]
    check(len(positions)==767 and all(v["step"]==i for i,v in enumerate(positions,2)),"player timeline")
    waits=Counter()
    for v in p.records(path/(j+"-player242.csv.gz")):
        if float(v["px"])!=12.5:waits[int(v["step"])]+=int(v["ns"])
    for idx,order in enumerate(orders):
        t,x,start=order["step"],order["x"],order["ns"]
        check(x==(idx+1)%8*32,"route")
        q=known[x]
        applied=first(q,"applied",start,records[-1]["ns"])
        check(applied and applied["step"]==t,"command invocation")
        if t==768:continue
        player=positions[t-1]
        check(player["x"]==x and player["ns"]>=applied["ns"] and player["a"]==x*32+21,"position")
        if idx>=16 or not x:continue
        cut=orders[idx+1]["ns"]
        state=next(v for v in q["state"] if v["step"]==t)
        cycle=idx//8+1
        get,got,fluid=[first(q,k,player["ns"],cut) for k in ("get","got","fluid")]
        check(get and got and fluid and get["ns"]<=got["ns"]<=fluid["ns"] and
              get["step"]==got["step"]==fluid["step"]==t+1,"synchronous use")
        send=first(q,"send",start,cut)
        sim=first(q,"simulate",start,cut)
        receive=links.get(send["ns"]) if send else None
        published=[v for v in q["publish"] if v["a"]==11 and v["ns"]<=got["ns"]]
        full=published[-1] if published else None
        delta=lambda v:v["ns"]-start if v else -1
        spent=got["ns"]-get["ns"]
        duration=loop[t]["span"]-loop[t]["idle"]-loop[t]["yield_ns"]
        at=receive["epoch"]-order["epoch"] if receive else -1
        tables["visit"].append(dict(job=j,cycle=cycle,step=t,x=x,flags=state["a"],level=state["b"],
            status=state["c"],available=int(bool(state["a"]&4)),published=int(bool(full)),
            publication=delta(full),command=delta(applied),player=delta(player),start=delta(get),got=delta(got),
            get_ns=spent,park_ns=waits[t+1],gc_ns=intersection(get["ns"],got["ns"],windows),
            fluid=delta(fluid),sim=delta(sim),send=delta(send),apply=at,
            accepted=receive["accepted"] if receive else -1,active=duration,
            dwell=cut-start,apply_margin=(orders[idx+1]["epoch"]-receive["epoch"]) if receive else -1,
            unload=loop[t]["unload_ns"],before_next=int(bool(receive and receive["accepted"] and
                receive["epoch"]<orders[idx+1]["epoch"]))))
        for item in q["start"]+q["publish"]:
            if cycle==1 and item["ns"]<=got["ns"]:
                tables["stages"].append(dict(job=j,x=x,event=item["event"],status=item["a"],
                        step=item["step"],from_command=delta(item),main=item["b"]))
    tail=read(path/(j+"-tail247.csv.gz"))
    check(len(tail)==768 and all(v["tail"]==i for i,v in enumerate(tail,1)),"tail")
    tables["after"].append(dict(job=j,alloc=sum(v["alloc"] for v in tail),span=sum(v["span"] for v in tail),
                last10=max((v["tail"] for v in tail if v["alloc"]>=10_000_000),default=0),
                tail_sends=sum(v["event"]=="send" and v["step"]>768 for v in records),
                tail_unloads=sum(v["event"]=="unload" and v["step"]>768 for v in records),
                sent=sum(v["byte_out"] for v in loop),simulated=sum(v["simulated"] for v in cover)))
    for cycle in (1,2):
        a=[v for v in tables["visit"] if v["job"]==j and v["cycle"]==cycle]
        check(len(a)==7,"region count")
        tables["summary"].append(dict(job=j,cycle=cycle,
            clear=sum(v["accepted"]==1 and v["apply_margin"]>5_000_000 for v in a),
            both=sum(v["accepted"]==1 and v["apply_margin"]>5_000_000 and v["sim"]>=0 for v in a),
            **{k:sum(v[k] for v in a) for k in ("available","get_ns","park_ns","gc_ns","active","before_next")},
            **{k:sum(v[k]>=0 for v in a) for k in ("send","sim","apply")}))


def leases(mode):
    if mode!="H":return []
    return [(t,e,x) for t,e in ((9,"grant"),(245,"drop")) for x in range(32,225,32)]


def report(root,out,runner=d,actions=leases,extra=(),audit=None):
    path=root/"runs"
    tables=defaultdict(list)
    files=r.names(runner.JOBS,p.scene)
    for j in runner.JOBS:
        files+=[j+"-"+stem+".csv.gz" for stem in ("pace233","player242","stacks242","visit","receive","tail247")]
        files.append(j+"-agent.txt")
        if j=="0FM" or j[1]=="D":files.append(j+"-terrain.json")
    meta=r.metadata(path,files+list(extra),runner.JOBS,runner.sources(),p.scene)
    if "0DM" in runner.JOBS:
        import terrain255
        tables["donor"].extend(terrain255.verify(root))
        donor=json.loads((path/"0FM-terrain.json").read_text())
        check(donor==json.loads((path/"0DM-terrain.json").read_text()) and
              set(donor)=={f"r.{x}.{z}.mca" for x in range(1,8) for z in (-1,0)} and
              all("region/"+k not in meta["snapshot"] for k in donor),"terrain overlay")
    tables["stock"].append(r.prev.old.seed(path))
    with patch.object(p.p,"validate",cadence),patch.dict(p.d.prev.ISLANDS,{j[1]:8 for j in runner.JOBS}):
        for j in runner.JOBS:
            result=p.one(path,j,tables)
            trace(tables,j,path,result,j[1],actions(j[1]))
            if audit:audit(tables,j,path,result)
            if j!=runner.JOBS[0]:differences(tables,path,[runner.JOBS[0],j],cover=False)
    write({k:v for k,v in tables.items() if v},out)


if __name__=="__main__":cli(report)
