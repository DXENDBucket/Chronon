"""Join packet and task identity. All differences are on the same server nanoTime clock."""
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import tempfile, json
import rush316_report as r
import admission318_runs as d
from rush316_report import v,check,cli,write,items

EXTRA=["holes.csv.gz","intent.csv.gz","transit.csv.gz","machine.csv.gz"]

def replay():
    root=d.EXP.parent/"316"
    joined=[]
    for j in ("1BM","3BM","5BM"):
        events=v.parse(root/"runs"/f"{j}-visit.csv.gz")
        orders=items(events,"order")
        applied=items(events,"applied")
        for a in r.core.rows(root/"obstruction.csv"):
            if a["job"]!=j:continue
            i=int(a["visit"])
            start,stop=orders[i-1:i+1]
            t=start["ns"]
            subset=[e for e in events if e["step"]==stop["step"]]
            def find(k,test=lambda e:True):
                e,=[e for e in subset if e["event"]==k and test(e)]
                return e
            use=find("posted",lambda e:e["x"]==2 and e["ns"]==t+int(a["use_entry"]))
            called=find("runPacket",lambda e:e["a"]==use["a"])
            ack=find("posted",lambda e:e["x"]==1 and e["b"]==int(a["position"]))
            confirmed=find("runPacket",lambda e:e["a"]==ack["a"])
            player=find("player")
            pos=find("position",lambda e:e["a"]==int(a["required"]))
            check(start["x"]==player["x"] and stop["x"]==pos["x"] and
                  ack["ns"]<=use["ns"]<player["ns"]<stop["ns"]<=pos["ns"]<=applied[i]["ns"]<=
                  confirmed["ns"]<=called["ns"]==t+int(a["use_main"]),"historical order")
            check(stop["ns"]-t==int(a["exit"]) and use["b"]==called["b"],"historical identity")
            joined.append(dict(job=j,visit=i,tick=stop["step"],ack=ack["b"],use=use["b"],next=pos["a"],
                posted=use["ns"]-t,player=player["ns"]-t,lead_player=player["ns"]-use["ns"],
                command=stop["ns"]-t,returned=applied[i]["ns"]-t,ack_main=confirmed["ns"]-t,
                use_main=called["ns"]-t,after_return=called["ns"]-applied[i]["ns"]))
    check(len(joined)==23,"old cohort")
    return joined

def chain(events):
    # Producer may be preempted after linking a node but before returning from add.
    def one(k):
        x,=items(events,k)
        return x
    post,offer,added,take,run,handler=map(one,("posted","qOffer","qAdded","qTake","qRun","runPacket"))
    heads=items(events,"qHead")
    gates=items(events,"qGate")
    check(added["b"]==1 and added["ns"]>=offer["ns"] and heads and
          post["ns"]<=offer["ns"]<=heads[0]["ns"]<=heads[-1]["ns"]<=take["ns"]<=run["ns"]<=handler["ns"]
          and take["a"]==run["a"]==heads[-1]["a"],"publication or service")
    check([(e["a"],e["b"]) for e in gates]==[(h["a"],int(h is heads[-1])) for h in heads if h["b"]==0]
          and all(h["b"]==0 for h in heads[:-1]),"original head test")
    check((post["x"],post["b"],post["c"])==(handler["x"],handler["b"],handler["c"]),"packet mismatch")
    return dict(id=post["a"],kind=post["x"],value=post["b"],step=post["step"],posted=post["ns"],
        offer=offer["ns"],added=added["ns"],head=heads[0]["ns"],take=take["ns"],run=run["ns"],
        main=handler["ns"],offer_poll=offer["a"],added_poll=added["a"],first_poll=heads[0]["a"],
        last_poll=take["a"],depth=heads[-1]["b"],refused=len(heads)-1)

def queues(t,j,path):
    events=v.parse(path/f"{j}-visit.csv.gz")
    grouped=defaultdict(list)
    for e in events:
        k=e["event"]
        if k in {"posted","runPacket"} and e["a"]>0:grouped[e["a"]].append(e)
        if k in {"qOffer","qAdded","qHead","qTake","qGate","qRun"}:
            check(e["c"]==7,"incomplete instrumentation")
            grouped[e["x"]].append(e)
    tasks=[dict(job=j,**chain(part)) for part in grouped.values()]
    t["tasks"].extend(tasks)
    use={x["value"]:x for x in tasks if x["kind"]==2}
    ack={x["value"]:x for x in tasks if x["kind"]==1}
    cmds=items(events,"order")
    before=items(events,"qOrder")
    after=items(events,"applied")
    check(len(cmds)==len(before)==len(after)==248 and
          all(a["ns"]<=b["ns"] and a["step"]==b["step"] and a["x"]==b["x"] for a,b in zip(before,cmds)),"driver")
    unloads=list(zip(items(events,"qOpen"),items(events,"qClose"),strict=True))
    check(all(x["x"]==y["x"] and x["ns"]<=y["ns"] for x,y in unloads),"nested unload")
    check(all(y["ns"]<=u["ns"] for (_,y),(u,_) in zip(unloads,unloads[1:])),"overlapping unload")
    loop=r.core.read(path/(j+"-loop.csv.gz"))
    # Hold all input times and the order of non-unload calls fixed. Charge the entire
    # instrumented unload method against each lead, even the work before publication.
    for i,cmd in enumerate(cmds):
        if i==0 or cmds[i-1]["step"]+1!=cmd["step"]:continue
        clock=loop[cmd["step"]-1]
        for u in tasks:
            if not (after[i-1]["ns"]<=u["offer"]<=u["added"]<before[i]["ns"]):continue
            if u["offer_poll"]!=before[i]["a"] or u["head"]<after[i]["ns"]:continue
            check(u["offer_poll"]==u["added_poll"]<u["first_poll"],"poll count")
            lead=cmd["ns"]-u["added"]
            t["blind"].append(dict(job=j,visit=i,tick=cmd["step"],task=u["id"],kind=u["kind"],value=u["value"],
                lead=lead,full_unload=clock["unload_ns"],residual=lead-clock["unload_ns"],
                after_return=u["head"]-after[i]["ns"]))
    for a in [z for z in t["rush"] if z["job"]==j and z["seq"]>=0]:
        i=a["visit"]
        u=use[a["seq"]]
        entry=u["posted"]
        stop=cmds[i]["ns"]
        o,=[z for z in t["order"] if z["job"]==j and z["visit"]==i]
        b=ack[o["current"]]
        check(u["main"]-cmds[i-1]["ns"]<=a["packet"] and entry>=cmds[i-1]["ns"],"crossed visits")
        def overlap(start):
            return sum(max(0,min(y["ns"],stop)-max(x["ns"],start)) for x,y in unloads)
        t["service"].append(dict(job=j,visit=i,use=a["seq"],task=u["id"],ack=b["id"],status=a["status"],
            arrival_lead=stop-entry,ack_lead=stop-b["added"],added_lead=stop-u["added"],
            add_cost=u["added"]-u["offer"],before_offer=u["offer"]-entry,overlap=overlap(u["added"]),
            remaining_polls=before[i]["a"]-u["added_poll"],head_after=u["head"]-stop,
            refused=u["refused"],head_to_take=u["take"]-u["head"],run_after=u["run"]-stop,
            after_return=u["main"]-after[i]["ns"],lookup_to_use=u["main"]-u["head"],
            ack_first=int(b["run"]<=u["run"]),built=a["saved"]))

def baseline(root):
    meta=json.loads((root/"runs/manifest.json").read_bytes())
    check("reference" not in meta,"must not claim archived #214")
    proof=d.EXP/"baseline"
    seed=meta.get("rebuilt_seed_sha256")
    check(seed and meta.get("preparation_sha256"),"missing paid snapshot evidence")
    original=seed==d.lab.digest(proof/"state.json")
    if root.resolve() in (d.EXP.resolve(),d.EXP.parent.resolve()/"319"):
        check(original and meta["preparation_sha256"]==d.lab.digest(proof/"rebuilt.py.in"),"archived baseline")
    if original:
        invoice=json.loads((proof/"state.json").read_bytes())
        check(all(meta[k]==invoice[k] for k in ("snapshot","java","os","cpu","flags")) and
              all(meta["files"][name]==value for name,value in invoice["files"].items()),"factory provenance")
    for j in meta["jobs"]:
        floor=json.loads((root/f"runs/{j}-proof.json").read_bytes())
        check(floor["level"]==meta["snapshot"]["level.dat"] and floor["floor"]==-61 and
              all(f"region/r.{i}.0.mca" not in meta["snapshot"] for i in range(1,8)),"wrong world")
    return meta

def rebuild(root,out,runner,observe,extra=(),families=None):
    baseline(root)
    runner=SimpleNamespace(JOBS=runner.JOBS,sources=runner.sources,gate=r.d.gate)
    with patch.object(r.core,"actions",r.actions):
        r.prev.old.compare(root,out,runner,families or {},[*EXTRA,*extra],observe)

def inspect(t,j,path):
    r.inspect(t,j,path)
    queues(t,j,path)

def report(root,out):
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tmp=Path(tmp)
        rebuild(root,tmp,d,inspect)
        for k in ("tasks","service","guard","stock","bricks","challenge","blind"):
            (out/f"{k}.csv").write_bytes((tmp/f"{k}.csv").read_bytes())
    write({"history":replay()},out)

if __name__=="__main__":cli(report)
