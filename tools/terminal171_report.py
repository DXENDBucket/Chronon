"""Charge both final deliveries plus the seven turns in between, without crossing JVM boundaries."""
from collections import defaultdict
from unittest.mock import patch

import terminal171_runs as d
import blast158_report as packed
import drain170_report as old
from mutate166_report import boundary,write,cli,check,prev,detail


def audit(rows,c,j,chunks,route):
    check(rows[0]["tail170"]==int(j.endswith("C")),"arm")
    decodes=0
    for r in rows:
        count=r["encodes"]
        check(r["meter"]==r["wire"]==r["series"]==r["dense"]==1 and
              r["compared"]==r["probes"]==0 and r["cuts"]==count==r["packed"] and
              decodes<=r["decodes"],"backend")
        decodes=r["decodes"]
        check(0<=r["section_ns"]<=r["encode_ns"] and r["encode_cpu"]>=0 and
              0<=r["encode_B"]<=r["alloc_B"] and r["payload"]>=50*r["records"],"cost")
        if count:
            check(r["section_ns"]>0 and r["encode_B"]>0,"meter")
        else:
            check(r["encode_B"]==r["encode_cpu"]==r["section_ns"]==r["payload"]==0,"unmetered")
        packed.inventory(r,chunks,c[1])
    return old.work(j,c,rows,chunks)


def report(root,out):
    groups=defaultdict(list)
    def observe(result,j,c,rows,seq,enc,pauses):
        detail(result,j,c,rows,seq,enc,pauses)
        for name,sample in (("all",seq),("full",rows),("drain",rows[-9:]),("interior",rows[-8:-1])):
            groups[j[-1],name].extend(sample)
        result["terminal"].extend(boundary(j,r) for r in rows[-9:])
        bundle=rows[-9:]
        result["totals"].append(dict(job=j,first_ms=bundle[0]["wall_ns"]/1e6,
            last_ms=bundle[-1]["wall_ns"]/1e6,slow=sum(r["wall_ns"]>50000000 for r in bundle),
            waiting=rows[-1]["fence_pending"],targets=rows[-1]["target_pending"],wait_ms=rows[-1]["fence_ns"]/1e6,
            **{k[:-3]+"_ms":sum(r[k] for r in bundle)/1e6 for k in
                ("wall_ns","blocks_ns","dispatch_ns","encode_ns")},
            cpu_ms=sum(r["cpu1"]-r["cpu0"] for r in bundle)/1e6,alloc_B=sum(r["alloc_B"] for r in bundle),
            encodes=sum(r["encodes"] for r in bundle),possible=sum(bool(r["possible"]) for r in bundle),
            commits=sum(r["made"] for r in bundle),physical=sum(r["turns"] for r in bundle)))
        # Include the exit burst and explicitly distinguish remaining service debt from pending products.
        for part,sample in (("formal",seq),("formal_and_terminal",rows[121:])):
            peak,end,recovery=packed.window(sample)
            result["lag"].append(dict(job=j,part=part,peak_ms=peak/1e6,end_ms=end/1e6,recovery=recovery))
    with d.LAYOUT(),d.prior.wide.old.rectangle(),patch.object(packed,"audit",audit):
        data=packed.tables(root,d,observe,False)
    for (arm,scope),sample in groups.items():
        data["groups"].append(dict(arm=arm,scope=scope,**prev.stats(sample)))
    write(data,out)


if __name__=="__main__":
    cli(report)
