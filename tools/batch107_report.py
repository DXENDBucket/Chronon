"""Account for delivery, refill and synchronous encoding without mixing in throttle delays."""
import hashlib
import json
import re
import batch107_runs as d
from off92_report import check,old,measure,write,cli,stats,BUDGET


def read(root,driver=d):
    path=root/"runs"
    names=[j+"-"+suffix for j in driver.JOBS for suffix in ("ticks.csv.gz","clock.csv.gz","encode.csv.gz","gc.txt")]
    meta=old.manifest(path,names)
    ref=json.loads((d.base.EXP/"runs/manifest.json").read_text())
    check(meta["sources"]==driver.sources() and meta["flags"]==d.FLAGS and meta["properties"]==d.lab.PROPS
          and meta["jars"]["A"]==ref["jars"]["A"] and meta["java"].split()==ref["java"].split()
          and meta["jobs"]==list(driver.JOBS) and meta["plans"]=={j:list(c) for j,c in driver.JOBS.items()},"environment")
    for j,c in driver.JOBS.items():
        check(hashlib.sha256(driver.bench(c).encode()).hexdigest()==meta["generated"][j],"code")
        def get(key):
            return d.h.host.records(path/f"{j}-{key}.csv.gz")
        costs=meta["extra"][j]["costs"]
        check([x[:2] for x in costs]==[[kind,c[0]] for kind in ("CERT60","RELEASE60")],"cost")
        rows=list(d.annotate(get("ticks"),c))
        gc=(path/f"{j}-gc.txt").read_text(encoding="utf8").splitlines()
        yield j,c,rows,get("clock"),get("encode"),gc,sum(x[-1] for x in costs)


def clocks(clock,lines):
    check(len(clock)==2 and clock[0]["up_ms"]<clock[1]["up_ms"] and
          all(0<=r["lo_ns"]<=r["hi_ns"] for r in clock),"brackets")
    lo=max(r["lo_ns"]-(r["up_ms"]+1)*1000000 for r in clock)
    hi=min(r["hi_ns"]-r["up_ms"]*1000000 for r in clock)
    check(hi>=lo,"uptime alignment")
    for line in lines:
        m=re.fullmatch(r"\[(\d+)ns\] GC\((\d+)\) Pause (.+) ([\d.]+)ms",line)
        check(m is not None,"gc")
        end=int(m[1])
        width=round(float(m[4])*1000000)
        yield dict(cycle=int(m[2]),begin_lo=end-width+lo,begin_hi=end-width+hi,
                   end_lo=end+lo,end_hi=end+hi,pause_ns=width)


def overlay(rows,encodes,pauses):
    check(len(rows)>0 and pauses,"support")
    counts={}
    for e in encodes:
        check(0<=e["step"]<=len(rows) and 0<=e["x"]<4 and 0<=e["z"]<4 and
              0<=e["begin_ns"]<=e["end_ns"] and e["inside"] in (0,1),"encode")
        if e["inside"]:
            t=rows[e["step"]]
            check(t["begin_ns"]<=e["begin_ns"]<=e["end_ns"]<=t["begin_ns"]+t["wall_ns"],"inside")
            counts.setdefault(e["step"],[]).append(e["end_ns"]-e["begin_ns"])
    for r in rows:
        work=counts.get(r["step"],[])
        check(len(work)==r["encodes"] and sum(work)==r["encode_ns"]<=r["wall_ns"],"charge")
        a,b=r["begin_ns"],r["begin_ns"]+r["wall_ns"]
        r["possible"]=sum(p["end_hi"]>a and p["begin_lo"]<b for p in pauses)
        r["overlap"]=sum(p["end_lo"]>a and p["begin_hi"]<b for p in pauses)
        r["outstanding"]=r["issued"]-r["completed"]
    check(rows[-1]["pending"]==0,"drained")


def tables(root,driver=d):
    outputs={k:[] for k in ("summary","windows","cycles","spikes","pauses","lifecycle")}
    for j,c,rows,clock,encode,gc,setup in read(root,driver):
        n,stacks,floor=c
        pauses=list(clocks(clock,gc))
        overlay(rows,encode,pauses)
        start=121
        stop=start+((len(rows)-start-8)//40)*40
        sample=rows[start:stop]
        info,w,cycles=measure(j,rows,n,start,stop,setup)
        info.update(n=n,stacks=stacks,floor=floor,encodes=sum(t["encodes"] for t in sample),
                    encoding_ms=round(sum(t["encode_ns"] for t in sample)/1e6,3),
                    no_pause_slow=sum(not t["possible"] and t["wall_ns"]>BUDGET for t in sample),
                    possible=sum(bool(t["possible"]) for t in sample),overlap=sum(bool(t["overlap"]) for t in sample),
                    max_writes=max(t["outstanding"] for t in sample))
        outputs["summary"].append(info)
        outputs["windows"].extend(w)
        outputs["cycles"].extend(cycles)
        outputs["pauses"].extend(dict(job=j,**p) for p in pauses)
        outputs["spikes"].extend(dict(job=j,formal=int(start<=r["step"]<stop),
            **{key:r[key] for key in ("step","made","wall_ns","blocks_ns","encode_ns","encodes","added",
                    "saves","issued","completed","possible","overlap","pending")}) for r in rows
            if r["wall_ns"]>BUDGET or r["added"] or r["encodes"] or r["saves"])
        last=rows[-1]
        check(sum(t["made"] for t in rows)==n*64*stacks and sum(t["added"] for t in rows)==n*64*(stacks-1),"mass")
        outputs["lifecycle"].append(dict(job=j,**stats(rows),issued=last["issued"],completed=last["completed"],
            pending_end=last["pending"],outstanding=last["outstanding"],max_outstanding=max(r["outstanding"] for r in rows),
            records=len(encode),anchors=pauses[0]["end_hi"]-pauses[0]["end_lo"],
            span_ms=round((last["begin_ns"]+last["wall_ns"]-rows[0]["begin_ns"])/1e6,3)))
    return outputs


def report(root,out):
    write(tables(root),out)


if __name__=="__main__":
    cli(report)
