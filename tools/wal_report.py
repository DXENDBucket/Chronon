"""Independently replay the two archived journals, reconstruct full frames and audit all windows."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean
from struct import pack,unpack_from
import tempfile
import zlib

import region_report as prior
import wal_runs as run
from release_report import PERIOD,require,save
from stages_report import describe

FORKS=8
TICKS=12
BATCH=40
SAMPLES=("direct","full","warm","lazy")
PREFIX=("work","response","encode","write","force","queue","cpu","alloc","bytes","unfinished")
WINDOW=("setup","service","close","recovery","export","active","paced","cpu","alloc","heap","gc_count","gc_ms",
        "post_cpu","post_alloc","setup_cpu","setup_alloc","wait_cpu","outstanding","preload","log_bytes")
TIME={"work","response","encode","write","force","queue","setup","service","close","recovery","export","active","paced"}


def rows(path):
    with path.open(newline="") as stream:
        return [{k:(v if k=="sha256" else int(v)) for k,v in r.items()} for r in csv.DictReader(stream)]


def replay(base,journal,sizes):
    """Decoder independent of the Java implementation. Only complete archived delta frames are admissible."""
    previous=bytes(32)
    state={}
    p=0
    result=[]
    key=sha256(base).digest()
    for seq,count in enumerate(sizes,1):
        magic,n,inv,i,origin,prev,k=unpack_from(">4I32s32sI",journal,p)
        require((magic,inv,i,origin,prev,k)==(0x43570101,n^0xffffffff,seq,key,previous,count),"header")
        end=p+n-36
        require(n>=120 and p+n<=len(journal) and journal[end+32:end+36]==b"END!","torn frame")
        previous=sha256(journal[p:end]).digest()
        require(previous==journal[end:end+32],"frame digest")
        changes={}
        pos=p+84
        for _ in range(k):
            slot,length,runs=unpack_from(">3I",journal,pos)
            require(slot<1024 and slot not in changes and runs<=64,"unexpected edit")
            if slot not in state:
                state[slot]=zlib.decompress(run.fixture.chunk(base,slot*4)[5:])
            raw=bytearray(state[slot])
            require(len(raw)==length,"length")
            pos+=12
            stop=0
            for _ in range(runs):
                at,size=unpack_from(">2I",journal,pos)
                pos+=8
                require(at>=stop and 0<size<=length-at and pos+size<=end,"run")
                raw[at:at+size]=journal[pos:pos+size]
                pos+=size
                stop=at+size
            changes[slot]=bytes(raw)
        require(pos==end,"trailing payload")
        state.update(changes)
        result.append((n,changes))
        p+=n
    require(p==len(journal),"frame count")
    return result


def verify_cuts(cuts):
    require(len(cuts)==325,"cut count")
    for i,r in enumerate(cuts):
        groups=i//162
        require(r==dict(bytes=i,committed=groups,consumed=groups*162,left=1+groups,right=4-groups,
                        missing_confirmed=2-groups),"partial publication")


def verify_log(folder):
    f=run.fixture
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)
        f.prepare(tmp=path)
        base,after=[(path/k).read_bytes() for k in ("before","after")]
    moves=replay(base,(folder/"move.wal").read_bytes(),[2,2])
    for i,(n,edits) in enumerate(moves,1):
        require(n==162 and list(edits)==[256,291],"move shape")
        for slot,target in zip(edits,[1+i,4-i],strict=True):
            raw=zlib.decompress(f.chunk(base,slot*4)[5:])
            require(edits[slot]==raw[:112]+pack(">I",target)+raw[116:],"move bytes")
    verify_cuts(rows(folder/"cuts.csv"))
    delta=(folder/"delta.wal").read_bytes()
    changes=replay(base,delta,[BATCH]*TICKS)
    slots=[f.slot(*xy)//4 for xy in f.trace()[1]]
    full=bytearray()
    sizes=[]
    fields=[]
    prev=bytes(32)
    base_id=sha256(base).digest()
    for tick,(n,edits) in enumerate(changes):
        require(list(edits)==slots[tick*BATCH:(tick+1)*BATCH],"commit order")
        payload=bytearray()
        direct=0
        for slot,raw in edits.items():
            old=zlib.decompress(f.chunk(base,slot*4)[5:])
            packed=f.chunk(after,slot*4)[5:]
            require(raw==zlib.decompress(packed) and len(raw)==len(old),"host bytes")
            payload+=pack(">IIiI",slot,len(raw),-1,len(packed))+packed
            direct+=len(packed)+5+8192
            # Fixture-specific field assertions. Never used by the delta encoder.
            count_tag=b"\x03\x00\x05count"
            last_tag=b"\x04\x00\nLastUpdate"
            require(old.count(count_tag)==old.count(last_tag)==old.count(b"minecraft:copper_ingot")==1,"fixture tags")
            c=old.index(count_tag)+len(count_tag)
            l=old.index(last_tag)+len(last_tag)
            def value(buf,a,b):
                return int.from_bytes(buf[a:b],"big")
            count_only=old[:c]+raw[c:c+4]+old[c+4:]
            require(value(old,c,c+4)+1==value(raw,c,c+4) and c+4<=l and
                    count_only[:l]+raw[l:l+8]+count_only[l+8:]==raw,"unexplained bytes")
            fields.append(dict(tick=tick,slot=slot,raw=len(raw),zlib=len(packed),count_at=c,last_at=l,
                               before=value(old,c,c+4),after=value(raw,c,c+4),
                               last_old=value(old,l,l+8),last_new=value(raw,l,l+8),
                               changed=sum(a!=b for a,b in zip(old,raw)),count_only=int(count_only==raw)))
        total=120+len(payload)
        body=pack(">4I32s32sI",0x43570101,total,total^0xffffffff,tick+1,base_id,prev,BATCH)+payload
        prev=sha256(body).digest()
        full+=body+prev+b"END!"
        sizes.append((direct,total,n,n))
    return fields,sizes,["-",f.sha(full),f.sha(delta),f.sha(delta)]


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    m=prior.provenance(run.previous.EXP/"runs")
    require(meta["sources"]==run.sources() and all(meta[k]==m[k] for k in
            ("flags","input","times","region","libraries","java","javac")),"source or environment")
    extra={"Replay37","Replay37$Anvil","Wal37","Wal37$Edit","Wal37$Frame","Wal37$Recovery","Wal37$State",
           "WalCheck","WalCheck$Test"}
    require(m["classes"].items()<=meta["classes"].items() and
            meta["classes"].keys()-m["classes"].keys()=={k+".class" for k in extra},"classes")
    paths=["move.wal","delta.wal","cuts.csv",*(f"{f}/{k}.csv" for f in range(FORKS) for k in ("batches","windows"))]
    require(meta["files"]=={k:run.lab.digest(root/k) for k in paths},"raw files")
    require(meta["guards"]=="WAL_CHECK 325 2592 162 162","guard result")
    require(len(meta["runs"])==FORKS and len({r["check"] for r in meta["runs"]})==1,"fork count")
    for f,r in enumerate(meta["runs"]):
        require(r["fork"]==f and r["order"]==run.order(f) and r["check"].startswith("WAL_OK 12 "),"order")
    return meta


def window(f,w,arm,r,b,sizes,hashes,preload):
    require((r["window"],r["arm"])==(w,arm) and len(b)==TICKS,"window")
    timeline=[r[k] for k in ("setup","ready","done","closed","decoded","exported","verified")]
    require(timeline==sorted(timeline) and r["preload"]==(preload if arm==2 else 0),"setup")
    require(r["sha256"]==hashes[arm] and r["log_bytes"]==(sum(s[arm] for s in sizes) if arm else 0),"journal")
    require((r["closed"]==r["exported"])==(arm==0),"export")
    last=r["ready"]
    metrics=[]
    for t,row in enumerate(b):
        due,start,encoded,written,ack=[row[k] for k in ("due","start","encoded","written","ack")]
        require((row["window"],row["arm"],row["tick"])==(w,arm,t) and
                due==r["ready"]+PERIOD*t and max(last,due)<=start<=encoded<=written<=ack<=r["done"],"clock")
        require(row["bytes"]==sizes[t][arm] and min(row[k] for k in ("alloc","cpu","wait_cpu"))>=0,"cost")
        unfinished=sum(x["ack"]>due for x in b[:t])
        split=written if arm else ack
        metrics.append(dict(fork=f,window=w,arm=arm,tick=t,work=ack-start,response=ack-due,
                            encode=encoded-start,write=split-encoded,force=ack-split,queue=start-due,
                            cpu=row["cpu"],alloc=row["alloc"],bytes=row["bytes"],unfinished=unfinished))
        last=ack
    setup=r["ready"]-r["setup"]
    service=sum(x["work"] for x in metrics)
    close=r["closed"]-r["done"]
    recovery=r["decoded"]-r["closed"]
    export=r["exported"]-r["decoded"]
    cost=dict(fork=f,window=w,arm=arm,setup=setup,service=service,close=close,recovery=recovery,export=export,
              active=setup+service+close+recovery+export,paced=r["exported"]-r["setup"],
              wait_cpu=sum(x["wait_cpu"] for x in b),outstanding=sum(x["ack"]>r["ready"]+PERIOD*TICKS for x in b))
    for k in ("cpu","alloc"):
        cost[k]=r["setup_"+k]+sum(x[k] for x in metrics)+r["post_"+k]
    for k in WINDOW:
        if k not in cost:
            cost[k]=r[k]
        require(cost[k]>=0,"counter")
    return metrics,cost


def aggregate(batches,windows):
    summary=[]
    pairs=[]
    effects=[]
    for kind,data,keys in (("batch",batches,PREFIX),("window",windows,WINDOW)):
        indexed={(r["fork"],r["window"]//4,r["arm"],r.get("tick",-1)):r for r in data}
        require(len(indexed)==len(data)==FORKS*8*(12 if kind=="batch" else 1),"coverage")
        for a in range(4):
            for k in keys:
                values=[x[k] for x in data if x["arm"]==a]
                summary.append(dict(kind=kind,arm=a,name=SAMPLES[a],metric=k,**describe(values),
                                    over50=sum(v>PERIOD for v in values) if k in TIME else None))
        for a,b in [(0,1),(1,2),(0,2),(0,3),(2,3)]:
            for k in (("work","response") if kind=="batch" else ("active","paced","cpu","alloc")):
                by_fork=[]
                for f in range(FORKS):
                    left=[r for (i,_,arm,_),r in indexed.items() if i==f and arm==a]
                    right=[indexed[f,x["window"]//4,b,x.get("tick",-1)] for x in left]
                    v=[y[k]-x[k] for x,y in zip(left,right,strict=True)]
                    by_fork.append(fmean(v))
                    pairs.append(dict(fork=f,ref=a,trial=b,metric=k,n=len(v),ref_mean=round(fmean(x[k] for x in left),3),
                                      trial_mean=round(fmean(y[k] for y in right),3),difference=round(fmean(v),3),
                                      lower=sum(z<0 for z in v)))
                effects.append(dict(ref=a,trial=b,metric=k,**describe([round(q,3) for q in by_fork]),
                                    lower_forks=sum(q<0 for q in by_fork)))
    return summary,pairs,effects


def export_budget(windows):
    # Sensitivity only. Hold all other measured costs fixed, change ONLY time spent exporting.
    result=[]
    for f in [*range(FORKS),-1]:
        def mean(a,k):
            return fmean(x[k] for x in windows if x["arm"]==a and (f==-1 or x["fork"]==f))
        for arm in (2,3):
            direct=mean(0,"active")
            fixed=mean(arm,"active")-mean(arm,"export")
            export=mean(arm,"export")
            limit=direct-fixed
            result.append(dict(fork=f,arm=arm,direct=direct,fixed=fixed,export=export,limit=limit,
                               gap=export-limit,cut_percent=round(100*(export-limit)/export,4)))
    return result


def report(source,out):
    root=source/"runs"
    meta=provenance(root)
    fields,sizes,hashes=verify_log(root)
    batches=[]
    windows=[]
    preload=sum(r["raw"] for r in fields)
    for f,plan in enumerate(meta["runs"]):
        raw=rows(root/str(f)/"batches.csv")
        info=rows(root/str(f)/"windows.csv")
        require(len(raw)==144 and len(info)==12,"raw count")
        for i,c in enumerate(plan["order"]):
            group,cost=window(f,i-4,int(c),info[i],raw[12*i:12*i+12],sizes,hashes,preload)
            if i>=4:
                batches.extend(group)
                windows.append(cost)
    summary,pairs,effects=aggregate(batches,windows)
    out.mkdir(parents=True,exist_ok=True)
    budget=export_budget(windows)
    for name,data in zip(("fields","batches","windows","summary","pairs","effects","budget"),
                         (fields,batches,windows,summary,pairs,effects,budget),strict=True):
        save(out,name,data)
    view=Path(__file__).with_name("wal_view.html").read_text(encoding="utf8")
    detail=dict(batches=batches,windows=windows,cuts=rows(root/"cuts.csv"),budget=budget)
    (out/"wal.html").write_text(view.replace("__REPLAY__",json.dumps(detail,separators=(",",":"))),
                                encoding="utf8",newline="\n")
    print(f"Verified {len(fields)} chunks, {len(windows)} windows, {len(batches)} batches, 325 cuts")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.source,args.output)
