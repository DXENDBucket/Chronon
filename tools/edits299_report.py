"""Match a committed pair of marker changes with actual client replacements and block deltas."""
from collections import defaultdict
from pathlib import Path
import struct
import edits299_runs as d
import release297_report as stage
from resume296_report import actions,window,check,cli,v,read
from place266_report import nbt


def saved(blob):
    root=nbt.compound(nbt.decode(blob))
    section,=[a for a in root[b"sections"][1][1] if a[b"Y"]==(1,b"\xfc")]
    state=section[b"block_states"][1]
    palette=[s[b"Name"][1] for s in state[b"palette"][1][1]]
    check(2<len(palette)<=16,"unexpected palette")
    offset=4*256+3*16+13
    word=struct.unpack_from(">Q",state[b"data"][1],(offset//16)*8)[0]
    return palette[word>>(4*(offset%16))&15]


def verify_frames(accepted,sample):
    delay,full,delta,*later=sample
    check(delay["source"]==0 and delay["delay"]>=100000000 and
          (full["source"],full["version"])==(1,1) and
          delta["source"] in (2,3) and delta["version"]==2,"lost update")
    check(len(later)==len(accepted)-1>=1 and
          all(r["source"]==1 and r["version"]==2 for r in later),"stale return")
    check(delay["epoch"]<=full["epoch"] and
          all(f["epoch"]<=m["epoch"] for f,m in zip(accepted,[full,*later])) and
          full["epoch"]<=delta["epoch"]<=later[0]["epoch"],"order")


def inspect(tables,j,path):
    stage.inspect(tables,j,path)
    events=v.parse(path/f"{j}-visit.csv.gz")
    observation=read(path/f"{j}-observe.csv.gz")
    check(sum(e["event"]=="changed" for e in events)==14,"writes")
    for x in range(32,225,32):
        def first(k):
            return next(e for e in events if e["event"]==k and e["x"]==x and
                        (k not in ("offer","take") or e["a"]==0 and e["c"]))
        a,b=[e for e in events if e["event"]=="changed" and e["x"]==x]
        accepted=[e for e in tables["frame"] if e["x"]==x and e["job"]==j]
        sample=[e for e in observation if e["x"]==x]
        delay,full,delta,*later=sample
        check(first("offer")["ns"]<=a["ns"]<=first("take")["ns"]<=first("send")["ns"]<=b["ns"] and
              (a["a"],b["a"])==(1,2),"edit ordering")
        verify_frames(accepted,sample)
        check(saved((path/f"{j}-site{x//32}.bin").read_bytes())==b"minecraft:gold_block","wrong final marker")
        row,=[a for a in tables["path"] if a["job"]==j and a["x"]==x and a["phase"]==1]
        tables["edits"].append(dict(job=j,x=x,extra=row["extra"],status=row["action"],delay=delay["delay"],
            ready_to_change=a["ns"]-first("offer")["ns"],snapshot_after=first("send")["ns"]-a["ns"],
            changed_after=b["ns"]-first("send")["ns"],application_after=accepted[0]["epoch"]-b["epoch"],
            correction=delta["epoch"]-full["epoch"],packet=delta["source"],later=len(later)))


def partial(path,j):
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    inspect(t,j,path)
    print(t["bricks"],len(t["edits"]))


def report(root,out):
    stage.old.compare(root,out,d,{"probe":stage.old.PAIRS[:1]},["observe.csv.gz"],inspect)


if __name__=="__main__":cli(report)
