"""All scheduled inputs, including missing replacements, late packets and rejected uses."""
from collections import defaultdict,Counter
from unittest.mock import patch
import rush316_runs as d
import flush314_report as prior
from flush314_report import first,prev,core,window,v,check,write,cli,items,cohort314

FAMILIES={"ordinary":prev.old.PAIRS[:3]}
SCHEDULE={i:3 if i<=7 else 4 for i in range(1,16) if i!=8}
for origin,z in ((141,5),(205,7)):
    for offset in (0,1,2,3,8,9,10):SCHEDULE[origin+offset]=z


def trigger(f,seen):
    n=f["visit"]
    if f["location"]!=f["x"] or not f["accepted"] or n not in SCHEDULE or n in seen:return 0
    seen.add(n)
    return SCHEDULE[n]


def actions(t,j,path,events):
    first.scheduled_actions(t,j,path,events,SCHEDULE,trigger)
    commands=items(events,"order")
    for i,z in SCHEDULE.items():
        if z<=4:continue
        a,b=commands[i-1:i+1]
        check(a["step"]>=641 and b["step"]==a["step"]+1 and
              a["x"]==32*((i-141)%8+1+(4 if (i-141)%64>=8 else 0)),"challenge layout")


def inspect(t,j,path):
    prior.inspect(t,j,path,316)
    # Keep the historical 14-action denominator in build.csv. path and fixed include all real effects.
    extra=[a for a in t["action"] if a["job"]==j and a["z"]>4]
    check(len(extra)==14,"challenge input")
    t["action"][:]=[a for a in t["action"] if a["z"]<=4]
    t["rush"].extend(extra)
    def keyed(k,field):return {a[field]:a for a in t[k] if a["job"]==j}
    attempts=keyed("attempt","visit")
    windows=keyed("residence","step")
    flights={(a["kind"],a["value"]):a for a in t["flight"] if a["job"]==j}
    orders=items(v.parse(path/f"{j}-visit.csv.gz"),"order")
    for a in extra:
        i=a["visit"]
        r=attempts[i]
        w=windows[a["step"]]
        stop=a["exit"]
        post=flights.get((2,a["seq"]))
        if a["seq"]>=0:check(post and post["step"]<=1000,"missing use handoff")
        check(r["id"]==-1 or w["id"]==r["id"],"unexpected trigger rank")
        check(a["status"]==w["status"] and (not a["saved"] or
            0<=a["ack"]<=a["packet"]<=a["use"]<=a["handled"] and a["server_x"]==a["client_x"]),"authority")
        issued=post["start"]-orders[i-1]["ns"] if post else -1
        t["challenge"].append(dict(**r,zone="near" if a["x"]<=128 else "far",sim=w["sim"],
            timely=w["timely"],joint=w["joint"],margin=w["margin"],posted=issued,
            on_server=int(post is not None and issued<stop),in_handler=int(0<=a["packet"]<stop),
            completed=int(0<=a["use"]<stop),late=int(a["use"]>=stop),
            in_time_ack=int(0<=a["ack"]<stop),different=int(a["status"]!="missing" and a["server_x"]!=a["client_x"])))
    obstruction(t,j,path)


def overlap(interval,unload,window):
    """Inclusion/exclusion inside one enclosing main-thread interval, without summing nested calls."""
    check(0<=unload<=interval and 0<=window<=interval,"not one interval")
    return max(0,window+unload-interval)


def obstruction(t,j,path):
    events=v.parse(path/f"{j}-visit.csv.gz")
    orders=items(events,"order")
    arrivals={(e["x"],e["b"]):e for e in items(events,"posted") if e["x"] in (1,2)}
    receipts={e["x"]:e for e in items(events,"receipt")}
    posts={e["a"]:e for e in items(events,"runPacket")}
    loop=core.read(path/f"{j}-loop.csv.gz")
    laps=defaultdict(list)
    for a in core.read(path/f"{j}-lap.csv.gz"):laps[a["step"]].append(a)
    sends={i:r for i,r in enumerate((e for e in items(events,"send") if e["x"]),1)}
    for r in t["challenge"]:
        if r["job"]!=j or not r["on_server"]:continue
        i=r["visit"]
        start,end=orders[i-1:i+1]
        a,=[a for a in t["rush"] if a["visit"]==i and a["job"]==j]
        use=arrivals[2,a["seq"]]
        ack=arrivals[1,r["current"]]
        called=posts[use["a"]]
        received=receipts[r["current"]]
        send=sends[r["id"]]
        row=loop[end["step"]-1]
        check(send["step"]==end["step"]==row["step"] and start["ns"]<=send["ns"]<=use["ns"]<end["ns"]
              and use["ns"]-start["ns"]==r["posted"] and
              ack["ns"]<=use["ns"]<=called["ns"]<=start["ns"]+r["packet"] and
              ack["ns"]<=received["ns"]<=called["ns"],"request ordering or interval")
        lead=end["ns"]-use["ns"]
        worlds=laps[end["step"]]
        check(len(worlds)==3,"missing world")
        counts={k:sum(a[k] for a in worlds) for k in ("polls","refused","gen","waiting","unload","width")}
        t["obstruction"].append(dict(job=j,visit=i,tick=end["step"],arm=r["arm"],status=r["status"],
            position=r["current"],required=r["required"],changed=r["changed"],span=row["span"],
            unload=row["unload_ns"],lead=lead,cover=overlap(row["span"],row["unload_ns"],lead),
            ack_entry=ack["ns"]-start["ns"],use_entry=r["posted"],exit=r["exit"],
            ack_main=received["ns"]-start["ns"],use_main=called["ns"]-start["ns"],packet=r["packet"],
            queue=called["ns"]-use["ns"],after=called["ns"]-end["ns"],allocated=row["alloc"],
            attempts=counts["polls"],refused=counts["refused"],generation=counts["gen"],
            waiting=counts["waiting"],unloaded=counts["unload"],width=counts["width"]))


def partial(path,j):
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    inspect(t,j,path)
    print(j,t["bricks"][0],Counter((r["phase"],r["status"],r["completed"]) for r in t["challenge"]),flush=True)


def report(root,out):
    with patch.object(core,"actions",actions):
        prev.old.compare(root,out,d,FAMILIES,["holes.csv.gz","intent.csv.gz","transit.csv.gz","machine.csv.gz"],inspect)
    with patch.object(prev.old,"FAMILIES",FAMILIES):prev.paired(out)
    cohort314.report(out,FAMILIES)
    results=[]
    rows=[cohort314.parse(r) for r in core.rows(out/"challenge.csv")]
    for name,jobs in [("ordinary",d.JOBS),*((j,[j]) for j in d.JOBS)]:
        for arm in sorted({int(d.early(j)) for j in jobs}):
            for zone in ("all","near","far"):
                part=[r for r in rows if r["job"] in jobs and r["arm"]==arm and (zone=="all" or r["zone"]==zone)]
                results.append(dict(study=name,arm=arm,zone=zone,n=len(part),
                     **{k:sum(r[k] for r in part) for k in ("changed","timely","joint","on_server","in_handler",
                          "completed","late","saved","in_time_ack","different")},
                     tried=sum(r["id"]!=-1 for r in part),prior_sim=sum(0<=r["sim"]<r["packet"] for r in part),
                     **{k:sum(r["status"]==k for r in part) for k in ("missing","reach","awaiting")}))
    write({"score":results},out)


if __name__=="__main__":cli(report)
