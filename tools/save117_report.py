"""Track outcome and observation differences independently."""
from save117_runs import load,compare,check
from off92_report import write,cli


def audit(runs):
    columns=[prefix+field for prefix in ("a_","b_") for field in
             ("press","pipe","before","entering","leaving","input","progress","out","cool")]
    summary=[]
    pairs=[]
    first=[]
    for name,rows in runs.items():
        for k in range(14,41):
            frame=rows[(k-13)*1024:(k-12)*1024]
            ranks=sorted([r[key] for r in frame for key in ("before","after") if r[key]])
            check(ranks==list(range(1,len(ranks)+1)),"rank gap")
            check(all(r["after"]==r["before"]+1 and r["entering"]==r["leaving"]+1
                      for r in frame if r["before"]),"effect")
            summary.append(dict(job=name,step=k,time=frame[0]["time"],turns=frame[0]["turns"],
                live=frame[0]["eligible"],bulk=frame[0]["bulk"],updated=sum(r["updated"] for r in frame),
                hopper_first=sum(0<r["pipe"]<r["press"] for r in frame),
                order_match=sum(r["press"]==2*r["id"]+1 and r["pipe"]==2*r["id"]+2 for r in frame),
                made=sum(bool(r["after"]) for r in frame),output=sum(r["out"] for r in frame),
                extra=sum(r["entering"]>1 for r in frame)))
    for a,b in (("live","host"),("live","direct"),("host","direct")):
        seen=set()
        for k in range(14,41):
            part=slice(1024*(k-13),1024*(k-12))
            left=runs[a][part]
            right=runs[b][part]
            deltas=[compare(p,c) for p,c in zip(left,right,strict=True)]
            pairs.append(dict(left=a,right=b,step=k,**{key:sum(t[key] for t in deltas) for key in deltas[0]}))
            for key in deltas[0]:
                if key not in seen:
                    i=next((i for i,t in enumerate(deltas) if t[key]),None)
                    if i is not None:
                        seen.add(key)
                        first.append(dict(left=a,right=b,step=k,kind=key,station=i,
                                      **{prefix+field:r[field] for prefix,r in (("a_",left[i]),("b_",right[i]))
                                        for field in ("press","pipe","before","entering","leaving","input","progress","out","cool")}))
        for key in sorted(set(deltas[0])-seen):
            first.append(dict(left=a,right=b,step=-1,kind=key,station=-1,
                         **{field:"" for field in columns}))
    return dict(summary=summary,pairs=pairs,first=first)


def comparisons(root):
    from save117_runs import JOBS,repeat,state,source
    from itertools import combinations
    raw=repeat(root)
    disk=source.unpack(root/"runs",JOBS[1])
    for j in JOBS[2:]:
        check(all(state(r)==state(disk[r["id"]]) for r in raw[j][:1024]),"repeated reload")
        for start in range(1024,len(raw[j]),1024):
            frame=raw[j][start:start+1024]
            check(frame[0]["turns"]==frame[0]["bulk"]==frame[0]["fast"]==0,"unexpected admission")
            ordered=sorted((r for r in frame if r["before"]),key=lambda r:r["press"])
            check(all(r["press"]>0 and r["before"]==2*i+1 and
                      r["entering"]==1+int(0<r["pipe"]<r["press"]) for i,r in enumerate(ordered)),
                  "actual dispatch order")
            ranks=sorted(r[key] for r in frame for key in ("before","after") if r[key])
            check(ranks==list(range(1,len(ranks)+1)) and all(
                (r["after"]==r["before"]+1 and r["entering"]==r["leaving"]+1)
                if r["before"] else not r["after"] for r in frame),"cold events")
    results=[]
    for a,b in combinations(JOBS[2:],2):
        group=a[-1]+b[-1]
        if group=="CP":
            group="PC"
        for step in range(13,41):
            part=slice((step-13)*1024,(step-12)*1024)
            left,right=raw[a][part],raw[b][part]
            delta=[compare(x,y) for x,y in zip(left,right,strict=True)]
            results.append(dict(pair=group,a=a,b=b,step=step,
               **{k:sum(t[k] for t in delta) for k in delta[0]},
               direct=sum(r["turns"] for r in (left[0],right[0])),
               first=sum(0<r["pipe"]<r["press"] for r in left),
               delta_hits=left[0]["fast"],made=sum(bool(r["after"]) for r in left),
               active=sum(r["updated"] for r in left),eligible=left[0]["eligible"]))
    return results


def report(root,out):
    write(dict(**audit(load()),controls=comparisons(root)),out)


if __name__=="__main__":
    cli(report)
