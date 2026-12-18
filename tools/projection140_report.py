"""Verify recorded cuts against scalar oracles, cold reads and a separate byte model."""
import argparse
import csv
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path

from projection140 import Replica,check
import projection140_runs as runs


def fluid_oracle():
    # Each tank here stores the fluid name, not its position in the dictionary.
    cells=[]
    for i in range(runs.TANKS):
        k,q=runs.initial_fluid(i)
        cells.append([runs.FLUIDS[k-1] if k else None,q])

    def contents():
        return tuple((runs.FLUIDS.index(s)+1 if s else 0,q) for s,q in cells)

    def totals():
        return tuple(sum(q for s,q in cells if s==f) for f in runs.FLUIDS)

    initial=totals()
    yield "start",contents()
    for tick in range(1,33):
        total=cancels=0
        history=[]
        for u,v,rate in runs.edges(tick):
            source,dest=cells[u],cells[v]
            reserved=0
            if source[0] and dest[0] in (None,source[0]):
                reserved=min(rate,source[1])
                overflow=dest[1]+reserved-runs.tank(v)
                if overflow>0:
                    reserved-=overflow
            deny=reserved>0 and (source[1]+dest[1]+tick)%11==0
            history.append((u,v,runs.FLUIDS.index(source[0])+1 if source[0] else 0,source[1],
                            runs.FLUIDS.index(dest[0])+1 if dest[0] else 0,dest[1],reserved,deny))
            if deny:
                cancels+=1
            elif reserved:
                dest[0]=source[0]
                dest[1]+=reserved
                source[1]-=reserved
                if not source[1]:
                    source[0]=None
                total+=reserved
        check(totals()==initial and all(0<=q<=runs.tank(i) for i,(_,q) in enumerate(cells)),"fluid mass")
        yield f"{tick} {total} {cancels} "+sha256(repr(history).encode("ascii")).hexdigest(),contents()


def host_slots(event):
    if event.startswith("EV "):
        cells=[tuple(map(int,x.split("/"))) for x in event.split()[2:]]
        ins=[c[1] for c in cells]
        outs=[c[2] for c in cells]
    else:
        tick=0 if event=="start" else int(event.split()[0][5:])
        finished={i for i,t in enumerate((9,16,16,8,9,8,8,8)) if t<=tick}
        ins=[int(i not in finished) for i in range(8)]
        outs=[1-x for x in ins]
    reserve=0 if outs[4]==64 else 64
    check(sum(ins)+sum(outs)+reserve==72,"item mass")
    return tuple([(int(bool(q)),q) for q in ins]+[(2 if q else 0,q) for q in outs+[reserve]])


def reference(case,rows):
    if case=="host136":
        return runs.ITEMS,[(r["event"],host_slots(r["event"])) for r in rows]
    if case=="fluid":
        return runs.FLUIDS,list(fluid_oracle())
    style,*values=case.split("-")
    k=int(values[0])
    if style=="occupancy":
        d=int(values[1])
        return runs.names(d),[("start",tuple([(i%d+1,32) for i in range(k)]+[(0,0)]*(256-k)))]
    before=[]
    after=[]
    for i in range(128):
        empty=style=="relocate" or (style=="mixed" and i%8==0)
        pair=[(1,1),(0,0)] if empty else [(1,32),(1,32)]
        before+=pair
        after+=pair if i>=k else (pair[::-1] if empty else [(1,31),(1,33)])
    return runs.names(1),[("start",tuple(before)),("commit",tuple(after))]


def costs(row,names,now,prev):
    n=len(now)
    occupied=sum(bool(k) for k,c in now)
    full=23+sum(2+len(s) for s in names)+4*n
    inline=23+sum(6+len(names[k-1]) for k,c in now if k)
    indexed=full-4*n+min(6*occupied,4*occupied+(n+7)//8,4*n)
    check(len(bytes.fromhex(row["full"]))==full and len(bytes.fromhex(row["indexed"]))==indexed,
          "snapshot bytes")
    if prev is None:
        a=b=u=delta=cols=whole=0
        code="full"
    else:
        a=sum(k!=l for (k,x),(l,y) in zip(prev,now))
        b=sum(x!=y for (k,x),(l,y) in zip(prev,now))
        u=sum(i!=j for i,j in zip(prev,now))
        mask=(n+7)//8
        whole=23+min(6*u,4*u+mask,4*n)
        cols=23+sum(min(4*m,2*m+mask,2*n) for m in (a,b))
        packet=bytes.fromhex(row["delta"])
        delta=len(packet)
        check(delta==min(whole,cols) and u<=row["touched"]<=n,"delta bytes")
        mode=packet[2]
        tag=("none","list","mask","dense")
        code="row/"+tag[mode&3] if mode&16 else tag[mode&3]+"/"+tag[mode>>2]
    return dict(case=row["case"],cut=row["cut"],slots=n,descriptors=len(names),occupied=occupied,
                writes_total=row["writes"],boxes_total=row["boxes"],touched=row["touched"],
                kinds=a,counts=b,changed=u,codec=code,row_bytes=whole,column_bytes=cols,
                delta_bytes=delta,full_bytes=full,indexed_bytes=indexed,inline_bytes=inline)


def replay(raw):
    cuts=[]
    summary=[]
    for case,group in groupby(raw,key=lambda r:r["case"]):
        rows=list(group)
        names,expected=reference(case,rows)
        peer=Replica(1)
        prev=None
        result=[]
        for row,(event,now) in zip(rows,expected,strict=True):
            snapshot=bytes.fromhex(row["full"])
            cold=Replica(1)
            cold.accept(snapshot)
            check(row["event"]==event and cold.names==names and cold.slots==now,"oracle "+case)
            check(cold.cut==row["cut"]==len(result),"cut index")
            indexed=Replica(1,cold.cut)
            indexed.accept(bytes.fromhex(row["indexed"]))
            check((indexed.names,indexed.slots,indexed.cut)==(names,now,cold.cut),"indexed "+case)
            peer.accept(bytes.fromhex(row["delta"]) if prev is not None else snapshot)
            check((peer.names,peer.slots,peer.cut)==(names,now,cold.cut),"sync "+case)
            result.append(costs(row,names,now,prev))
            prev=now
        cuts.extend(result)
        if case in ("host136","fluid"):
            def total(field):
                return sum(r[field] for r in result)
            events=[s.split() for s,v in expected[1:]]
            moved=sum(int(e[1]) for e in events) if case=="fluid" else sum(
                int(e[-1].split("=")[1]).bit_count() for e in events if e[0]!="EV")
            cancels=sum(int(e[2]) for e in events) if case=="fluid" else sum(
                int(e[-2].split("=")[1]).bit_count() for e in events if e[0]!="EV")
            summary.append(dict(case=case,slots=len(prev),cuts=len(rows)-1,units=moved,canceled=cancels,
                                writes=rows[-1]["writes"],boxes=rows[-1]["boxes"],touched=total("touched"),
                                changed=total("changed"),unchanged_cuts=sum(r["changed"]==0 for r in result[1:]),
                                initial_bytes=result[0]["full_bytes"],all_full_bytes=total("full_bytes"),
                                initial_plus_rows=result[0]["full_bytes"]+total("row_bytes"),
                                initial_plus_cols=result[0]["full_bytes"]+total("column_bytes"),
                                initial_plus_selected=result[0]["full_bytes"]+total("delta_bytes"),
                                all_indexed_bytes=total("indexed_bytes"),
                                indexed_plus_selected=result[0]["indexed_bytes"]+total("delta_bytes")))
    return cuts,summary


def report(root,out):
    path=root/"runs"
    info=json.loads((path/"manifest.json").read_bytes())
    data=(path/"frames.jsonl").read_bytes()
    check(info["sources"]==runs.sources() and info["frames"]==sha256(data).hexdigest(),"archive")
    rows=[json.loads(line) for line in data.splitlines()]
    check(rows==list(runs.cases()) and info["probes"]==runs.failure_probes(),"replay")
    cuts,summary=replay(rows)
    out.mkdir(parents=True,exist_ok=True)
    tables=dict(cuts=cuts,summary=summary,probes=info["probes"])
    for name,entries in tables.items():
        with (out/(name+".csv")).open("w",encoding="ascii",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(entries[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(entries)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.root,args.output)
