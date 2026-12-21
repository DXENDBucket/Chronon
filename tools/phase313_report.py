"""Place every centre in the actual traveller's service order, including repeat visits."""
from bisect import bisect_right
from collections import defaultdict
from resume296_report import q,check,write,cli,rows


def index(records,field):
    result={(r["job"],int(r[field])):r for r in records}
    check(len(records)==len(result),"duplicate identity")
    return result


def join(series,passes,frames,batches,trace):
    services=defaultdict(list)
    for r in passes:
        if r["player"]=="away":services[r["job"]].append(r)
    normal={j:[int(r["ns"]) for r in rs if not int(r["extra"])] for j,rs in services.items()}
    clock={j:[int(r["ns"]) for r in rs] for j,rs in services.items()}
    fs,bs,ts=index(frames,"serial"),index(batches,"id"),index(trace,"id")
    check(fs.keys()==bs.keys() and ts.keys()<=fs.keys(),"stream membership")
    for j,rs in services.items():
        check(all(a<b for a,b in zip(clock[j],clock[j][1:])),"service order")
    for key,f in fs.items():
        j,i=key
        b=bs[key]
        s,step=int(f["sent"]),int(f["step"])
        k=bisect_right(clock[j],s)-1
        check(k>=0,"service not begun")
        r=services[j][k]
        check(int(r["ns"])<=s<=int(r["ns"])+int(r["duration"]) and
              int(r["step"])==step==int(b["step"]) and int(r["extra"])==int(b["extra"]) and
              int(f["x"])==int(b["x"]) and int(b["application"])==int(f["epoch"]),"pass identity")
        if int(b["extra"]):
            idx=bisect_right(normal[j],s)
            nxt=normal[j][idx]
            upcoming=services[j][bisect_right(clock[j],nxt)-1]
            phase="before" if int(upcoming["step"])==step else "after"
            base=nxt if phase=="before" else normal[j][idx-1]
            check(step<=768 and int(upcoming["step"]) in (step,step+1) and
                  int(services[j][bisect_right(clock[j],base)-1]["step"])==step,"adjacent tick")
        else:
            phase="inside"
            base=nxt=int(r["ns"])
        offset=s-base
        gap=nxt-s
        rt=int(b["roundtrip"])
        sample=ts.get(key)
        wire=near=handoff=""
        if sample:
            check(all(int(sample[c])==int(b[c]) for c in ("step","x","extra")) and
                  int(sample["wall"])==int(f["epoch"])-int(b["sent"]),"wrong client stamp")
            wire=int(sample["wire"])
            near=wire-gap
            handoff=int(sample["handoff"])
        yield dict(series=series,job=j,id=i,x=int(f["x"]),step=step,visit=int(f["visit"]),
            phase=phase,offset=offset,gap=gap,wire=wire,relative=near,feedback=rt,
            reply_gap=rt-gap,handoff=handoff,wall=int(f["epoch"])-int(b["sent"]))


def summarize(group):
    timed=[r for r in group if r["wire"]!=""]
    result=dict(n=len(group),detail=len(timed),slow=sum(r["wire"]>40000000 for r in timed),
                near=sum(abs(r["relative"])<=5000000 for r in timed),
                early=sum(r["reply_gap"]<0 for r in group))
    for field in ("gap","wire","relative","feedback","reply_gap","handoff","wall"):
        values=[r[field] for r in group if r[field]!=""]
        for label,p in (("p50",.5),("p95",.95)):result[field+"_"+label]=q(values,p)
    return result


def report(root,out):
    t=defaultdict(list)
    for n in (310,311):
        def data(k):return rows(root.parent/str(n)/(k+".csv"))
        # 311 calls the 310 auditor. Its 'series' field is still 310. Never mix the two runs.
        line=list(join(n,data("pass"),data("frame"),[a for a in data("batch") if a["series"]=="310"],data("transit")))
        t["alignment"].extend(line)
        for phase in ("inside","before","after"):
            part=[r for r in line if r["phase"]==phase]
            for detail in (0,1):
                batch=[r for r in part if (r["wire"]!="")==bool(detail)]
                if batch:t["timing"].append(dict(series=n,phase=phase,**summarize(batch)))
    write(t,out)


if __name__=="__main__":cli(report)
