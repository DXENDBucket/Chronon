"""Compare matched states across two complementary long runs, charge all turns to the route in force."""
import json

import switch164_runs as d
import deep159_report as deep
from blast158_report import tables,write,cli,check,prev


def split(a,b):
    check(len(a)==len(b)==12160,"formal ticks")
    pairs=[]
    for k,(x,y) in enumerate(zip(a,b),121):
        check(x["step"]==k and all(x[key]==y[key] for key in ("step","order","made","added")) and
              {x["wire"],y["wire"]}=={0,1},"complement "+str(k))
        pairs.append((y,x) if x["wire"] else (x,y))
    return pairs


def measures(part):
    n=sum(t["encodes"] for t in part)
    ns=sum(t["encode_ns"] for t in part)
    alloc=sum(t["encode_B"] for t in part)
    rest=sum(t["wall_ns"] for t in part)-ns
    return dict(**prev.stats(part),encodes=n,encode_ms=ns/1e6,
        section_ms=sum(t["section_ns"] for t in part)/1e6,
        encode_cpu_ms=sum(t["encode_cpu"] for t in part)/1e6,encode_B=alloc,
        per_cut_us=round(ns/n/1e3,3) if n else "",per_cut_B=round(alloc/n,2) if n else "",
        outside_us=round(rest/len(part)/1e3,3),save_ms=sum(t["barrier_ns"] for t in part)/1e6,
        submit_ms=sum(t["submit_ns"] for t in part)/1e6,
        max_writes=max(t["outstanding"] for t in part))


def by_arm(out,table,both,**context):
    for flag,arm in enumerate("PC"):
        part=[t for t in both if t["wire"]==flag]
        check(len(part)*2==len(both) and part,"balance")
        out[table].append(dict(**context,arm=arm,**measures(part)))


def report(root,out):
    runs=[]
    def detail(data,j,c,rows,seq,enc,pauses):
        deep.detail(data,j,c,rows,seq,enc,pauses)
        runs.append(seq)
        by_arm(data,"route",seq,job=j)
        for i in range(19):
            period=seq[i*640:i*640+640]
            by_arm(data,"periods",period,job=j,period=i+1)
        for t in seq:
            if t["saves"]:
                data["natural"].append(dict(job=j,step=t["step"],arm="PC"[t["wire"]],
                    wall_ms=t["wall_ns"]/1e6,barrier_ms=t["barrier_ns"]/1e6,encodes=t["encodes"]))
    data=tables(root,d,detail,False)
    pairs=split(*runs)
    by_arm(data,"route",runs[0]+runs[1],job="both")
    for i in range(19):
        sample=pairs[i*640:i*640+640]
        by_arm(data,"periods",[t for pair in sample for t in pair],job="both",period=i+1)
    for i in range(24):
        sample=[t for pair in pairs if (pair[0]["step"]-16)//512==i for t in pair]
        by_arm(data,"depth",sample,layer=i+1)
    for name,sample in (("all",pairs),("both_quiet",[p for p in pairs if not any(
            t["possible"] or t["encodes"] or t["saves"] for t in p)])):
        for kind,test in (("all",lambda t:True),("delivery",lambda t:t["made"]),
                          ("ordinary",lambda t:not t["made"])):
            part=[t for pair in sample if test(pair[0]) for t in pair]
            by_arm(data,"matched",part,subset=name,part=kind)
    path=root/"final"
    meta=json.loads((root/"runs/manifest.json").read_text())
    slots=deep.depth.previous.d.SLOTS
    check(set(meta["final"])=={f"{j}-{i}.bin" for j in d.JOBS for i in slots} and
          d.lab.manifest(path)==meta["final"],"final inputs")
    for job in d.JOBS:
        for i in slots:
            data["final"].append(dict(job=job,**deep.depth.previous.disk((path/f"{job}-{i}.bin").read_bytes(),i)))
    write(data,out)


if __name__=="__main__":
    cli(report)
