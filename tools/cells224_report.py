"""Exact per-position hold-out test. Store every mismatch, including during changes."""
from collections import Counter,defaultdict
import gzip
import cells224_runs as d
from subset223_report import one
from cover219_report import check,write,cli,metadata,names,summarize,prev

FIELDS=("ticking","near","inhabited","spawned","simulated")


def masks(view,simulation,xs,mobs):
    cells=bytearray(2048)
    for z in range(-16,16):
        for x in range(-16,48):
            radius=min(max(abs(int(p//16)-x),abs(z)) for p in xs)
            close=any((x*16+8-p)**2+(z*16+8-3.5)**2<128**2 for p in xs)
            if radius>view+1: continue
            mask=1
            if radius<=view:
                mask|=2
                if close:
                    mask|=4
                    if mobs: mask|=8
                    if radius<=simulation+1: mask|=16
            cells[x+16+64*(z+16)]=mask
    return bytes(cells)


def counts(row):
    hist=Counter(row)
    return tuple(sum(n for mask,n in hist.items() if mask&(1<<bit)) for bit in range(len(FIELDS)))


def validated(frames,cover):
    check(len(frames)==768*2048 and len(cover)==768,"frames")
    for i,c in enumerate(cover):
        obs=frames[i*2048:(i+1)*2048]
        # Distinct occurrences must form the expected prefix. A spawn call is
        # independent of block tick eligibility, but both require inhabited.
        check(set(obs)<={0,1,3,7,15,23,31},"mask order")
        actual=counts(obs)
        check(actual==tuple(c[k] for k in FIELDS),"per-cell counts")
        yield obs,actual


def compare(job,frames,cover):
    view,sim,mobs=d.PLAN[job]
    xs=[12.5,522.5] if job.endswith("F") else [12.5]
    model=masks(view,sim,xs,mobs)
    expected=counts(model)
    for i,(obs,actual) in enumerate(validated(frames,cover)):
        diff=[k for k,(a,b) in enumerate(zip(obs,model,strict=True)) if a!=b] if obs!=model else []
        first=diff[0] if diff else None
        yield dict(job=job,step=i+1,differences=len(diff),x="" if first is None else first%64-16,
            z="" if first is None else first//64-16,observed="" if first is None else obs[first],
            predicted="" if first is None else model[first],**dict(zip(FIELDS,actual)),
            **{"model_"+k:v for k,v in zip(FIELDS,expected)})


def report(root,out):
    path=root/"runs"
    files=names(d.JOBS)+[j+s for j in d.JOBS for s in
           ("-subset.txt","-subset223.csv.gz","-profile.txt","-cells.bin.gz")]
    metadata(path,files,d.JOBS,d.sources())
    tables=defaultdict(list)
    tables["stock"].append(prev.old.seed(path))
    for j,(view,sim,mobs) in d.PLAN.items():
        switch=str(mobs).lower()
        check((path/(j+"-profile.txt")).read_text().splitlines()==sorted([
            "difficulty="+("normal" if mobs else "peaceful"),f"view-distance={view}",
            f"simulation-distance={sim}","spawn-animals="+switch,"spawn-monsters="+switch]),"profile")
        result,trace=one(path,j)
        summarize(tables,j,result,default_space=False)
        rows=list(compare(j,gzip.decompress((path/(j+"-cells.bin.gz")).read_bytes()),result[-1]))
        tables["diff"].extend(rows)
        tables["masks"].append(dict(job=j,view=view,simulation=sim,spawn=int(mobs),
            exact=sum(not r["differences"] for r in rows),different=sum(r["differences"] for r in rows),
            checked=sum(s["verified"] for s in trace),omitted=sum(s["skipped"] for s in trace),
            **{k:sum(r[k] for r in rows) for k in FIELDS}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
