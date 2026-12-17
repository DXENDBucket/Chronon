"""Keep disjoint bins and marginal overlap counts separate."""
from native109_runs import trace,check,long

EXP=long.lab.ROOT/"experiments/110"
LABELS=("refill","save","encode","overlap","possible","prior")


def features(rows,start=121,stop=12281):
    check(0<start<stop<len(rows),"window")
    for k in range(start,stop):
        r=rows[k]
        flags=dict(refill=int(bool(r["added"])),save=int(bool(r["saves"])),encode=int(bool(r["encodes"])),
                   overlap=int(bool(r["overlap"])),possible=int(bool(r["possible"])),prior=int(rows[k-1]["outstanding"]>0))
        check(flags["overlap"]<=flags["possible"],"nested timing")
        label=next((name for name in LABELS if flags[name]),"none")
        yield dict(step=k,delivery=int(bool(r["made"])),label=label,**flags,
                   wall_ns=r["wall_ns"],blocks_ns=r["blocks_ns"],other_ns=r["wall_ns"]-r["blocks_ns"],
                   encode_ns=r["encode_ns"],slow=int(r["wall_ns"]>50_000_000),alloc_B=r["alloc_B"])
