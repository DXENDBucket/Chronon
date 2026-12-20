"""Offline verifier for #219. Aggregate work and ordered snapshots separately."""
from qa_pointer import sources_match
from collections import defaultdict
import json
import re
from statistics import mean

import cover219_runs as d
import loop214_report as prev
from loop214_report import check,read,write,cli

CORE={"aqu.a(Ldvi;I)V","aqu.a(Ldvi;)V","aqs.s()Z","aqs.t()V","aqb.a(JLapz;)V",
      "aqb.f()Z","aqb.a(Ldvi;)V","aqb.d(Lapz;)Z","aqb.e(Laqv;)V","aqb.l()V"}
NETWORK={"arq.a(Laqv;Ldcd;)V","arq.a(Laru;Laqu;Ldvi;)V","aqt.a()V"}
SECTIONS=("filter_ns","census_ns","shuffle_ns","simulation_ns","broadcast_ns")
SCENES=(("warm",0,128),("steady",128,640),("drain",640,768),("all",0,768))
MASK=(1<<64)-1


def coordinate(x,z):
    v=(x&0xffffffff)|((z&0xffffffff)<<32)
    v=((v^(v>>30))*0xbf58476d1ce4e5b9)&MASK
    v=((v^(v>>27))*0x94d049bb133111eb)&MASK
    return v^(v>>31)


def predict(xs,simulation,radius):
    """Independent flat-world model. No prediction during asynchronous transitions."""
    def square(n):
        return {(int(p//16)+i,j) for p in xs for i in range(-n,n+1) for j in range(-n,n+1)}
    ticking=square(radius)
    allowed=square(simulation)&ticking
    active={(x,z) for x,z in allowed if any((x*16+8-p)**2+(z*16+8-3.5)**2<128**2 for p in xs)}
    return (len(ticking),sum(coordinate(*p) for p in ticking)&MASK,len(allowed),len(active))


def gates(xs,view,sim):
    # Fit prompted by 0V. The entity-loaded square can restrict the set
    # before distance to the player or the block-ticking test is evaluated.
    count,key,near,inhabited=predict(xs,view,view+1)
    simulated=predict(xs,min(view,sim+1),view+1)[-1]
    return count,key,near,inhabited,simulated


def spatial(job,a,data):
    if not people(a) or not data: return
    view,sim=d.distances(a)
    for i in range(6):
        pos=([d.SECOND[a]]+list(d.MOVES))[i] if a=="T" else d.SECOND.get(a)
        xs=[12.5]+([] if pos is None else [pos+0.5])
        window=data[i*128:(i+1)*128]
        expected=gates(xs,view,sim)
        def layered(t):
            return (t["ticking"],t["footprint"]&MASK,t["near"],t["inhabited"],t["simulated"])==expected
        yield dict(job=job,window=i,model="gates",view=view,sim=sim,x2=xs[-1] if pos else "",
                   expected=expected[0],near=expected[2],inhabited=expected[3],active=expected[4],
                   matches=sum(map(layered,window)),last32=sum(map(layered,window[-32:])),
                   actual_last=window[-1]["ticking"],active_last=window[-1]["simulated"])
        # Hypotheses, not filters. Publish mismatches including transitions and
        # changes to client or server distance caps rather than excluding samples.
        for model,radius in (("view",view+1),("simulation",sim+1),("union",max(view,sim)+1)):
            expected=predict(xs,sim,radius)
            def matches(t):
                return (t["ticking"],t["footprint"]&MASK,t["near"],t["simulated"])==expected
            yield dict(job=job,window=i,model=model,view=view,sim=sim,x2=xs[-1] if pos else "",
                       expected=expected[0],near=expected[2],inhabited="",active=expected[3],
                       matches=sum(map(matches,window)),last32=sum(map(matches,window[-32:])),
                       actual_last=window[-1]["ticking"],active_last=window[-1]["simulated"])


def transitions(job,loop,data):
    """Offsets are from signal to the driver, not from packet delivery to Minecraft."""
    for i,x in enumerate(d.MOVES,1):
        start=i*128
        cells=data[start:start+128]
        times=loop[start:start+128]
        model=predict([12.5,x+0.5],6,7)
        wrong=[n for n,c in enumerate(cells,1)
               if (c["ticking"],c["footprint"]&MASK,c["near"],c["simulated"])!=model]
        row=dict(job=job,gate=start,target=x+0.5,misses=len(wrong),
                 last_mismatch=max(wrong,default=0),tail_matching=128-max(wrong,default=0),
                 max_loop_us=max(t["span"]-t["idle"]-t["yield_ns"] for t in times)/1000)
        for k in ("promoted","ready","sent","dropped","submitted","unloading"):
            events=[n for n,c in enumerate(cells,1) if c[k]]
            row[k]=sum(c[k] for c in cells)
            row[k+"_first"]=min(events,default=0)
            row[k+"_last"]=max(events,default=0)
        yield row


def people(a):
    if a in "BS": return []
    return ["ChrononTest"]+(["ChrononTwo"] if a in d.SECOND else [])


def validate_cover(data,loop):
    check(len(data)==len(loop)==768,"count")
    for i,(c,t) in enumerate(zip(data,loop,strict=True),1):
        check(i==c["step"] and all(v>=0 for k,v in c.items() if k not in ("order","footprint")),"index")
        check(c["holders"]>=c["ticking"]>=c["near"]>=c["inhabited"]>=c["simulated"] and
              c["spawned"]<=c["inhabited"],"funnel")
        check(c["sections"]==24*c["simulated"] and c["draws"]%3==0 and
              c["draws"]<=3*c["sections"] and max(c["block"],c["fluid"])<=c["draws"],"draws")
        # Cover is the second transformer. Its final split is after Loop.exit and
        # may span a preemption there. Only the first four phases are nested.
        check(sum(c[k] for k in SECTIONS[:-1])<=t["chunks_ns"] and
              sum(c[k] for k in SECTIONS)<=t["body"] and
              max(c["tracking_ns"],c["distance_ns"])<=t["span"],"nested clocks")
        check(c["holders"]>0 and c["ticking"]>0 and all(c[k]>0 for k in SECTIONS),"inner hooks")


def one(path,j,scene=None,*,second_positions=None,quiet=False):
    a=scene or j[-1]
    raw=(path/(j+".txt")).read_text()
    check(raw.splitlines()[:8]==prev.b.v.HEADER and raw.splitlines()[-1]=="All dimensions are saved" and
          ("Sprint completed" in raw)==(a in "SE") and "cells=128 put=20480,20480 pick=0,0" in raw and
          "cells=0 put=20480,20480 pick=20480,20480" in raw,"lifecycle")
    ps=people(a)
    hooks=set(map(int,(path/(j+"-hooks.txt")).read_text().split()))
    check(set(range(15 if ps else 13))<=hooks,"loop hooks")
    rows=read(path/(j+".csv.gz"))
    loop=read(path/(j+"-loop.csv.gz"))
    log=(path/(j+"-timing.txt")).read_text()
    check(log.count("LIVE measured 768")==log.count("READY 520")==1 and
          log.index("READY 520")<log.index("LIVE measured 768"),"start")
    requests=[]
    for who in ps:
        text=(path/(j+"-"+who+".txt")).read_text()
        check("Setting user: "+who in text and "Connecting to 127.0.0.1" in text,"client")
        username="Teleported "+who+" to "
        check(log.index(who+" joined the game")<log.index(username)<log.index("LIVE measured 768")
              <log.index(who+" left the game"),"session")
        positions=re.findall(username+r"([^\r\n]+)",log)
        xs=[12] if who=="ChrononTest" else [10]+(list(d.MOVES) if a=="T" else [d.SECOND[a]] if a in "HF" else [])
        xz=[(x+0.5,3.5) for x in xs]
        if who=="ChrononTwo" and second_positions is not None:
            xz=[(10.5,3.5),*second_positions]
        check(positions==[f"{x:.6f}, -60.000000, {z:.6f}" for x,z in xz],"positions")
        if a=="O": requests=prev.old.inspect(j,log,text,rows)
    if a!="O": check("REQUEST" not in log,"unexpected query")
    prev.validate(rows,loop,"S" if a in "SE" else "N",len(ps),requests)
    lines=(path/(j+"-sites.txt")).read_text().splitlines()
    data=[]
    if a=="U" or quiet:
        expected=[f"MOVE gate {i}" for i in range(128,768,128)] if a=="T" else []
        check(lines==expected and not (path/(j+"-cover.csv.gz")).exists(),"control")
    else:
        sites=[s.removeprefix("COVER site ") for s in lines if s.startswith("COVER site ")]
        check(len(sites)==len(set(sites)) and CORE<=set(sites)<=CORE|NETWORK and
              (not ps or NETWORK<=set(sites)),"coverage hooks")
        gates=[s for s in lines if s.startswith("MOVE")]
        check(gates==([f"MOVE gate {i}" for i in range(128,768,128)] if a=="T" else []),"gates")
        data=read(path/(j+"-cover.csv.gz"))
        validate_cover(data,loop)
        if ps:
            check(sum(c["simulated"] for c in data)>0 and sum(c["draws"] for c in data)>0,"no simulation")
        else: check(not any(c["simulated"] for c in data),"empty")
    return rows,loop,prev.b.disk(path,j,"GQ"),requests,data


def summarize(tables,j,result,*,default_space=True):
    rows,loop,stock,requests,data=result
    tables["stock"].append(stock)
    if requests: tables["requests"].extend(requests)
    prev.tables_for(tables,j,rows,loop)
    if not data: return
    if default_space:
        if people(j[-1]): tables["spatial"].extend(spatial(j,j[-1],data))
        if j.endswith("T"): tables["transitions"].extend(transitions(j,loop,data))
    for name,l,h in (*SCENES,*[(f"w{i}",128*i,128*i+128) for i in range(6)]):
        scan=data[l:h]
        times=loop[l:h]
        change=sum(a["footprint"]!=b["footprint"] for a,b in zip(scan,scan[1:]))
        v={"job":j,"scene":name,"n":len(scan),"sets":len({c["footprint"] for c in scan}),
           "changes":change,"orders":len({c["order"] for c in scan})}
        for k in scan[0]:
            if k.endswith("_ns"): v[k[:-3]+"_us"]=mean(x[k] for x in scan)/1000
            elif k not in ("step","order","footprint"): v[k]=mean(x[k] for x in scan)
        for k in ("chunks","unload","connection","player","task"):
            v[k+"_us"]=mean(x[k+"_ns"] for x in times)/1000
        v["loop_us"]=mean(x["span"]-x["idle"]-x["yield_ns"] for x in times)/1000
        tables["coverage"].append(v)


def names(schedule,scene=lambda j:j[-1]):
    files=[j+s for j in ["seedGI",*schedule] for s in (*prev.f.SUFFIX,"-south.bin")]
    for j in schedule:
        files.extend(j+s for s in ("-timing.txt","-hooks.txt","-loop.csv.gz","-sites.txt"))
        if scene(j)!="U": files.append(j+"-cover.csv.gz")
        files.extend(j+"-"+name+".txt" for name in people(scene(j)))
    return files


def metadata(path,files,schedule,inputs,scene=lambda j:j[-1]):
    m=prev.f.old.manifest(path,files)
    ref=json.loads((d.prev.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(m["jobs"]==schedule and sources_match(m["sources"],inputs) and m["snapshot"] and
          m["flags"]==d.lab.FLAGS and all(m["server"].get(k)==v for k,v in ref["server"].items()
          if k not in ("chronon.jar","compiler","sdk","counter.dll")),"inputs")
    if "reference" in m: check(m["reference"]==214 and m["snapshot"]==ref["snapshot"],"snapshot")
    # The local assets index differs from #214. Pin the SHA-1 specified by
    # the verified 1.21.1 version manifest. Keep both records immutable.
    def client(who):
        return dict(ref["clients"]["0M"][who],assets="50752437fc06162c9a4688a42a88313f3578c23b")
    check(m["clients"]=={j:{who:client(who) for who in people(scene(j))}
                         for j in schedule},"clients")
    return m


def report(root,out):
    path=root/"runs"
    metadata(path,names(d.JOBS),d.JOBS,d.sources())
    tables=defaultdict(list)
    tables["stock"].append(prev.old.seed(path))
    for j in d.JOBS:
        summarize(tables,j,one(path,j))
    for i in range(3):
        arm={r["job"][-1]:r for r in tables["coverage"] if r["job"][0]==str(i) and r["scene"]=="steady"}
        for a,b in ("NM","MF","NF"):
            tables["pairs"].append(dict(group=i,before=a,after=b,
                **{k:arm[b][k]-arm[a][k] for k in ("loop_us","holders","ticking","simulated","draws",
                    "saveChecks","chunks_us","filter_us","simulation_us","unload_us","connection_us")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
