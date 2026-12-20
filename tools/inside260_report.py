"""Match same-thread CPU and stack samples to the task intervals, without charging a sample as elapsed time."""
from collections import Counter,defaultdict
import barrier258_report as b
import inside260_runs as d
from barrier258_report import prev,check,cli


def blending_wait(tag):
    chain="|java.util.concurrent.CompletableFuture.join|dwl.a|dwj.b|arb.a|eaa.a|dwb.e|"
    return tag.startswith("WAITING|") and chain in tag


def audit(tables,j,path,result):
    b.audit(tables,j,path,result)
    events=prev.parse(path/f"{j}-visit.csv.gz")
    check(sum(v["event"]=="samplingEnd" for v in events)==1,"sampler lifecycle")
    workers=defaultdict(list)
    stacks=defaultdict(list)
    for v in events:
        if v["event"]=="worker":workers[v["a"]].append(v)
        elif v["event"].startswith("stack|"):stacks[v["a"]].append(v)
    for r in tables["turns"]:
        if r["state"]!="run":continue
        task=r["task"]
        mark,=[v for v in workers[task] if r["start_ns"]<=v["ns"]<=r["end_ns"]]
        check(mark["x"]==r["site"] and mark["b"]>=0,"CPU")
        samples=[v for v in stacks[task] if r["start_ns"]<=v["b"]<=r["end_ns"]]
        hits=Counter()
        blend=0
        for v in samples:
            tag=v["event"].split("|",1)[1]
            fields=tag.split("|")
            hits[fields[0]]+=1
            blend+=int(blending_wait(tag))
            tables["samples"].append(dict(site=r["site"],task=task,begin=v["b"],end=v["ns"],
                  state=fields[0],top=fields[1] if len(fields)>1 else "-",owner=v["c"],stack=tag))
        tables["inside"].append(dict(site=r["site"],task=task,begin=r["start_ns"],end=r["end_ns"],
            elapsed=r["elapsed"],overlap=r["overlap"],cpu=mark["b"],window=mark["c"],samples=len(samples),
            blending=blend,runnable=hits["RUNNABLE"],blocked=hits["BLOCKED"],waiting=hits["WAITING"]+hits["TIMED_WAITING"]))
    check(len(tables["inside"])==sum(v["state"]=="run" for v in tables["turns"]),"missing CPU data")


def report(root,out):
    extra=[f"{j}-unvisited{i}.{suffix}" for j in d.JOBS for i in (8,9) for suffix in ("txt","bin")]
    prev.report(root,out,d,b.s.leases,extra,audit)


if __name__=="__main__":cli(report)
