"""Check same-position cuts, exact output order and per-chunk dictionary lifetime."""
import hashlib

import cuts123_report as r
import palette124_runs as d
from cuts123_report import cli,old,write,check,nbt,lab


def counts(k,deep):
    values={("cobble",1)}
    remains=5-k//8
    if remains:
        values.add(("cobble",remains))
    if deep:
        values.add(("stone",64))
    if k>=16:
        values.add(("stone",k//8-1))
    total=64*(2+int(remains>0)+int(k>=16)+23*deep)
    return total-len(values),len(values)


def bodies(path,j):
    with (path/f"{j}.anvil").open("rb") as f:
        for step in d.cuts.STEPS:
            for depth in (0,23):
                prefix=nbt.take(f,4)
                record=prefix+nbt.take(f,int.from_bytes(prefix,"big"))
                raw=nbt.decode(record)
                root=nbt.compound(raw)
                yield step,depth,record,raw,r.payload(*root[b"block_entities"])


def compare(a,b):
    check(a[:2]==b[:2] and a[4]==b[4],"tag payload or order")
    return int(a[3]==b[3]),int(a[2]==b[2])


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+s for j in d.JOBS for s in (".csv.gz","-time.csv.gz","-cuts.csv.gz",".anvil")])
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["flags"]==lab.FLAGS and
          meta["properties"]==lab.PROPS and meta["plans"]=={j:list(map(list,d.plan(j))) for j in d.JOBS}
          and meta["generated"]==hashlib.sha256(d.bench().encode()).hexdigest(),"driver drift")
    tables=r.analyze(path,d.JOBS)
    results=[]
    for a,b in zip(d.JOBS[::2],d.JOBS[1::2]):
        p,c=sorted((a,b),reverse=True)
        totals={0:[0,0],23:[0,0]}
        for left,right in zip(bodies(path,p),bodies(path,c),strict=True):
            exact,compressed=compare(left,right)
            totals[left[1]][0]+=exact
            totals[left[1]][1]+=compressed
        for j in (p,c):
            _,cut=r.detail(path,j)
            for (k,x,z),v in cut.items():
                expect=counts(k,x>=2) if j==c else (0,0)
                check((v["hits"],v["miss"])==expect,"cache escaped cut")
        for depth in (0,23):
            left,right=sorted((t for t in tables["parts"] if t["job"] in (p,c) and t["depth"]==depth),
                              key=lambda row:row["job"],reverse=True)
            hits,miss=map(sum,zip(*(counts(k,bool(depth)) for k in range(17,41))))
            results.append(dict(pair=a[0],order=a[-1]+b[-1],depth=depth,
                exact=totals[depth][0],compressed=totals[depth][1],cuts=len(d.cuts.STEPS),
                hits=hits*8,miss=miss*8,base_us=left["mean_us"],test_us=right["mean_us"],
                saved_us=left["mean_us"]-right["mean_us"],saved_B=left["alloc_B"]-right["alloc_B"]))
    write(dict(**tables,pairs=results),out)


if __name__=="__main__":
    cli(report)
