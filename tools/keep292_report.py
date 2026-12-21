"""Collect active and recovery work from the full server and account for all copies."""
from collections import defaultdict
import keep292_runs as d
from revision290_report import rebuild,rows,write,check,cli,read,prev

PAIRS=[(f"{i}BM",f"{i+1}BM") for i in range(0,8,2)]
FAMILIES={"closed":PAIRS[:3],"original":PAIRS[3:]}


def storage(tables,j,path):
    data=d.receipt(path,j)
    for store in {r["store"] for r in data}:
        check([int(r["phase"]) for r in data if r["store"]==store]==list(range(-1,13)),"coverage")
    for w in range(-1,13):
        selected=[r for r in data if int(r["phase"])==w]
        def total(k):return sum(int(r[k]) for r in selected)
        values={k:total(k) for k in ("reads","hits","copy","miss","writes","prepare","retained","weight",
                                    "evict","late","oversize","returned","mismatch","write_ns")}
        check(values["hits"]<=values["reads"] and values["retained"]<=values["writes"],"copies")
        if d.mode(j)=="off":check(not (values["hits"] or values["retained"] or values["copy"]),"off")
        tables["storage"].append(dict(job=j,phase=w,mode=d.mode(j),**values,
            peak=max(int(r["peak"]) for r in selected),slowest=max(int(r["max_prepare"]) for r in selected)))


def group(tables,root,out,label,jobs,arm):
    def pick(key):
        return [v for v in rows(out/(key+".csv")) if v["job"] in jobs]
    data,traffic,views,attempts,late,open_at=map(pick,("window","storage","bricks","action","after","clear"))
    active=[]
    for j in jobs:
        def fetch(k):return read(root/"runs"/f"{j}-{k}.csv.gz")
        active+=prev.prior.split(fetch("loop"),fetch("cover"))
    check(len(attempts)==14*len(jobs) and len(data)==217*len(jobs) and len(active)==768*len(jobs),"scale")
    def sumof(source,key):return sum(int(v[key]) for v in source)
    for phase in range(-1,6):
        batch=[v for i,v in enumerate(active) if phase==-1 or (i%768)//128==phase]
        subset=[v for v in data if phase==-1 or int(v["phase"])==phase]
        paid=[v for v in traffic if int(v["phase"]) in (range(6) if phase==-1 else [phase])]
        tables["groups"].append(dict(study=label,arm=arm,phase=phase,**prev.metrics(batch),
            visits=len(subset),**{k:sumof(subset,k) for k in ("unloaded","joint","timely","get_ns")},
            centres=sum(int(v["sim"])>=0 for v in subset),
            safe=sum(int(v["joint"]) and int(v["margin"])>5000000 for v in subset),
            **{"store_"+k:sumof(paid,k) for k in ("reads","hits","copy","miss","writes","prepare",
                "retained","weight","evict","returned","write_ns")}))
    for phase,indices in (("before",[-1]),("input",range(6)),("after",range(6,12)),("close",[12])):
        sample=[v for v in traffic if int(v["phase"]) in indices]
        tables["service"].append(dict(study=label,arm=arm,period=phase,
            **{k:sumof(sample,k) for k in ("reads","hits","copy","miss","writes","prepare","retained",
                                          "weight","evict","oversize","returned","write_ns")},
            peak=max(int(v["peak"]) for v in sample),slowest=max(int(v["slowest"]) for v in sample)))
    for cycle in (3,4):
        part=[v for v in attempts if int(v["z"])==cycle]
        tables["construction"].append(dict(study=label,arm=arm,cycle=cycle-2,n=len(part),
            built=sumof(part,"saved"),waiting=sum(v["status"]=="awaiting" for v in part),
            late=sum(int(v["packet"])>=int(v["exit"]) for v in part),
            **{f"by{k}":sum(0<=int(v["use"])<=1_000_000*k for v in part) for k in (250,500,1000)}))
    for dwell,gap in ((1,4),(1,8),(2,8),(2,16),(16,128)):
        q=[v for v in data if int(v["dwell"])==dwell and int(v["revisit"])==gap]
        check(q,"return group")
        tables["contrast"].append(dict(study=label,arm=arm,dwell=dwell,gap=gap,n=len(q),
            **{k:sumof(q,k) for k in ("unloaded","timely","joint","get_ns")},
            sent=sum(int(v["send"])>=0 for v in q),sim=sum(int(v["sim"])>=0 for v in q),
            safe=sum(int(v["joint"]) and int(v["margin"])>5000000 for v in q)))
    blocking=max(data,key=lambda v:int(v["get_ns"]))
    tables["longest"].append(dict(study=label,arm=arm,job=blocking["job"],step=blocking["step"],
        x=blocking["x"],get_ns=blocking["get_ns"],
        apply_ns=max(int(v["elapsed"])-int(v["margin"]) for v in data if v["margin"]),
        handle_ns=max(int(v["handled"]) for v in attempts),
        last_unload=max(int(v["last"]) for v in open_at if v["metric"]=="unload")))
    opened=[v for v in open_at if v["metric"]=="open"]
    tables["end"].append(dict(study=label,arm=arm,frames=sumof(views,"frames"),left=sumof(views,"left"),
        built=sumof(views,"built"),tail=sumof(late,"alloc"),last=max(int(v["last"]) for v in opened),
        stopping=sumof(opened,"at_stop"),peak=max(int(v["maximum"]) for v in opened)))


def report(root,out):
    rebuild(root,out,d,["retain.csv"],d.gate,storage)
    tables=defaultdict(list)
    for label,pairs in FAMILIES.items():
        for side in (0,1):group(tables,root,out,label,[p[side] for p in pairs],side)
    group(tables,root,out,"shadow",["8BM"],0)
    for j in d.JOBS:group(tables,root,out,j,[j],0)
    for label,partners in FAMILIES.items():
        for a,b in [(label,label),*partners]:
            def service(study,side):
                only,=[v for v in tables["service"] if v["study"]==study and v["arm"]==side and v["period"]=="input"]
                return only
            control=service(a,0)
            candidate=service(b,int(a==b))
            unit=control["miss"]/control["reads"]
            subtotal=sum(candidate[k] for k in ("miss","copy","prepare"))
            ceiling=unit*candidate["reads"]-candidate["miss"]-candidate["copy"]
            tables["allowance"].append(dict(study=label,left=a,right=b,
                base_ns=control["miss"],new_ns=subtotal,base_per_read=unit,
                new_per_read=subtotal/candidate["reads"],target_per_write=ceiling/candidate["retained"],
                actual_per_write=candidate["prepare"]/candidate["retained"]))
    write(tables,out)


if __name__=="__main__":cli(report)
