"""Use matched windows at each actual save request; preserve delays and right censoring."""
from native109_runs import trace,next_clear,check
from off92_report import cli,write,stats


def episodes(rows,start,stop,width):
    check(start>0 and stop<len(rows) and width>0 and width%8==0,"windows")
    recovered=next_clear(rows,stop)
    events,windows,details=[],[],[]
    for i in range(start,stop):
        r=rows[i]
        if not r["saves"]:
            continue
        check(start<=i-width and i+width<=stop,"partial episode")
        before=rows[i-1]
        events.append(dict(step=i,saves=r["saves"],ms=r["wall_ns"]/1e6,encodes=r["encodes"],
            submitted=r["issued"]-before["issued"],prior=before["outstanding"],
            pending=r["outstanding"],debt_ms=r["debt"]/1e6,recovered_at=recovered[i],
            ticks_after=recovered[i]-i if recovered[i]>=0 else -1))
        for name,a,b in (("pre",i-width,i),("post",i,i+width)):
            sample=rows[a:b]
            windows.append(dict(step=i,window=name,start=a,stop=b,**stats(sample),
                span_ns=rows[b]["begin_ns"]-rows[a]["begin_ns"],
                work_ns=sum(s["wall_ns"] for s in sample),
                submitted=sample[-1]["issued"]-rows[a-1]["issued"],
                completed=sample[-1]["completed"]-rows[a-1]["completed"],
                **{k:sum(s[k] for s in sample) for k in ("encode_ns","encodes","overlap","possible")},
                **{"max_"+k:max(s[k] for s in sample) for k in ("debt","outstanding","qin","qout")}))
            for s in sample:
                details.append(dict(event=i,offset=s["step"]-i,**{k:s[k] for k in (
                    "step","wall_ns","blocks_ns","saves","made","added","encode_ns","encodes",
                    "debt","issued","completed","outstanding","overlap","possible")}))
    return dict(summary=events,windows=windows,details=details)


def report(root,out):
    data=episodes(trace(),121,12281,80)
    check(len(data["summary"])==2,"events")
    write(data,out)


if __name__=="__main__":
    cli(report)
