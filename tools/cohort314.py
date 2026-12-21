"""Keep the input denominator independent of whether a centre was ready or sent."""
from collections import defaultdict
from revision290_report import rows,write,check
from resume296_report import q
from phase313_report import summarize


def ring(t,j,events,log):
    # Reconstruct both the unbounded client observation and the bounded 310 ring independently.
    issued=iter(r for r in log if r["event"]=="accept")
    prev=None
    sent=frontier=0
    serial={}
    slots={}
    for e in events:
        if e["event"]=="send" and e["x"]:sent+=1
        if e["event"]=="position":
            newest=e["a"]
            serial[newest]=sent
            slots[newest%64]=(newest,sent)
        if e["event"]!="receipt":continue
        r=next(issued)
        nr=e["x"]
        occupant,count=slots[nr%64]
        if occupant==nr:frontier=count
        check(nr==r["value"] and r["serial"]==serial[nr] and (e["a"],e["b"],e["c"])==
              (sent,frontier,sent-frontier),"ring replay")
        t["ring"].append(dict(job=j,id=nr,step=e["step"],visit=r["visit"],latest=newest,
             occupant=occupant,overwritten=int(occupant!=nr),actual=r["serial"],known=frontier,
             sent=sent,extra_unknown=r["serial"]-frontier,gap=r["ns"]-prev if prev else -1))
        prev=r["ns"]
    check(next(issued,None) is None and frontier==sent,"feedback suffix")


def service(t,j,events):
    def take(name):return [r for r in t[name] if r["job"]==j]
    frames={f["sent"]:f for f in take("frame")}
    by_id={r["id"]:r for r in take("alignment")}
    windows={r["step"]:r for r in take("window")}
    orders={e["step"]:e for e in events if e["event"]=="order"}
    for p in take("path"):
        step=p["step"]
        f=frames.get(orders[step]["ns"]+p["send"]) if p["send"]>=0 else None
        check(bool(f)==(p["send"]>=0) and (not f or p["x"]==f["x"]==f["location"]),"wrong residence")
        w=windows[step]
        r=by_id[f["serial"]] if f else {}
        check(w["linked"]==int(bool(f)) and (not f or w["accepted"]==f["accepted"]),"arrival identity")
        timely=w["timely"]
        sim=int(p["sim"]>=0)
        check(w["joint"]==timely*sim,"joint criterion")
        t["residence"].append(dict(job=j,step=step,x=p["x"],phase=p["phase"],dwell=p["dwell"],
            gap=p["gap"],id=r.get("id",-1),origin=r.get("phase","missing"),changed=r.get("changed",0),
            send=p["send"],wire=r.get("wire",""),apply=p["apply"],sim=p["sim"],exit=p["exit"],
            next_service=p["send"]+r["gap"] if r else -1,margin=w["margin"],timely=timely,
            simulated=sim,joint=w["joint"],unloaded=w["unloaded"],status=p["action"],use=p["use"]))


def parse(row):
    return {k:int(x) if x.lstrip("-").isdigit() else x for k,x in row.items()}


def summarize_arm(t,out,families):
    tables={k:[parse(r) for r in rows(out/(k+".csv"))] for k in
            ("pipeline","alignment","fixed","attempt","residence","progress")}
    all_groups={name:list(zip(*pairs)) for name,pairs in families.items()}
    all_groups.update({j:{i:(j,)} for pairs in families.values() for pair in pairs for i,j in enumerate(pair)})
    for study,arms in all_groups.items():
        for arm,jobs in (arms.items() if isinstance(arms,dict) else enumerate(arms)):
            def take(k):return [r for r in tables[k] if r["job"] in jobs]
            tag=dict(study=study,arm=arm)
            whole=take("alignment")
            for origin in ("inside","before","after"):
                set_=[r for r in whole if r["phase"]==origin]
                if not set_:continue
                detail=[r for r in take("pipeline") if r["phase"]==origin]
                result=dict(**tag,phase=origin,**summarize(set_),
                    original=sum(r["original"] for r in set_),changed=sum(r["changed"] for r in set_),
                    slow_buffer=sum(r["wait"]>40000000 for r in detail),
                    shared=sum(r["centres"]>1 for r in detail),prior=sum(r["older"]>0 for r in detail))
                for k in ("prepare","dispatch","encode","wait","relative_flush","residual","older","centre_size","size"):
                    for name,p in (("p50",.5),("p95",.95),("max",1)):
                        result[k+"_"+name]=q([r[k] for r in detail],p)
                t["stages"].append(result)
            for cycle in (1,2):
                part=[r for r in take("attempt") if r["cycle"]==cycle]
                check(len(part)==7*len(jobs),"input count")
                result=dict(**tag,cycle=cycle,n=len(part),built=sum(r["saved"] for r in part),
                    before=sum(r["phase"]=="before" for r in part),changed=sum(r["changed"] for r in part),
                    awaits=sum(r["status"]=="awaiting" for r in part),missing=sum(r["id"]==-1 for r in part),
                    correction=sum(r["collision"]!="" for r in part),
                    later=sum(r["serial_gap"]!="" and r["serial_gap"]>0 for r in part))
                for k in ("send","apply","packet","use"):
                    values=[r[k] for r in part if r[k]>=0]
                    result[k+"_p50"]=q(values,.5)
                    result[k+"_p95"]=q(values,.95)
                for ms in (100,150,250,500):
                    result["by"+str(ms)]=sum(0<=r["use"]<=ms*1000000 for r in part)
                t["builds"].append(result)
            for section in (-1,1,2,3,4,5):
                part=[r for r in take("residence") if section<0 or r["phase"]==section]
                if section<0:check(len(part)==217*len(jobs),"visit count")
                vals={k:sum(r[k] for r in part) for k in ("unloaded","changed","timely","simulated","joint")}
                t["limit"].append(dict(**tag,phase=section,n=len(part),**vals,
                    sent=sum(r["id"]>0 for r in part),before=sum(r["origin"]=="before" for r in part),
                    both=sum(r["simulated"] and r["id"]>0 for r in part),
                    early=sum(r["timely"] and not r["simulated"] for r in part),
                    late=sum(r["simulated"] and r["id"]>0 and not r["timely"] for r in part),
                    uncertain=sum(r["margin"]!="" and abs(r["margin"])<=5000000 for r in part),
                    guarded=sum(r["joint"] and r["margin"]>5000000 for r in part),
                    ahead=sum(r["timely"] and r["next_service"]>=r["exit"] for r in part)))
            for s in (8,16,24,32):
                part=[r for r in take("fixed") if r["seconds"]==s]
                check(len(part)==len(jobs),"time coverage")
                t["capacity"].append(dict(**tag,seconds=s,sessions=len(part),**{
                    k:sum(r[k] for r in part) for k in ("visits","sent","timely","joint","guarded","used")}))
            progress=take("progress")
            t["inflight"].append(dict(**tag,n=len(progress),peak=max(r["low"] for r in progress),
                 upper=max(r["high"] for r in progress),busy=sum(r["low"]>=2 for r in progress),
                 residual=sum(r["low"]>=2 and r["unacked"]==0 for r in progress)))


def report(out,families):
    t=defaultdict(list)
    summarize_arm(t,out,families)
    write(t,out)
