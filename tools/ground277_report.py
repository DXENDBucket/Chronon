"""Compare first legal builds in all pairs, including late or refused uses."""
from collections import defaultdict
import csv
import ground277_runs as d
from layer276_report import old,proofs,extras,check,cli,prior

PAIRS=[("0BM","1BM"),("2BM","3BM"),("4BM","5BM"),("6EM","7EM")]


def audit(tables,j,path,result):
    old.audit(tables,j,path,result,expected_inline=False)
    proofs(tables,j,path,enabled=bool(int(j[0])%2),monitor=False)


def compare(root,out):
    def load(name):
        with (out/(name+".csv")).open(encoding="ascii") as f:return list(csv.DictReader(f))
    def key(name):
        data=load(name)
        idx={(v["job"],v["x"]):v for v in data}
        check(len(data)==len(idx)==7*len(d.JOBS),name)
        return idx
    actions,causes,cells,packets,gaps=map(key,("action","reason","cells","packet","gaps"))
    tables=defaultdict(list)
    for a,b in PAIRS:
        for x in map(str,range(32,225,32)):
            def one(j):
                entry,why,cell,pkt=[q[j,x] for q in (actions,causes,cells,packets)]
                placed=int(entry["saved"])
                check(why["saved"]==pkt["saved"]==entry["saved"] and
                      why["status"]==pkt["status"] and int(entry["server"])>=-1 and
                      (int(entry["server"])!=-1)==bool(placed) and
                      entry["prediction"]=="0","survival chain")
                return dict(status=why["status"],kind=why["kind"],served=int(cell["served"]),
                    apply=int(entry["apply"]),send=int(entry["send"]),sim=int(entry["sim"]),
                    ack=int(pkt["ack"]),packet=int(pkt["packet"]),use=int(entry["server"]),
                    depart=int(pkt["cut"]),saved=placed)
            left,right=one(a),one(b)
            tables["pairs"].append(dict(control=a,layer=b,x=x,change=right["saved"]-left["saved"],
                 **{"off_"+k:v for k,v in left.items()},**{"on_"+k:v for k,v in right.items()}))
    groups=load("groups")
    for g in groups:
        jobs=[j for j in d.JOBS if j[1]==g["scan"] and int(j[0])%2==int(g["layer"])]
        items=[r for r in actions.values() if r["job"] in jobs]
        check(len(items)==int(g["attempts"]),"unconditional denominator")
        for t in (100,250,500,1000,5000):
            limit=t*1_000_000
            reached=defaultdict(int)
            for item in items:
                key=item["job"],item["x"]
                # Cumulative milestones, not mutually exclusive causes of the elapsed time.
                seq=[("ready",int(gaps[key]["ready"])),("send",int(item["send"])),
                     ("apply",int(item["apply"])),("called",int(item["called"])),
                     ("packet",int(packets[key]["packet"])),("server",int(item["server"]))]
                times=[ns for _,ns in seq if ns>=0]
                check(len(times)==5+int(item["saved"]) and times==sorted(times),"milestone order")
                for name,ns in seq:
                    reached[name]+=int(0<=ns<=limit)
                reached["sim"]+=int(0<=int(item["sim"])<=limit)
            check(reached["server"]<=reached["packet"]<=reached["apply"]<=len(items),"milestones")
            tables["deadlines"].append(dict(scan=g["scan"],layer=g["layer"],ms=t,attempts=len(items),**reached))
    for j in d.JOBS:
        read=lambda k:old.prev.read(root/"runs"/f"{j}-{k}.csv.gz")
        active=prior.split(read("loop"),read("cover"))
        late=read("tail247")
        for i in range(0,768,128):
            segment=late[i:i+128]
            tables["tail"].append(dict(job=j,start=i+1,end=i+128,alloc=sum(r["alloc"] for r in segment),
                         peak=max(r["alloc"] for r in segment),span=sum(r["span"] for r in segment)))
        top=max(active,key=lambda v:v["work"])
        k=top["step"]
        # Attach the exact request only if it belongs to this slow interval.
        first=next((q for q in gaps.values() if q["job"]==j and int(q["step"])+1==k),None)
        tables["slow"].append(dict(job=j,step=k,work=top["work"],player=top["player"],unload=top["unload"],
            outside=top["outside"],engine=top["engine"],rest=top["rest"],park=top["park_ns"],
            x=first["x"] if first else "",get_ns=first["get_ns"] if first else ""))
    old.prev.write(tables,out)


def report(root,out):
    jobs=d.JOBS
    old.prev.report(root,out,d,lambda _:[],extras(jobs),audit)
    tables=defaultdict(list)
    prior.contrasts(tables,277,{j:root/"runs" for j in jobs},PAIRS)
    old.prev.write(tables,out)
    old.vertical(root,out,jobs)
    old.aggregate(root,out,PAIRS,"layer")
    compare(root,out)


if __name__=="__main__":cli(report)
