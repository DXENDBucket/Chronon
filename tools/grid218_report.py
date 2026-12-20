"""Rebuild electricity, physical receipts, scheduling adoption and whole-loop timing from Demo 9."""
from qa_pointer import sources_match
from collections import defaultdict
from functools import lru_cache
import json
import re

import grid218_runs as d
import power216_report as power
import loop214_report as loop
from loop214_report import b,old,check,read,f,write,cli


@lru_cache(None)
def order(kiln,mill):
    h=0
    for i in range(512):
        for cost in (1,3):
            if (cost==1 and mill) or (cost==3 and kiln):
                source=i-i%16+(i%16+4)%16
                h=(h*1000003+(i*8+cost)*1024+source)&b.MASK
    return b.signed(h)


def audit(rows,cold,wave):
    check(len(rows)==768,"sample")
    for i,r in enumerate(rows):
        w=i//8
        due=i%8==0 and not cold
        kiln=512*(80 if cold else min(w,80))
        mill=512*(80 if cold else min(max(w-1,0),80))
        check((r["burned"],r["lit"],r["cut"],r["stored"])==(kiln,kiln,mill,kiln-mill),"power")
        check(r["enabled"]==512*int(due and 1<=w<=82),"energy read")
        check(r["draw"]==order(due and 1<=w<=80,due and 2<=w<=81),"supplier")
        for field in ("waves","converted","replayed"):
            check(r[field]>=0 and (wave or not r[field]),"unexpected replacement")
        yield dict(r,payload=r["payload"]-(36+20*512 if r["payload"] else 0))


def callbacks(path,k):
    coordinates={}
    for i in range(1024):
        x,y,z=d.g.dock(1024,i)
        coordinates[((x+2)<<38)+(z<<12)+(y&4095)]=i
    events=read(path/(k+"-callbacks.csv.gz"))
    seq=[]
    previous=0
    for event in events:
        step,pos,value=(event[q] for q in ("step","position","signal"))
        check(1<=step<=768 and step>=previous and pos in coordinates and -1<=value<=15,"comparator")
        previous=step
        seq.append((step,coordinates[pos],value))
    return seq


def expected(cold):
    if cold:
        for w in range(80):
            for i in range(512,1024):
                drain=i%4<2
                if not w or drain:
                    yield 3+8*w,i,-1
                    yield 3+8*w,i,int(not drain)


def pauses(path,k,spans):
    raw=(path/(k+"-capture.txt")).read_text().splitlines()
    check(raw.count("AUDIT server block")==raw.count("AUDIT signal")==1,"comparator hooks")
    stamps=[int(line.split("=")[1]) for line in raw if line.startswith("CLOCK uptimeMs=")]
    check(len(stamps)==1 and stamps[0]>0,"uptime")
    log=(path/(k+"-gc.txt")).read_text()
    for t,duration in re.findall(r"\[(\d+)ns\]\[gc\] GC\(\d+\) Pause [^\n]+? ([\d.]+)ms",log):
        right=int(t)-stamps[0]*1000000
        left=right-round(float(duration)*1000000)
        for span in spans:
            a=span["start"]
            shared=min(a+span["span"],right)-max(a,left)
            if shared>0:
                yield dict(job=k,step=span["step"],gc_ms=float(duration),overlap_ns=shared,span=span["span"],
                           idle=span["idle"],work=span["span"]-span["idle"]-span["yield_ns"])


def one(path,j,cold):
    k=d.key(j,cold)
    wave=j[-1]!="V"
    online=k==j
    kind="GQ" if cold else "GI"
    text=(path/(k+".txt")).read_text().splitlines()
    check(text[:10]==power.HEADER and "LIVE measured 768" in text and
          any(x.startswith("Sprint completed") for x in text)!=online and
          text[-1]=="All dimensions are saved","lifecycle")
    raw=(path/(k+"-capture.txt")).read_text().splitlines()
    check(raw.count("LIVE wave constructors=2")==int(wave) and raw.count("LOOP measured 768")==1 and
          {f"LOOP site {i}" for i in range(15 if online else 13)}<=set(raw),"coverage")
    rows=read(path/(k+".csv.gz"))
    spans=read(path/(k+"-loop.csv.gz"))
    requests=[]
    if online:
        requests=old.inspect(j,(path/(j+"-timing.txt")).read_text(),(path/(j+"-ChrononTest.txt")).read_text(),rows)
        check(set(map(int,(path/(j+"-hooks.txt")).read_text().split()))>=set(range(15)),"hooks")
    loop.validate(list(audit(rows,cold,wave)),spans,"O" if online else "S",int(online),requests,kind)
    data=b.disk(path,k,kind)
    counts,links=power.power(path/(k+".dat"))
    check(counts==(40960,)*3 and links==tuple((i,i//16*16+(i+4)%16,i,0,0) for i in range(512)),"saved grid")
    data.update(power_B=36+20*len(links),burned=counts[0],lit=counts[1],cut=counts[2],
                **{name:sum(r[name] for r in rows) for name in ("enabled","waves","converted","replayed")})
    return rows,spans,data,requests


def report(root,out):
    path=root/"runs"
    keys=[d.key(j,cold) for j in d.JOBS for cold in (False,True)]
    meta=f.old.manifest(path,[k+x for k in keys for x in (*f.SUFFIX,"-south.bin","-loop.csv.gz","-capture.txt","-callbacks.csv.gz")]+
                        ["0O-hooks.txt","0O-timing.txt","0O-ChrononTest.txt"])
    ref=json.loads((d.game.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(meta["jobs"]==d.JOBS and sources_match(meta["sources"],d.sources()) and meta["snapshot"] and
          meta["flags"]==d.lab.FLAGS and all(meta["server"].get(k)==v for k,v in ref["server"].items()
                                           if k not in {"chronon.jar","live.py"}),"inputs")
    check(meta["clients"]=={j:({"ChrononTest":ref["client"]} if j=="0O" else {}) for j in d.JOBS},"client")
    tables=defaultdict(list)
    canonical={cold:list(expected(cold)) for cold in (False,True)}
    for j in d.JOBS:
        for cold in (False,True):
            rows,spans,data,requests=one(path,j,cold)
            k=data["job"]
            events=callbacks(path,k)
            check(canonical[cold]==events,"comparator order "+k)
            data.update(callbacks=sum(v<0 for _,_,v in events),signals=sum(v>=0 for _,_,v in events))
            hits=list(pauses(path,k,spans))
            data.update(gc_overlaps=len(hits),gc_ns=sum(r["overlap_ns"] for r in hits))
            if hits: tables["pauses"].extend(hits)
            check(data["waves"]==20736*int(cold and not j.endswith("V")) and
                  not data["converted"] and not data["replayed"],"wave coverage")
            tables["stock"].append(data)
            tables["requests"].extend(requests)
            loop.tables_for(tables,data["job"],rows,spans)
    data={r["job"]:r for r in tables["timing"] if r["scene"]=="steady" and r["part"]=="all" and r["scope"]=="loop"}
    for cold in (False,True):
        for i in range(3):
            a,z=[data[d.key(str(i)+arm,cold)] for arm in "VW"]
            tables["pairs"].append(dict(phase="cold" if cold else "input",pair=i,
                V_us=a["mean_us"],W_us=z["mean_us"],
                **{k:z[k]-a[k] for k in ("mean_us","p99_us","cpu_us","cycles","alloc_B","host_us","engine_us")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
